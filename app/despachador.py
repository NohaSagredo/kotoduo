"""Despachador de la bandeja de salida: envía por WhatsApp los avisos que la base encoló.

Corre como una tarea asyncio dentro del proceso de la API (un solo worker; ``FOR UPDATE SKIP LOCKED``
lo haría seguro también con varios). Cada 5 s envía lo pendiente; cada 15 min busca órdenes atrasadas y
una vez al día borra los avisos de más de 90 días. Las pruebas lo apagan y llaman a ``despachar_una_vez``.
"""

from __future__ import annotations

import asyncio
import logging
import time

import psycopg
from psycopg.pq import TransactionStatus
from psycopg_pool import ConnectionPool

from .whatsapp import ErrorEnvio, Proveedor

log = logging.getLogger("kotoduo.despachador")

INTERVALO_ENVIO = 5
INTERVALO_ATRASADAS = 15 * 60
INTERVALO_PURGA = 24 * 60 * 60
LOTE = 20


def _tomar(conn: psycopg.Connection):
    return conn.execute(
        """SELECT n.id, n.telefono, n.parametros, n.token, e.plantilla
           FROM tomar_pendientes(1) n JOIN eventos_notificacion e ON e.codigo = n.evento""").fetchone()


def _registrar(conn: psycopg.Connection, aviso_id: int, mensaje_id: str | None, error: str | None) -> None:
    conn.execute("SELECT registrar_envio(%s, %s, %s)", (aviso_id, mensaje_id, error))
    conn.commit()


def _devolver(pool: ConnectionPool, conn: psycopg.Connection) -> None:
    if conn.info.transaction_status != TransactionStatus.IDLE:
        conn.rollback()
    pool.putconn(conn)


async def despachar_una_vez(pool: ConnectionPool, proveedor: Proveedor) -> dict:
    """Envía hasta un lote de la bandeja, de a un aviso por transacción (el bloqueo dura solo ese envío).
    Devuelve cuántos se enviaron y cuántos fallaron.

    Cada consulta corre en un hilo: el bucle de eventos atiende todas las páginas y solicitudes de la API, y
    esperar ahí una conexión libre del pool lo detendría entero (y con él la devolución de las conexiones)."""
    enviados = fallidos = 0
    for _ in range(LOTE):
        conn = await asyncio.to_thread(pool.getconn)
        try:
            n = await asyncio.to_thread(_tomar, conn)
            if n is None:
                break
            try:
                mensaje_id = await proveedor.enviar_plantilla(n["telefono"], n["plantilla"], list(n["parametros"]), n["token"])
                await asyncio.to_thread(_registrar, conn, n["id"], mensaje_id or f"local-{n['id']}", None)
                enviados += 1
            except ErrorEnvio as e:
                log.warning("Aviso %s no enviado: %s", n["id"], e)
                await asyncio.to_thread(_registrar, conn, n["id"], None, str(e))
                fallidos += 1
        finally:
            await asyncio.to_thread(_devolver, pool, conn)
    return {"enviados": enviados, "fallidos": fallidos}


def encolar_atrasadas(pool: ConnectionPool) -> int:
    with pool.connection() as conn:
        return conn.execute("SELECT encolar_atrasadas() AS n").fetchone()["n"]


def purgar(pool: ConnectionPool) -> int:
    with pool.connection() as conn:
        return conn.execute("SELECT purgar_notificaciones() AS n").fetchone()["n"]


async def ciclo(pool: ConnectionPool, proveedor: Proveedor) -> None:
    ultima_revision = ultima_purga = 0.0
    while True:
        try:
            ahora = time.monotonic()
            if ahora - ultima_revision >= INTERVALO_ATRASADAS:
                await asyncio.to_thread(encolar_atrasadas, pool)
                ultima_revision = ahora
            if ahora - ultima_purga >= INTERVALO_PURGA:
                await asyncio.to_thread(purgar, pool)
                ultima_purga = ahora
            await despachar_una_vez(pool, proveedor)
        except asyncio.CancelledError:
            raise
        except Exception:  # una falla (p. ej., la base reiniciándose) no detiene los avisos siguientes
            log.exception("Falla del despachador; se reintenta")
        await asyncio.sleep(INTERVALO_ENVIO)

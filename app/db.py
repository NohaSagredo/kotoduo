"""Acceso a PostgreSQL: un pool de conexiones y una transacción por solicitud."""

from collections.abc import Iterator

from fastapi import Request
import psycopg
from psycopg.types.json import Jsonb
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def crear_pool(url: str, max_size: int = 10) -> ConnectionPool:
    return ConnectionPool(
        url,
        min_size=1,
        max_size=max_size,
        kwargs={"row_factory": dict_row, "options": "-c search_path=kotoduo -c statement_timeout=5000"},
        open=True,
    )


def conexion(request: Request) -> Iterator[psycopg.Connection]:
    """Dependencia FastAPI: confirma si la solicitud termina bien, revierte si falla.

    Se usa siempre como ``Depends(conexion, scope="function")``: así el commit ocurre antes de
    enviar la respuesta. Con el alcance por defecto ("request"), FastAPI cierra la dependencia
    después de responder y el navegador podía pedir lo siguiente (p. ej., sus avisos justo después
    de ingresar) antes de que la transacción quedara confirmada: un 401 o datos de un paso atrás.
    """
    pool: ConnectionPool = request.app.state.pool
    with pool.connection() as conn:
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise


def auditar(conn: psycopg.Connection, actor_id: int | None, accion: str, entidad: str,
            entidad_id: int | None, detalle: dict | None = None) -> None:
    conn.execute(
        "INSERT INTO auditoria (actor_id, accion, entidad, entidad_id, detalle) VALUES (%s, %s, %s, %s, %s)",
        (actor_id, accion, entidad, entidad_id, Jsonb(detalle or {})),
    )

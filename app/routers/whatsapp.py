"""WhatsApp: webhook de Meta, simulador, incidencias y el teléfono de cada persona.

El webhook es público (Meta no tiene sesión ni CSRF): solo se acepta lo que viene firmado con el App
Secret (cabecera X-Hub-Signature-256 sobre el cuerpo crudo). Lo que la persona presiona o escribe se le
pasa a la base, que decide y devuelve el texto de respuesta (migración 012).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import PlainTextResponse
import psycopg
from typing import Annotated

from pydantic import Field, StringConstraints

from ..db import auditar, conexion
from ..modelos import Estricto, Texto
from ..security import Usuario, requiere
from ..whatsapp import BOTON_RESOLVER, ProveedorSimulado, firmar, firma_valida

log = logging.getLogger("kotoduo.whatsapp")
router = APIRouter(prefix="/api", tags=["whatsapp"])


# --------------------------------------------------------------------------- webhook de Meta

@router.get("/whatsapp/webhook", include_in_schema=False)
def verificar_webhook(request: Request) -> Response:
    """Meta comprueba la URL al configurarla: devuelve el desafío si el token coincide."""
    q = request.query_params
    esperado = request.app.state.config.whatsapp_verify_token
    if request.app.state.whatsapp.nombre == "apagado" or not esperado:
        raise HTTPException(404, "WhatsApp no está activado")
    if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == esperado:
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(403, "Token de verificación incorrecto")


@router.post("/whatsapp/webhook", include_in_schema=False)
async def recibir_webhook(request: Request) -> dict:
    if request.app.state.whatsapp.nombre == "apagado":
        raise HTTPException(404, "WhatsApp no está activado")
    cuerpo = await request.body()
    if not firma_valida(cuerpo, request.headers.get("X-Hub-Signature-256"), request.app.state.secreto_whatsapp):
        raise HTTPException(401, "Firma inválida")
    await procesar(request.app, cuerpo)
    return {"recibido": True}


def _mensajes(datos: dict):
    for entrada in datos.get("entry") or []:
        for cambio in entrada.get("changes") or []:
            valor = cambio.get("value") or {}
            for m in valor.get("messages") or []:
                yield "mensaje", m
            for s in valor.get("statuses") or []:
                yield "estado", s


# Las consultas del webhook corren en un hilo (asyncio.to_thread): este manejador es asíncrono y esperar
# ahí una conexión del pool detendría el bucle de eventos, es decir, toda la API.

def _actualizar_estado(pool, mensaje_id: str, estado, error) -> None:
    with pool.connection() as conn:
        conn.execute("SELECT actualizar_estado_mensaje(%s, %s, %s)", (mensaje_id, estado, error))


def _atender(pool, mensaje_id: str, telefono: str, payload, visible: str) -> str | None:
    """Registra el mensaje y devuelve la respuesta para la persona, o None si ya se había atendido."""
    with pool.connection() as conn:
        nuevo = conn.execute("INSERT INTO whatsapp_recibidos (mensaje_id) VALUES (%s) ON CONFLICT DO NOTHING RETURNING 1",
                             (mensaje_id,)).fetchone()
        if nuevo is None:
            return None
        try:
            if payload is not None:
                return conn.execute("SELECT pedir_comentario(%s, %s) AS t", (str(payload), telefono)).fetchone()["t"]
            return conn.execute("SELECT comentar_por_whatsapp(%s, %s) AS t", (telefono, visible)).fetchone()["t"]
        except psycopg.Error as e:
            conn.rollback()
            log.warning("Webhook: %s", e)
            conn.execute("INSERT INTO whatsapp_recibidos (mensaje_id) VALUES (%s) ON CONFLICT DO NOTHING", (mensaje_id,))
            return "No se pudo registrar. Intenta de nuevo o hazlo desde Kotoduo."


async def procesar(app, cuerpo: bytes) -> list[str]:
    """Atiende un envío ya verificado. Devuelve las respuestas enviadas (las usa el simulador y las pruebas).
    Un envío firmado se responde siempre 200, aunque no se entienda: si no, Meta lo reenviaría sin fin."""
    try:
        datos = json.loads(cuerpo)
    except ValueError:
        log.warning("Webhook firmado pero ilegible")
        return []
    proveedor = app.state.whatsapp
    respuestas: list[str] = []
    for tipo, m in _mensajes(datos):
        if tipo == "estado":
            error = ((m.get("errors") or [{}])[0]).get("title")
            await asyncio.to_thread(_actualizar_estado, app.state.pool, str(m.get("id", ""))[:200], m.get("status"), error)
            continue
        telefono, mensaje_id = str(m.get("from", "")), str(m.get("id", ""))[:200]
        if m.get("type") == "button":
            payload, visible = (m.get("button") or {}).get("payload"), (m.get("button") or {}).get("text") or BOTON_RESOLVER
        elif m.get("type") == "interactive":
            boton = (m.get("interactive") or {}).get("button_reply") or {}
            payload, visible = boton.get("id"), boton.get("title") or BOTON_RESOLVER
        elif m.get("type") == "text":
            payload, visible = None, (m.get("text") or {}).get("body", "")
        else:
            continue
        texto = await asyncio.to_thread(_atender, app.state.pool, mensaje_id, telefono, payload, visible)
        if texto is None:
            continue  # Meta lo reenvió: ya se atendió
        if isinstance(proveedor, ProveedorSimulado):
            proveedor.recibido(telefono, visible)
        try:
            await proveedor.enviar_texto(telefono, texto)
        except Exception as e:  # la respuesta es cortesía: lo importante ya quedó en la base
            log.warning("No se pudo responder por WhatsApp: %s", e)
        respuestas.append(texto)
    return respuestas


# --------------------------------------------------------------------------- simulador (sin Meta)

def _simulador(request: Request) -> ProveedorSimulado:
    proveedor = request.app.state.whatsapp
    if not isinstance(proveedor, ProveedorSimulado):
        raise HTTPException(404, "El simulador solo existe con WHATSAPP_PROVEEDOR=simulado")
    return proveedor


@router.get("/whatsapp/simulador")
def ver_simulador(request: Request, usuario: Usuario = Depends(requiere("administrar")),
                  conn: psycopg.Connection = Depends(conexion, scope="function")) -> list[dict]:
    proveedor = _simulador(request)
    nombres = {r["telefono"]: r["nombre"] for r in conn.execute(
        "SELECT telefono, nombre FROM usuarios WHERE telefono IS NOT NULL").fetchall()}
    return [{"telefono": t, "nombre": nombres.get(t), "mensajes": m} for t, m in proveedor.conversaciones.items()]


class EntradaSimulada(Estricto):
    texto: Texto(500) | None = None
    token: str | None = Field(default=None, max_length=64)


@router.post("/whatsapp/simulador/{telefono}")
async def responder_simulador(telefono: str, datos: EntradaSimulada, request: Request,
                              usuario: Usuario = Depends(requiere("administrar"))) -> dict:
    """Arma el mismo envío firmado que mandaría Meta (botón o texto) y lo pasa por el mismo manejador."""
    _simulador(request)
    if (datos.texto is None) == (datos.token is None):
        raise HTTPException(422, "Indica el texto o el botón")
    mensaje = {"from": telefono, "id": f"wamid.sim{time.time_ns()}", "timestamp": str(int(time.time()))}
    if datos.token is not None:
        mensaje |= {"type": "button", "button": {"payload": datos.token, "text": BOTON_RESOLVER}}
    else:
        mensaje |= {"type": "text", "text": {"body": datos.texto}}
    cuerpo = json.dumps({"object": "whatsapp_business_account",
                         "entry": [{"changes": [{"field": "messages", "value": {"messages": [mensaje]}}]}]}).encode()
    secreto = request.app.state.secreto_whatsapp
    if not firma_valida(cuerpo, firmar(cuerpo, secreto), secreto):  # mismo control que el webhook real
        raise HTTPException(401, "Firma inválida")
    return {"respuestas": await procesar(request.app, cuerpo)}


# --------------------------------------------------------------------------- incidencias

class Resolucion(Estricto):
    comentario: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


@router.post("/incidencias/{incidencia_id}/resolver")
def resolver(incidencia_id: int, datos: Resolucion, usuario: Usuario = Depends(requiere("resolver_incidencias")),
             conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    r = conn.execute("SELECT resolver_incidencia(%s, %s, 'web', %s) AS r",
                     (incidencia_id, usuario.id, datos.comentario)).fetchone()["r"]
    if r["ya_estaba"]:
        raise HTTPException(409, f"Ya la resolvió {r['resuelta_por']}" + (f": «{r['comentario']}»" if r["comentario"] else ""))
    return r


# --------------------------------------------------------------------------- mi teléfono

class MiWhatsapp(Estricto):
    telefono: str = Field(pattern=r"^\+?[0-9 ]{8,20}$")
    acepto: bool


@router.get("/sesion/whatsapp")
def mi_whatsapp(request: Request, usuario: Usuario = Depends(requiere()),
                conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    fila = conn.execute("SELECT telefono, whatsapp_desde FROM usuarios WHERE id = %s", (usuario.id,)).fetchone()
    eventos = conn.execute(
        """SELECT e.codigo, e.descripcion FROM eventos_notificacion e
           JOIN capacidades_rol c ON c.capacidad = e.capacidad JOIN usuarios u ON u.rol_id = c.rol_id
           WHERE u.id = %s ORDER BY e.codigo""", (usuario.id,)).fetchall()
    proveedor = request.app.state.whatsapp.nombre
    return {**fila, "eventos": eventos, "activo": proveedor != "apagado", "proveedor": proveedor}


@router.put("/sesion/whatsapp")
def guardar_whatsapp(datos: MiWhatsapp, usuario: Usuario = Depends(requiere()),
                     conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    if not datos.acepto:
        raise HTTPException(422, "Para recibir avisos tienes que aceptar el uso de tu teléfono")
    telefono = datos.telefono.replace(" ", "").removeprefix("+")
    if len(telefono) == 9 and telefono.startswith("9"):
        telefono = "56" + telefono  # celular chileno sin código de país
    if conn.execute("SELECT 1 FROM usuarios WHERE telefono = %s AND id <> %s", (telefono, usuario.id)).fetchone():
        raise HTTPException(409, "Ese número ya está registrado por otra persona")
    conn.execute("UPDATE usuarios SET telefono = %s, whatsapp_desde = now() WHERE id = %s", (telefono, usuario.id))
    auditar(conn, usuario.id, "activar_whatsapp", "usuario", usuario.id, {"telefono": "…" + telefono[-4:]})
    return {"telefono": telefono}


@router.delete("/sesion/whatsapp", status_code=204)
def quitar_whatsapp(usuario: Usuario = Depends(requiere()),
                    conn: psycopg.Connection = Depends(conexion, scope="function")) -> Response:
    """Retirar el consentimiento borra también el teléfono (Ley 21.719: no guardar más de lo necesario)."""
    conn.execute("UPDATE usuarios SET telefono = NULL, whatsapp_desde = NULL WHERE id = %s", (usuario.id,))
    auditar(conn, usuario.id, "desactivar_whatsapp", "usuario", usuario.id)
    return Response(status_code=204)

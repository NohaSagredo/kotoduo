"""Avisos por WhatsApp (Meta Cloud API): proveedores de envío y verificación de la firma del webhook.

Las reglas (a quién se avisa, qué dice cada respuesta, cuándo una incidencia queda resuelta) viven en
PostgreSQL (migración 012). Aquí solo se habla con Meta: enviar una plantilla o un texto y comprobar que
un webhook viene de Meta. El envío usa la biblioteca estándar (sin dependencias nuevas).
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import hmac
import itertools
import json
import logging
import urllib.error
import urllib.request

log = logging.getLogger("kotoduo.whatsapp")

# El texto de cada plantilla, tal como se registra en WhatsApp Manager (categoría Utilidad, idioma «es»).
# Meta guarda su propia copia aprobada: el simulador usa esta para mostrar el mensaje como llegaría.
PLANTILLAS = {
    "kotoduo_incidencia": ("Incidencia en la orden {{1}}. Producto: {{2}}. Etapa: {{3}}. Reportó: {{4}}, a las {{5}}. "
                           "Motivo: {{6}}. Cuando esté resuelta, presiona el botón y escribe cómo se resolvió."),
    "kotoduo_diseno_por_revisar": "La orden {{1}} tiene la versión {{2}} de su diseño esperando revisión. La registró {{3}} a las {{4}}.",
    "kotoduo_orden_atrasada": "La orden {{1}} de {{2}} pasó su fecha de compromiso ({{3}}) y le faltan {{4}} etapas.",
    "kotoduo_orden_lista": "La orden {{1}} de {{2}} completó todas sus etapas y está lista para entregar.",
}
BOTON_RESOLVER = "Marcar resuelta"


def texto_plantilla(plantilla: str, parametros: list[str]) -> str:
    texto = PLANTILLAS[plantilla]
    for i, valor in enumerate(parametros, start=1):
        texto = texto.replace("{{%d}}" % i, str(valor))
    return texto


def firma_valida(cuerpo: bytes, cabecera: str | None, secreto: str | None) -> bool:
    """X-Hub-Signature-256 = «sha256=» + HMAC-SHA256 del cuerpo crudo con el App Secret."""
    if not secreto or not cabecera or not cabecera.startswith("sha256="):
        return False
    esperada = hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperada, cabecera.removeprefix("sha256="))


def firmar(cuerpo: bytes, secreto: str) -> str:
    return "sha256=" + hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()


class ErrorEnvio(Exception):
    """WhatsApp rechazó el mensaje o no respondió; el despachador lo reintenta."""


class Proveedor:
    nombre = "apagado"

    async def enviar_plantilla(self, telefono: str, plantilla: str, parametros: list[str], token: str | None) -> str | None:
        return None

    async def enviar_texto(self, telefono: str, texto: str) -> str | None:
        return None


class ProveedorMeta(Proveedor):
    nombre = "meta"

    def __init__(self, token: str, phone_number_id: str, version: str, idioma: str) -> None:
        self._url = f"https://graph.facebook.com/{version}/{phone_number_id}/messages"
        self._token = token
        self._idioma = idioma

    def _post(self, cuerpo: dict) -> str:
        datos = json.dumps(cuerpo).encode()
        pedido = urllib.request.Request(self._url, data=datos, method="POST", headers={
            "Authorization": f"Bearer {self._token}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(pedido, timeout=15) as r:  # noqa: S310 (URL fija de Meta)
                respuesta = json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            detalle = e.read()[:500].decode(errors="replace")
            raise ErrorEnvio(f"HTTP {e.code}: {detalle}") from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise ErrorEnvio(f"Sin conexión con WhatsApp: {e}") from None
        try:
            return respuesta["messages"][0]["id"]
        except (KeyError, IndexError, TypeError):
            raise ErrorEnvio(f"Respuesta inesperada de WhatsApp: {str(respuesta)[:300]}") from None

    async def enviar_plantilla(self, telefono, plantilla, parametros, token):
        componentes = [{"type": "body", "parameters": [{"type": "text", "text": str(p)} for p in parametros]}]
        if token:
            componentes.append({"type": "button", "sub_type": "quick_reply", "index": "0",
                                "parameters": [{"type": "payload", "payload": token}]})
        cuerpo = {"messaging_product": "whatsapp", "to": telefono, "type": "template",
                  "template": {"name": plantilla, "language": {"code": self._idioma}, "components": componentes}}
        return await asyncio.to_thread(self._post, cuerpo)

    async def enviar_texto(self, telefono, texto):
        cuerpo = {"messaging_product": "whatsapp", "to": telefono, "type": "text", "text": {"body": texto[:4000]}}
        return await asyncio.to_thread(self._post, cuerpo)


class ProveedorSimulado(Proveedor):
    """Guarda las conversaciones en memoria (un proceso uvicorn) para verlas en #/whatsapp-simulador."""

    nombre = "simulado"

    def __init__(self) -> None:
        self.conversaciones: dict[str, list[dict]] = defaultdict(list)
        self._ids = itertools.count(1)

    def _anotar(self, telefono: str, **mensaje) -> str:
        mid = f"sim-{next(self._ids)}"
        self.conversaciones[telefono].append({"id": mid, "en": datetime.now(timezone.utc).isoformat(), **mensaje})
        del self.conversaciones[telefono][:-60]
        return mid

    async def enviar_plantilla(self, telefono, plantilla, parametros, token):
        return self._anotar(telefono, de="kotoduo", texto=texto_plantilla(plantilla, parametros),
                            boton=BOTON_RESOLVER if token else None, token=token)

    async def enviar_texto(self, telefono, texto):
        return self._anotar(telefono, de="kotoduo", texto=texto)

    def recibido(self, telefono: str, texto: str) -> None:
        """Lo que la persona escribió o presionó (lo anota el webhook en modo simulado)."""
        self._anotar(telefono, de="persona", texto=texto)


def crear_proveedor(config) -> Proveedor:
    if config.whatsapp_proveedor == "meta":
        return ProveedorMeta(config.whatsapp_token, config.whatsapp_phone_number_id,
                             config.whatsapp_api_version, config.whatsapp_idioma)
    if config.whatsapp_proveedor == "simulado":
        return ProveedorSimulado()
    return Proveedor()

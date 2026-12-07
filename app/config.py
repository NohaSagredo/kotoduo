"""Configuración leída desde variables de entorno (ver .env.example)."""

from dataclasses import dataclass
import os


def _bool(nombre: str, defecto: bool) -> bool:
    valor = os.environ.get(nombre)
    if valor is None:
        return defecto
    return valor.strip().lower() in {"1", "true", "si", "sí", "yes"}


@dataclass(frozen=True)
class Config:
    database_url: str
    cookie_secure: bool = True
    sesion_horas: int = 10
    login_max_fallos: int = 5
    login_max_fallos_ip: int = 30
    login_ventana_min: int = 15
    max_body_bytes: int = 64 * 1024
    max_archivo_bytes: int = 5 * 1024 * 1024
    max_importacion_bytes: int = 1024 * 1024
    # Bloqueo de acceso: por cuenta desde un mismo equipo (IP), por IP en total, y una demora
    # progresiva por cuenta cuando los fallos vienen de varios equipos.
    login_fallos_demora: int = 10
    # Dirección con que se abre la app (p. ej., https://taller.kotoduo.cl). Se usa en el código QR
    # de la hoja de trabajo; si no se define, se usa la dirección con que se pidió la hoja.
    url_publica: str | None = None
    # Solo para presentaciones con la base de demostración: la pantalla de ingreso muestra una
    # tarjeta por cuenta que completa usuario y contraseña. Nunca activarlo con cuentas reales.
    acceso_rapido: bool = False
    # Avisos por WhatsApp (Meta Cloud API). «apagado» no envía nada; «simulado» guarda los mensajes en
    # memoria y los muestra en #/whatsapp-simulador (desarrollo, pruebas y respaldo de la demo).
    whatsapp_proveedor: str = "apagado"
    whatsapp_token: str | None = None
    whatsapp_phone_number_id: str | None = None
    whatsapp_app_secret: str | None = None
    whatsapp_verify_token: str | None = None
    whatsapp_api_version: str = "v26.0"
    whatsapp_idioma: str = "es"
    # El despachador envía la bandeja de salida en segundo plano; las pruebas lo llaman paso a paso.
    despachador: bool = True

    def __post_init__(self) -> None:
        if self.whatsapp_proveedor not in {"apagado", "simulado", "meta"}:
            raise RuntimeError("WHATSAPP_PROVEEDOR debe ser apagado, simulado o meta")
        if self.whatsapp_proveedor == "meta":
            faltan = [n for n, v in (("WHATSAPP_TOKEN", self.whatsapp_token),
                                     ("WHATSAPP_PHONE_NUMBER_ID", self.whatsapp_phone_number_id),
                                     ("WHATSAPP_APP_SECRET", self.whatsapp_app_secret),
                                     ("WHATSAPP_VERIFY_TOKEN", self.whatsapp_verify_token)) if not v]
            if faltan:
                raise RuntimeError("Con WHATSAPP_PROVEEDOR=meta faltan: " + ", ".join(faltan))

    @classmethod
    def desde_entorno(cls) -> "Config":
        url = os.environ.get("DATABASE_URL")
        if not url:
            raise RuntimeError("Definir DATABASE_URL (cuenta kotoduo_app, no el propietario del esquema)")
        return cls(
            database_url=url,
            cookie_secure=_bool("COOKIE_SECURE", True),
            sesion_horas=int(os.environ.get("SESION_HORAS", "10")),
            login_max_fallos=int(os.environ.get("LOGIN_MAX_FALLOS", "5")),
            login_max_fallos_ip=int(os.environ.get("LOGIN_MAX_FALLOS_IP", "30")),
            login_ventana_min=int(os.environ.get("LOGIN_VENTANA_MIN", "15")),
            login_fallos_demora=int(os.environ.get("LOGIN_FALLOS_DEMORA", "10")),
            url_publica=(os.environ.get("URL_PUBLICA") or "").strip().rstrip("/") or None,
            acceso_rapido=_bool("KOTODUO_ACCESO_RAPIDO", False),
            whatsapp_proveedor=(os.environ.get("WHATSAPP_PROVEEDOR") or "apagado").strip().lower(),
            whatsapp_token=os.environ.get("WHATSAPP_TOKEN") or None,
            whatsapp_phone_number_id=os.environ.get("WHATSAPP_PHONE_NUMBER_ID") or None,
            whatsapp_app_secret=os.environ.get("WHATSAPP_APP_SECRET") or None,
            whatsapp_verify_token=os.environ.get("WHATSAPP_VERIFY_TOKEN") or None,
            whatsapp_api_version=os.environ.get("WHATSAPP_API_VERSION") or "v26.0",
            despachador=_bool("KOTODUO_DESPACHADOR", True),
        )

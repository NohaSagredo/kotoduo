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
        )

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
        )

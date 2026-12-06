"""Autenticación, sesiones, CSRF y autorización por rol.

Patrones aplicados:
* Contraseñas con Argon2id (argon2-cffi) y rehash automático si cambian los parámetros.
* Sesión de servidor: el navegador guarda un token aleatorio en una cookie HttpOnly,
  SameSite=Strict; la BD solo guarda su SHA-256, por lo que puede revocarse.
* Token CSRF por sesión exigido en toda operación que modifica datos.
* Bloqueo temporal tras intentos fallidos por cuenta y equipo, por IP, y demora progresiva por cuenta.
* Mensaje de error único para usuario inexistente o contraseña incorrecta y
  verificación contra un hash ficticio para no revelar cuentas por tiempo de respuesta.
* Autorización en el servidor (dependencia `requiere`) y, de nuevo, en la BD.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import ipaddress
import math
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response
import psycopg

from .db import conexion

COOKIE = "kotoduo_sesion"
CABECERA_CSRF = "X-CSRF-Token"
METODOS_SEGUROS = {"GET", "HEAD", "OPTIONS"}

_hasher = PasswordHasher()  # Argon2id, parámetros recomendados por la librería (RFC 9106)
_HASH_FICTICIO = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verificar_password(hash_guardado: str | None, password: str) -> bool:
    try:
        return _hasher.verify(hash_guardado or _HASH_FICTICIO, password) and hash_guardado is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def necesita_rehash(hash_guardado: str) -> bool:
    try:
        return _hasher.check_needs_rehash(hash_guardado)
    except InvalidHashError:
        return False


def _sha256(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


@dataclass(frozen=True)
class Usuario:
    id: int
    identificador: str
    nombre: str
    rol: str
    area_id: int | None
    csrf: str
    # Lo que su rol le permite (tabla capacidades_rol, ADR 0001); se lee en cada solicitud.
    capacidades: frozenset[str] = frozenset()


def ip_cliente(request: Request) -> str | None:
    """IP del cliente o None si el servidor no entrega una dirección válida."""
    host = request.client.host if request.client else None
    try:
        return str(ipaddress.ip_address(host)) if host else None
    except ValueError:
        return None


def segundos_de_espera(conn: psycopg.Connection, identificador: str, ip: str | None, cfg) -> int:
    """Segundos que hay que esperar antes de volver a intentar el ingreso (0 = puede intentar).

    * Misma cuenta desde un mismo equipo (IP): bloqueo tras `login_max_fallos` fallos. Quien se
      equivoca a propósito con la cuenta de un compañero solo bloquea su propio equipo; el dueño
      sigue entrando desde el suyo.
    * Un mismo equipo contra cualquier cuenta: bloqueo tras `login_max_fallos_ip` fallos.
    * Misma cuenta desde varios equipos (ataque distribuido): desde `login_fallos_demora` fallos,
      cada intento exige esperar el doble que el anterior (15 s, 30 s, 1 min… hasta la ventana).
    """
    fila = conn.execute(
        """SELECT
               count(*) FILTER (WHERE lower(identificador) = lower(%(id)s)
                                  AND ip IS NOT DISTINCT FROM %(ip)s::inet) AS cuenta_equipo,
               count(*) FILTER (WHERE ip = %(ip)s::inet) AS por_ip,
               count(*) FILTER (WHERE lower(identificador) = lower(%(id)s)) AS por_cuenta,
               extract(epoch FROM now() - max(ocurrido_en)
                       FILTER (WHERE lower(identificador) = lower(%(id)s)))::float AS desde_ultimo
           FROM intentos_acceso
           WHERE NOT exitoso AND ocurrido_en > now() - make_interval(mins => %(min)s)
             AND (lower(identificador) = lower(%(id)s) OR ip = %(ip)s::inet)""",
        {"id": identificador, "ip": ip, "min": cfg.login_ventana_min},
    ).fetchone()
    ventana = cfg.login_ventana_min * 60
    if fila["cuenta_equipo"] >= cfg.login_max_fallos or fila["por_ip"] >= cfg.login_max_fallos_ip:
        return ventana
    exceso = fila["por_cuenta"] - cfg.login_fallos_demora
    if exceso >= 0:
        falta = min(15 * 2 ** exceso, ventana) - (fila["desde_ultimo"] or 0)
        if falta > 0:
            return math.ceil(falta)
    return 0


def registrar_intento(conn: psycopg.Connection, identificador: str, ip: str | None, exitoso: bool) -> None:
    conn.execute(
        "INSERT INTO intentos_acceso (identificador, ip, exitoso) VALUES (%s, %s::inet, %s)",
        (identificador[:80], ip, exitoso),
    )
    if exitoso:
        # Un ingreso correcto limpia los fallos previos de esa cuenta.
        conn.execute(
            "DELETE FROM intentos_acceso WHERE lower(identificador) = lower(%s) AND NOT exitoso",
            (identificador,),
        )


def crear_sesion(conn: psycopg.Connection, response: Response, usuario_id: int, cfg) -> str:
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    # Mantención en cada ingreso: sesiones vencidas de cualquier cuenta e intentos de más de 30 días (AUD-06).
    conn.execute("DELETE FROM sesiones WHERE expira_en < now()")
    conn.execute("DELETE FROM intentos_acceso WHERE ocurrido_en < now() - interval '30 days'")
    conn.execute(
        """INSERT INTO sesiones (token_hash, csrf_token, usuario_id, expira_en)
           VALUES (%s, %s, %s, now() + make_interval(hours => %s))""",
        (_sha256(token), csrf, usuario_id, cfg.sesion_horas),
    )
    response.set_cookie(
        COOKIE, token,
        max_age=cfg.sesion_horas * 3600,
        httponly=True,
        secure=cfg.cookie_secure,
        samesite="strict",
        path="/",
    )
    return csrf


def cerrar_sesion(conn: psycopg.Connection, request: Request, response: Response) -> None:
    token = request.cookies.get(COOKIE)
    if token:
        conn.execute("DELETE FROM sesiones WHERE token_hash = %s", (_sha256(token),))
    response.delete_cookie(COOKIE, path="/", samesite="strict", httponly=True)


def usuario_actual(request: Request, conn: psycopg.Connection = Depends(conexion, scope="function")) -> Usuario:
    token = request.cookies.get(COOKIE)
    if not token or len(token) > 100:
        raise HTTPException(401, "Sesión no iniciada")
    fila = conn.execute(
        """SELECT u.id, u.identificador, u.nombre, r.codigo AS rol, u.area_id, s.csrf_token,
                  ARRAY(SELECT c.capacidad FROM capacidades_rol c WHERE c.rol_id = u.rol_id) AS capacidades
           FROM sesiones s
           JOIN usuarios u ON u.id = s.usuario_id
           JOIN roles r ON r.id = u.rol_id
           WHERE s.token_hash = %s AND s.expira_en > now() AND u.activo""",
        (_sha256(token),),
    ).fetchone()
    if fila is None:
        raise HTTPException(401, "Sesión vencida o inválida")

    if request.method not in METODOS_SEGUROS:
        enviado = request.headers.get(CABECERA_CSRF, "")
        if not hmac.compare_digest(enviado.encode(), fila["csrf_token"].encode()):
            raise HTTPException(403, "Token CSRF ausente o inválido")

    return Usuario(fila["id"], fila["identificador"], fila["nombre"], fila["rol"], fila["area_id"], fila["csrf_token"],
                   frozenset(fila["capacidades"]))


def requiere(capacidad: str | None = None):
    """Dependencia que exige una sesión y, si se indica, una capacidad del rol (tabla capacidades_rol).
    Las capacidades sobre una orden o etapa concreta las decide la base de datos (ADR 0001)."""

    def _verificar(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
        if capacidad is not None and capacidad not in usuario.capacidades:
            raise HTTPException(403, "Tu perfil no tiene permiso para esta acción")
        return usuario

    return _verificar

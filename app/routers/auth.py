import math
import os

from fastapi import APIRouter, Depends, HTTPException, Request, Response
import psycopg

from ..db import auditar, conexion
from ..modelos import CambioPassword, Login
from ..security import (Usuario, cerrar_sesion, crear_sesion, hash_password, ip_cliente,
                        necesita_rehash, registrar_intento, segundos_de_espera, usuario_actual,
                        verificar_password)

router = APIRouter(prefix="/api/sesion", tags=["sesión"])

MENSAJE_FALLO = "Usuario o contraseña incorrectos"


def _perfil(u: Usuario | dict) -> dict:
    if isinstance(u, Usuario):
        return {"id": u.id, "identificador": u.identificador, "nombre": u.nombre, "rol": u.rol,
                "area_id": u.area_id, "csrf": u.csrf, "capacidades": sorted(u.capacidades)}
    return u


@router.post("")
def iniciar(datos: Login, request: Request, response: Response,
            conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    cfg = request.app.state.config
    ip = ip_cliente(request)

    espera = segundos_de_espera(conn, datos.identificador, ip, cfg)
    if espera:
        texto = f"{math.ceil(espera / 60)} min" if espera >= 60 else f"{espera} s"
        raise HTTPException(429, f"Demasiados intentos fallidos. Espera {texto} antes de intentar de nuevo.",
                            headers={"Retry-After": str(espera)})

    fila = conn.execute(
        """SELECT u.id, u.identificador, u.nombre, u.password_hash, u.area_id, r.codigo AS rol,
                  ARRAY(SELECT c.capacidad FROM capacidades_rol c WHERE c.rol_id = u.rol_id ORDER BY 1) AS capacidades
           FROM usuarios u JOIN roles r ON r.id = u.rol_id
           WHERE lower(u.identificador) = lower(%s) AND u.activo""",
        (datos.identificador,),
    ).fetchone()

    # Se verifica siempre (con hash ficticio si no existe) para igualar el tiempo de respuesta.
    if not verificar_password(fila["password_hash"] if fila else None, datos.password):
        registrar_intento(conn, datos.identificador, ip, False)
        conn.commit()  # el intento debe quedar registrado aunque la solicitud termine en error
        raise HTTPException(401, MENSAJE_FALLO)

    registrar_intento(conn, datos.identificador, ip, True)
    if necesita_rehash(fila["password_hash"]):
        conn.execute("UPDATE usuarios SET password_hash = %s WHERE id = %s",
                     (hash_password(datos.password), fila["id"]))
    csrf = crear_sesion(conn, response, fila["id"], cfg)
    auditar(conn, fila["id"], "inicio_sesion", "usuario", fila["id"], {"ip": ip})
    return {"id": fila["id"], "identificador": fila["identificador"], "nombre": fila["nombre"],
            "rol": fila["rol"], "area_id": fila["area_id"], "csrf": csrf, "capacidades": fila["capacidades"]}


# Orden en que aparecen las tarjetas: el recorrido de una orden por el taller.
ORDEN_ROLES = ("ventas", "diseno", "coordinacion", "operacion", "administracion")


@router.get("/acceso-rapido")
def acceso_rapido(request: Request, conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    """Cuentas de demostración para ingresar con un toque. Desactivado salvo KOTODUO_ACCESO_RAPIDO."""
    if not request.app.state.config.acceso_rapido:
        raise HTTPException(404, "No disponible")
    cuentas = conn.execute(
        """SELECT u.identificador, u.nombre, r.codigo AS rol, a.nombre AS area
           FROM usuarios u JOIN roles r ON r.id = u.rol_id LEFT JOIN areas a ON a.id = u.area_id
           WHERE u.activo
           ORDER BY array_position(%s::text[], r.codigo), u.nombre""", (list(ORDEN_ROLES),)).fetchall()
    # La contraseña es la de la carga de demostración (cli.demo); si alguien la cambió, esa tarjeta falla.
    return {"password": os.environ.get("KOTODUO_DEMO_PASSWORD") or "demo", "cuentas": cuentas}


@router.get("")
def actual(usuario: Usuario = Depends(usuario_actual)) -> dict:
    return _perfil(usuario)


@router.delete("", status_code=204)
def salir(request: Request, response: Response, usuario: Usuario = Depends(usuario_actual),
          conn: psycopg.Connection = Depends(conexion, scope="function")) -> Response:
    cerrar_sesion(conn, request, response)
    auditar(conn, usuario.id, "cierre_sesion", "usuario", usuario.id)
    response.status_code = 204
    return response


@router.post("/password", status_code=204)
def cambiar_password(datos: CambioPassword, request: Request, response: Response,
                     usuario: Usuario = Depends(usuario_actual),
                     conn: psycopg.Connection = Depends(conexion, scope="function")) -> Response:
    fila = conn.execute("SELECT password_hash FROM usuarios WHERE id = %s", (usuario.id,)).fetchone()
    if not verificar_password(fila["password_hash"], datos.actual):
        raise HTTPException(400, "La contraseña actual no coincide")
    if datos.actual == datos.nueva:
        raise HTTPException(400, "La nueva contraseña debe ser distinta")
    conn.execute("UPDATE usuarios SET password_hash = %s WHERE id = %s", (hash_password(datos.nueva), usuario.id))
    # Cierra todas las demás sesiones de la cuenta.
    conn.execute("DELETE FROM sesiones WHERE usuario_id = %s", (usuario.id,))
    crear_sesion(conn, response, usuario.id, request.app.state.config)
    auditar(conn, usuario.id, "cambio_password", "usuario", usuario.id)
    response.status_code = 204
    return response

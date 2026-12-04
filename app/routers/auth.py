import math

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
                "area_id": u.area_id, "csrf": u.csrf}
    return u


@router.post("")
def iniciar(datos: Login, request: Request, response: Response,
            conn: psycopg.Connection = Depends(conexion)) -> dict:
    cfg = request.app.state.config
    ip = ip_cliente(request)

    espera = segundos_de_espera(conn, datos.identificador, ip, cfg)
    if espera:
        texto = f"{math.ceil(espera / 60)} min" if espera >= 60 else f"{espera} s"
        raise HTTPException(429, f"Demasiados intentos fallidos. Espera {texto} antes de intentar de nuevo.",
                            headers={"Retry-After": str(espera)})

    fila = conn.execute(
        """SELECT u.id, u.identificador, u.nombre, u.password_hash, u.area_id, r.codigo AS rol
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
            "rol": fila["rol"], "area_id": fila["area_id"], "csrf": csrf}


@router.get("")
def actual(usuario: Usuario = Depends(usuario_actual)) -> dict:
    return _perfil(usuario)


@router.delete("", status_code=204)
def salir(request: Request, response: Response, usuario: Usuario = Depends(usuario_actual),
          conn: psycopg.Connection = Depends(conexion)) -> Response:
    cerrar_sesion(conn, request, response)
    auditar(conn, usuario.id, "cierre_sesion", "usuario", usuario.id)
    response.status_code = 204
    return response


@router.post("/password", status_code=204)
def cambiar_password(datos: CambioPassword, request: Request, response: Response,
                     usuario: Usuario = Depends(usuario_actual),
                     conn: psycopg.Connection = Depends(conexion)) -> Response:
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

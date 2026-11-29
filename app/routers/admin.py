"""Catálogos (áreas, tipos de trabajo, personas) y administración de cuentas."""

from fastapi import APIRouter, Depends, HTTPException, Query
import psycopg

from ..db import auditar, conexion
from ..modelos import AreaCambio, AreaNueva, UsuarioCambio, UsuarioNuevo
from ..security import Usuario, hash_password, requiere, usuario_actual

router = APIRouter(prefix="/api", tags=["catálogos y administración"])

COLUMNAS_USUARIO = "u.id, u.identificador, u.nombre, r.codigo AS rol, u.area_id, a.nombre AS area, u.activo, u.creado_en"


@router.get("/areas")
def areas(_: Usuario = Depends(usuario_actual), conn: psycopg.Connection = Depends(conexion)) -> list[dict]:
    return conn.execute("SELECT id, codigo, nombre, activa FROM areas ORDER BY nombre").fetchall()


@router.get("/tipos-trabajo")
def tipos(_: Usuario = Depends(usuario_actual), conn: psycopg.Connection = Depends(conexion)) -> list[dict]:
    return conn.execute(
        """SELECT t.id, t.codigo, t.nombre, t.requiere_diseno,
                  coalesce(json_agg(json_build_object('posicion', p.posicion, 'actividad', p.actividad,
                                                      'area', a.nombre) ORDER BY p.posicion)
                           FILTER (WHERE p.id IS NOT NULL), '[]') AS etapas
           FROM tipos_trabajo t
           LEFT JOIN plantilla_etapas p ON p.tipo_trabajo_id = t.id
           LEFT JOIN areas a ON a.id = p.area_id
           WHERE t.activo GROUP BY t.id ORDER BY t.nombre""").fetchall()


@router.get("/personas")
def personas(rol: str | None = Query(default=None, pattern="^(operacion|coordinacion)$"),
             _: Usuario = Depends(requiere("administracion", "coordinacion")),
             conn: psycopg.Connection = Depends(conexion)) -> list[dict]:
    """Personas asignables a etapas (sin datos de acceso)."""
    return conn.execute(
        f"""SELECT u.id, u.nombre, r.codigo AS rol, a.nombre AS area
            FROM usuarios u JOIN roles r ON r.id = u.rol_id LEFT JOIN areas a ON a.id = u.area_id
            WHERE u.activo AND r.codigo IN ('operacion', 'coordinacion')
              {"AND r.codigo = %s" if rol else ""}
            ORDER BY r.codigo DESC, u.nombre""", (rol,) if rol else ()).fetchall()


# --------------------------------------------------------------------------- administración

solo_admin = requiere("administracion")


def _usuario(conn: psycopg.Connection, usuario_id: int) -> dict:
    fila = conn.execute(
        f"""SELECT {COLUMNAS_USUARIO} FROM usuarios u JOIN roles r ON r.id = u.rol_id
            LEFT JOIN areas a ON a.id = u.area_id WHERE u.id = %s""", (usuario_id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "Usuario no encontrado")
    return fila


@router.get("/admin/usuarios")
def listar_usuarios(_: Usuario = Depends(solo_admin), conn: psycopg.Connection = Depends(conexion)) -> list[dict]:
    return conn.execute(
        f"""SELECT {COLUMNAS_USUARIO} FROM usuarios u JOIN roles r ON r.id = u.rol_id
            LEFT JOIN areas a ON a.id = u.area_id ORDER BY u.activo DESC, r.codigo, u.nombre""").fetchall()


@router.post("/admin/usuarios", status_code=201)
def crear_usuario(datos: UsuarioNuevo, admin: Usuario = Depends(solo_admin),
                  conn: psycopg.Connection = Depends(conexion)) -> dict:
    nuevo = conn.execute(
        """INSERT INTO usuarios (identificador, nombre, password_hash, rol_id, area_id)
           SELECT %s, %s, %s, id, %s FROM roles WHERE codigo = %s RETURNING id""",
        (datos.identificador, datos.nombre, hash_password(datos.password), datos.area_id, datos.rol)).fetchone()
    auditar(conn, admin.id, "crear", "usuario", nuevo["id"], {"identificador": datos.identificador, "rol": datos.rol})
    return _usuario(conn, nuevo["id"])


@router.patch("/admin/usuarios/{usuario_id}")
def editar_usuario(usuario_id: int, datos: UsuarioCambio, admin: Usuario = Depends(solo_admin),
                   conn: psycopg.Connection = Depends(conexion)) -> dict:
    _usuario(conn, usuario_id)
    if usuario_id == admin.id and (datos.activo is False or (datos.rol and datos.rol != "administracion")):
        raise HTTPException(409, "No puede desactivar ni quitar el rol de administración a su propia cuenta")

    cambios: dict = {}
    if datos.nombre is not None:
        cambios["nombre"] = datos.nombre
    if datos.activo is not None:
        cambios["activo"] = datos.activo
    if datos.quitar_area:
        cambios["area_id"] = None
    elif datos.area_id is not None:
        cambios["area_id"] = datos.area_id
    if datos.password is not None:
        cambios["password_hash"] = hash_password(datos.password)
    if datos.rol is not None:
        cambios["rol_id"] = conn.execute("SELECT id FROM roles WHERE codigo = %s", (datos.rol,)).fetchone()["id"]
    if not cambios:
        raise HTTPException(422, "No hay cambios")

    sets = ", ".join(f"{c} = %({c})s" for c in cambios)
    conn.execute(f"UPDATE usuarios SET {sets} WHERE id = %(id)s", {**cambios, "id": usuario_id})
    if {"activo", "password_hash", "rol_id"} & cambios.keys():
        # Cambios sensibles invalidan las sesiones abiertas de esa cuenta.
        conn.execute("DELETE FROM sesiones WHERE usuario_id = %s", (usuario_id,))
    auditar(conn, admin.id, "editar", "usuario", usuario_id,
            {k: ("***" if k == "password_hash" else v) for k, v in cambios.items()})
    return _usuario(conn, usuario_id)


@router.post("/admin/areas", status_code=201)
def crear_area(datos: AreaNueva, admin: Usuario = Depends(solo_admin),
               conn: psycopg.Connection = Depends(conexion)) -> dict:
    fila = conn.execute("INSERT INTO areas (codigo, nombre) VALUES (%s, %s) RETURNING id, codigo, nombre, activa",
                        (datos.codigo, datos.nombre)).fetchone()
    auditar(conn, admin.id, "crear", "area", fila["id"], {"codigo": datos.codigo})
    return fila


@router.patch("/admin/areas/{area_id}")
def editar_area(area_id: int, datos: AreaCambio, admin: Usuario = Depends(solo_admin),
                conn: psycopg.Connection = Depends(conexion)) -> dict:
    cambios = {k: v for k, v in datos.model_dump(exclude_unset=True).items() if v is not None}
    if not cambios:
        raise HTTPException(422, "No hay cambios")
    sets = ", ".join(f"{c} = %({c})s" for c in cambios)
    fila = conn.execute(f"UPDATE areas SET {sets} WHERE id = %(id)s RETURNING id, codigo, nombre, activa",
                        {**cambios, "id": area_id}).fetchone()
    if fila is None:
        raise HTTPException(404, "Área no encontrada")
    auditar(conn, admin.id, "editar", "area", area_id, cambios)
    return fila


@router.get("/admin/auditoria")
def auditoria(limite: int = Query(default=100, ge=1, le=500), _: Usuario = Depends(solo_admin),
              conn: psycopg.Connection = Depends(conexion)) -> list[dict]:
    return conn.execute(
        """SELECT au.id, au.ocurrido_en, au.accion, au.entidad, au.entidad_id, au.detalle, u.nombre AS actor
           FROM auditoria au LEFT JOIN usuarios u ON u.id = au.actor_id
           ORDER BY au.ocurrido_en DESC, au.id DESC LIMIT %s""", (limite,)).fetchall()

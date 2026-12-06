"""Catálogos (áreas, tipos de trabajo, personas) y administración de cuentas."""

from datetime import datetime
import re

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
import psycopg

from ..db import auditar, conexion
from ..modelos import AreaCambio, AreaNueva, EtapaModelo, TipoTrabajoCambio, TipoTrabajoNuevo, UsuarioCambio, UsuarioNuevo
from ..security import Usuario, hash_password, requiere, usuario_actual

router = APIRouter(prefix="/api", tags=["catálogos y administración"])

COLUMNAS_USUARIO = "u.id, u.identificador, u.nombre, r.codigo AS rol, u.area_id, a.nombre AS area, u.activo, u.creado_en"


@router.get("/areas")
def areas(_: Usuario = Depends(usuario_actual), conn: psycopg.Connection = Depends(conexion, scope="function")) -> list[dict]:
    return conn.execute("SELECT id, codigo, nombre, activa FROM areas ORDER BY nombre").fetchall()


@router.get("/tipos-trabajo")
def tipos(_: Usuario = Depends(usuario_actual), conn: psycopg.Connection = Depends(conexion, scope="function")) -> list[dict]:
    return conn.execute(
        """SELECT t.id, t.codigo, t.nombre, t.requiere_diseno,
                  coalesce(json_agg(json_build_object('posicion', p.posicion, 'actividad', p.actividad,
                                                      'area', a.nombre, 'area_id', p.area_id,
                                                      'en_paralelo', p.en_paralelo,
                                                      'traspaso_parcial', p.traspaso_parcial) ORDER BY p.posicion)
                           FILTER (WHERE p.id IS NOT NULL), '[]') AS etapas
           FROM tipos_trabajo t
           LEFT JOIN plantilla_etapas p ON p.tipo_trabajo_id = t.id
           LEFT JOIN areas a ON a.id = p.area_id
           WHERE t.activo GROUP BY t.id ORDER BY t.nombre""").fetchall()


@router.get("/personas")
def personas(rol: str | None = Query(default=None, pattern="^(operacion|coordinacion)$"),
             _: Usuario = Depends(requiere("planificar")),
             conn: psycopg.Connection = Depends(conexion, scope="function")) -> list[dict]:
    """Personas asignables a etapas (sin datos de acceso)."""
    return conn.execute(
        f"""SELECT u.id, u.nombre, r.codigo AS rol, a.nombre AS area
            FROM usuarios u JOIN roles r ON r.id = u.rol_id LEFT JOIN areas a ON a.id = u.area_id
            WHERE u.activo AND r.codigo IN ('operacion', 'coordinacion')
              {"AND r.codigo = %s" if rol else ""}
            ORDER BY r.codigo DESC, u.nombre""", (rol,) if rol else ()).fetchall()


# --------------------------------------------------------------------------- administración

solo_admin = requiere("administrar")


def _usuario(conn: psycopg.Connection, usuario_id: int) -> dict:
    fila = conn.execute(
        f"""SELECT {COLUMNAS_USUARIO} FROM usuarios u JOIN roles r ON r.id = u.rol_id
            LEFT JOIN areas a ON a.id = u.area_id WHERE u.id = %s""", (usuario_id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "Usuario no encontrado")
    return fila


@router.get("/admin/usuarios")
def listar_usuarios(_: Usuario = Depends(solo_admin), conn: psycopg.Connection = Depends(conexion, scope="function")) -> list[dict]:
    return conn.execute(
        f"""SELECT {COLUMNAS_USUARIO} FROM usuarios u JOIN roles r ON r.id = u.rol_id
            LEFT JOIN areas a ON a.id = u.area_id ORDER BY u.activo DESC, r.codigo, u.nombre""").fetchall()


@router.post("/admin/usuarios", status_code=201)
def crear_usuario(datos: UsuarioNuevo, admin: Usuario = Depends(solo_admin),
                  conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    nuevo = conn.execute(
        """INSERT INTO usuarios (identificador, nombre, password_hash, rol_id, area_id)
           SELECT %s, %s, %s, id, %s FROM roles WHERE codigo = %s RETURNING id""",
        (datos.identificador, datos.nombre, hash_password(datos.password), datos.area_id, datos.rol)).fetchone()
    auditar(conn, admin.id, "crear", "usuario", nuevo["id"], {"identificador": datos.identificador, "rol": datos.rol})
    return _usuario(conn, nuevo["id"])


@router.patch("/admin/usuarios/{usuario_id}")
def editar_usuario(usuario_id: int, datos: UsuarioCambio, admin: Usuario = Depends(solo_admin),
                   conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    _usuario(conn, usuario_id)
    if usuario_id == admin.id and (datos.activo is False or (datos.rol and datos.rol != "administracion")):
        raise HTTPException(409, "No puedes desactivar ni quitar el rol de administración a tu propia cuenta")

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
               conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    fila = conn.execute("INSERT INTO areas (codigo, nombre) VALUES (%s, %s) RETURNING id, codigo, nombre, activa",
                        (datos.codigo, datos.nombre)).fetchone()
    auditar(conn, admin.id, "crear", "area", fila["id"], {"codigo": datos.codigo})
    return fila


@router.patch("/admin/areas/{area_id}")
def editar_area(area_id: int, datos: AreaCambio, admin: Usuario = Depends(solo_admin),
                conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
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
              conn: psycopg.Connection = Depends(conexion, scope="function")) -> list[dict]:
    return conn.execute(
        """SELECT au.id, au.ocurrido_en, au.accion, au.entidad, au.entidad_id, au.detalle, u.nombre AS actor
           FROM auditoria au LEFT JOIN usuarios u ON u.id = au.actor_id
           ORDER BY au.ocurrido_en DESC, au.id DESC LIMIT %s""", (limite,)).fetchall()


# --------------------------------------------------------------------------- tipos de trabajo y rutas modelo

def _tipo(conn: psycopg.Connection, tipo_id: int) -> dict:
    fila = conn.execute(
        """SELECT t.id, t.codigo, t.nombre, t.requiere_diseno, t.activo,
                  (SELECT count(*)::int FROM ordenes_trabajo o WHERE o.tipo_trabajo_id = t.id) AS ordenes,
                  coalesce((SELECT json_agg(json_build_object('posicion', p.posicion, 'actividad', p.actividad,
                                                              'area_id', p.area_id, 'area', a.nombre,
                                                              'en_paralelo', p.en_paralelo,
                                                              'traspaso_parcial', p.traspaso_parcial) ORDER BY p.posicion)
                            FROM plantilla_etapas p JOIN areas a ON a.id = p.area_id
                            WHERE p.tipo_trabajo_id = t.id), '[]') AS etapas
           FROM tipos_trabajo t WHERE t.id = %s""", (tipo_id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "Tipo de trabajo no encontrado")
    return fila


def _guardar_ruta(conn: psycopg.Connection, tipo_id: int, etapas: list[EtapaModelo]) -> None:
    activas = {r["id"] for r in conn.execute("SELECT id FROM areas WHERE activa").fetchall()}
    if any(e.area_id not in activas for e in etapas):
        raise HTTPException(422, "Cada etapa debe ir a un área activa")
    conn.execute("DELETE FROM plantilla_etapas WHERE tipo_trabajo_id = %s", (tipo_id,))
    for i, e in enumerate(etapas):
        # La primera etapa empieza con la orden: no puede ir en paralelo ni esperar unidades.
        conn.execute(
            """INSERT INTO plantilla_etapas (tipo_trabajo_id, posicion, actividad, area_id, en_paralelo, traspaso_parcial)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (tipo_id, (i + 1) * 10, e.actividad, e.area_id, e.en_paralelo and i > 0, e.traspaso_parcial and i > 0))


@router.get("/admin/tipos-trabajo")
def listar_tipos(_: Usuario = Depends(solo_admin), conn: psycopg.Connection = Depends(conexion, scope="function")) -> list[dict]:
    ids = conn.execute("SELECT id FROM tipos_trabajo ORDER BY activo DESC, nombre").fetchall()
    return [_tipo(conn, r["id"]) for r in ids]


@router.post("/admin/tipos-trabajo", status_code=201)
def crear_tipo(datos: TipoTrabajoNuevo, admin: Usuario = Depends(solo_admin),
               conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    tipo_id = conn.execute("INSERT INTO tipos_trabajo (codigo, nombre, requiere_diseno) VALUES (%s, %s, %s) RETURNING id",
                           (datos.codigo, datos.nombre, datos.requiere_diseno)).fetchone()["id"]
    _guardar_ruta(conn, tipo_id, datos.etapas)
    auditar(conn, admin.id, "crear", "tipo_trabajo", tipo_id, {"codigo": datos.codigo, "etapas": len(datos.etapas)})
    return _tipo(conn, tipo_id)


@router.patch("/admin/tipos-trabajo/{tipo_id}")
def editar_tipo(tipo_id: int, datos: TipoTrabajoCambio, admin: Usuario = Depends(solo_admin),
                conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    """Cambia nombre, diseño, estado o la ruta modelo. Las órdenes ya creadas conservan su ruta."""
    _tipo(conn, tipo_id)
    cambios = {k: v for k, v in datos.model_dump(exclude_unset=True, exclude={"etapas"}).items() if v is not None}
    if not cambios and datos.etapas is None:
        raise HTTPException(422, "No hay cambios")
    if cambios:
        sets = ", ".join(f"{c} = %({c})s" for c in cambios)  # columnas de un modelo cerrado (extra="forbid")
        conn.execute(f"UPDATE tipos_trabajo SET {sets} WHERE id = %(id)s", {**cambios, "id": tipo_id})
    if datos.etapas is not None:
        _guardar_ruta(conn, tipo_id, datos.etapas)
    auditar(conn, admin.id, "editar", "tipo_trabajo", tipo_id,
            {**cambios, **({"etapas": len(datos.etapas)} if datos.etapas is not None else {})})
    return _tipo(conn, tipo_id)


# --------------------------------------------------------------------------- datos personales

# Cuánto de cada registro se incluye en la exportación (los más recientes primero).
LIMITE_EXPORTACION = 2000


@router.get("/admin/usuarios/{usuario_id}/datos")
def exportar_datos(usuario_id: int, admin: Usuario = Depends(solo_admin),
                   conn: psycopg.Connection = Depends(conexion, scope="function")) -> JSONResponse:
    """Todos los datos personales que el sistema guarda de una persona, en un archivo JSON.

    Atiende el derecho de acceso y portabilidad de la Ley 21.719: la persona (o administración
    a su pedido) obtiene su cuenta, sus accesos y lo que registró en el taller.
    Nunca incluye el hash de la contraseña ni los tokens de sesión.
    """
    cuenta = _usuario(conn, usuario_id)
    lim = {"id": usuario_id, "lim": LIMITE_EXPORTACION}

    def filas(sql: str) -> list[dict]:
        return conn.execute(sql + " LIMIT %(lim)s", lim).fetchall()

    datos = {
        "generado_en": datetime.now().astimezone().isoformat(timespec="seconds"),
        "finalidad": "Seguimiento de la producción del taller (aviso de privacidad de Kotoduo).",
        "cuenta": cuenta,
        "sesiones_abiertas": filas(
            "SELECT creada_en, expira_en FROM sesiones WHERE usuario_id = %(id)s ORDER BY creada_en DESC"),
        "intentos_de_acceso": filas(
            """SELECT ocurrido_en, exitoso, host(ip) AS ip FROM intentos_acceso
               WHERE lower(identificador) = lower((SELECT identificador FROM usuarios WHERE id = %(id)s))
               ORDER BY ocurrido_en DESC"""),
        "ordenes_creadas": filas(
            "SELECT codigo, creada_en FROM ordenes_trabajo WHERE creada_por = %(id)s ORDER BY creada_en DESC"),
        "cambios_de_etapa": filas(
            """SELECT o.codigo, e.actividad, h.estado_anterior, h.estado_nuevo, h.motivo, h.categoria, h.ocurrido_en
               FROM historial_etapas h JOIN etapas_orden e ON e.id = h.etapa_id
               JOIN ordenes_trabajo o ON o.id = e.orden_id
               WHERE h.actor_id = %(id)s ORDER BY h.ocurrido_en DESC"""),
        "registros_de_produccion": filas(
            """SELECT o.codigo, e.actividad, r.buenas, r.merma, r.nota, r.ocurrido_en
               FROM registros_produccion r JOIN etapas_orden e ON e.id = r.etapa_id
               JOIN ordenes_trabajo o ON o.id = e.orden_id
               WHERE r.actor_id = %(id)s ORDER BY r.ocurrido_en DESC"""),
        "disenos": filas(
            """SELECT o.codigo, d.version, d.descripcion, d.estado,
                      d.registrado_por = %(id)s AS registro, d.revisado_por = %(id)s AS reviso,
                      d.registrado_en, d.revisado_en
               FROM disenos d JOIN ordenes_trabajo o ON o.id = d.orden_id
               WHERE d.registrado_por = %(id)s OR d.revisado_por = %(id)s ORDER BY d.registrado_en DESC"""),
        "notas": filas(
            """SELECT o.codigo, n.texto, n.creada_en FROM notas_orden n JOIN ordenes_trabajo o ON o.id = n.orden_id
               WHERE n.autor_id = %(id)s ORDER BY n.creada_en DESC"""),
        "whatsapp": filas(
            """SELECT telefono, whatsapp_desde AS consentimiento_desde FROM usuarios
               WHERE id = %(id)s AND telefono IS NOT NULL"""),
        "notificaciones_whatsapp": filas(
            """SELECT n.evento, n.telefono, n.parametros, n.estado, n.creada_en, n.actualizada_en FROM notificaciones n
               WHERE n.usuario_id = %(id)s ORDER BY n.creada_en DESC"""),
        "incidencias_resueltas": filas(
            """SELECT o.codigo, e.actividad, i.abierta_en, i.resuelta_en, i.via, i.comentario
               FROM incidencias i JOIN etapas_orden e ON e.id = i.etapa_id JOIN ordenes_trabajo o ON o.id = e.orden_id
               WHERE i.resuelta_por = %(id)s ORDER BY i.resuelta_en DESC"""),
        "acciones_en_bitacora": filas(
            """SELECT accion, entidad, entidad_id, ocurrido_en FROM auditoria
               WHERE actor_id = %(id)s ORDER BY ocurrido_en DESC"""),
    }
    auditar(conn, admin.id, "exportar_datos", "usuario", usuario_id)
    nombre = "datos-" + re.sub(r"[^A-Za-z0-9._-]", "_", cuenta["identificador"]) + ".json"
    return JSONResponse(jsonable_encoder(datos), headers={"Content-Disposition": f'attachment; filename="{nombre}"'})

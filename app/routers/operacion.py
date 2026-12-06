"""Operación diaria de una orden: archivos de diseño, notas, materiales, productos, cierre,
reordenamiento de etapas y toma de trabajo por el propio operario.

Las reglas que no pueden saltarse (orden cerrada, productos congelados al iniciar, archivos
solo en versiones por revisar) viven en la BD (migración 007); aquí se validan permisos y formato.
"""

import io
import re

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
import psycopg
from psycopg.types.json import Jsonb
import segno

from ..db import auditar, conexion
from ..imagenes import ImagenInvalida, procesar
from ..modelos import Cierre, LineaCambio, LineaNueva, MaterialCambio, MaterialNuevo, Movimiento, NotaNueva
from ..security import Usuario, requiere
from .ordenes import _orden_o_404

router = APIRouter(prefix="/api", tags=["operación de la orden"])

MAX_ARCHIVO = 5 * 1024 * 1024
# Firma de los primeros bytes: el tipo se decide por el contenido, no por lo que declara el cliente.
FIRMAS = {
    "image/png": lambda b: b.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/jpeg": lambda b: b.startswith(b"\xff\xd8\xff"),
    "image/webp": lambda b: len(b) > 12 and b[:4] == b"RIFF" and b[8:12] == b"WEBP",
    "application/pdf": lambda b: b.startswith(b"%PDF-"),
}
EXTENSION = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "application/pdf": "pdf"}


def _lineas_de(conn: psycopg.Connection, orden_id: int) -> int:
    return conn.execute("SELECT count(*)::int AS n FROM lineas_orden WHERE orden_id = %s", (orden_id,)).fetchone()["n"]


def _bloquear_orden(conn: psycopg.Connection, orden_id: int) -> dict:
    fila = conn.execute("SELECT id, cierre FROM ordenes_trabajo WHERE id = %s FOR UPDATE", (orden_id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "Orden no encontrada")
    return fila


# --------------------------------------------------------------------------- archivos de diseño

async def _cuerpo(request: Request) -> bytes:
    return await request.body()


def _nombre_seguro(nombre: str, tipo: str) -> str:
    """Solo el nombre (sin rutas), con caracteres comunes y la extensión del tipo real."""
    base = nombre.replace("\\", "/").rsplit("/", 1)[-1]
    base = re.sub(r"[^\w .()-]", "_", base).strip(" .") or "diseno"
    base = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", base)[:100] or "diseno"
    return f"{base}.{EXTENSION[tipo]}"


@router.post("/disenos/{diseno_id}/archivos", status_code=201)
def adjuntar_archivo(diseno_id: int, request: Request,
                     nombre: str = Query(min_length=1, max_length=200),
                     contenido: bytes = Depends(_cuerpo),
                     usuario: Usuario = Depends(requiere("registrar_diseno")),
                     conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    """Sube una imagen (PNG, JPEG, WebP) o PDF de la versión de diseño. Cuerpo = bytes del archivo."""
    declarado = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if declarado not in FIRMAS:
        raise HTTPException(415, "Formato no admitido: usa PNG, JPG, WebP o PDF")
    if not contenido:
        raise HTTPException(422, "El archivo está vacío")
    if len(contenido) > MAX_ARCHIVO:
        raise HTTPException(413, "El archivo supera 5 MB")
    if not FIRMAS[declarado](contenido):
        raise HTTPException(415, "El contenido no corresponde al formato declarado")
    nombre_final = _nombre_seguro(nombre, declarado)
    vista = None
    if declarado != "application/pdf":
        # Sin metadatos (ubicación GPS, cámara, autor) y con copia reducida para el taller.
        try:
            contenido, vista = procesar(contenido, declarado)
        except ImagenInvalida as e:
            raise HTTPException(415, str(e)) from e
        if len(contenido) > MAX_ARCHIVO:
            raise HTTPException(413, "La imagen supera 5 MB al guardarla; redúcela o usa JPG")
    archivo_id = conn.execute("SELECT adjuntar_archivo_diseno(%s, %s, %s, %s, %s, %s) AS id",
                              (diseno_id, usuario.id, nombre_final, declarado, contenido, vista)).fetchone()["id"]
    fila = conn.execute(
        """SELECT f.id, f.diseno_id, d.orden_id, f.nombre, f.tipo_mime, f.tamano, encode(f.sha256, 'hex') AS sha256
           FROM archivos_diseno f JOIN disenos d ON d.id = f.diseno_id WHERE f.id = %s""", (archivo_id,)).fetchone()
    auditar(conn, usuario.id, "adjuntar_archivo", "orden", fila["orden_id"],
            {"diseno_id": diseno_id, "archivo_id": archivo_id, "sha256": fila["sha256"], "tamano": fila["tamano"]})
    return {**fila, "copia_taller": vista is not None}


@router.get("/archivos/{archivo_id}")
def ver_archivo(archivo_id: int, usuario: Usuario = Depends(requiere()),
                conn: psycopg.Connection = Depends(conexion, scope="function")) -> Response:
    # Quien trabaja con diseños ve el original en alta resolución; el taller recibe la copia reducida.
    reducida = "registrar_diseno" not in usuario.capacidades
    fila = conn.execute(
        f"""SELECT nombre, tipo_mime, {'coalesce(vista, contenido)' if reducida else 'contenido'} AS contenido,
                  encode(sha256, 'hex') || CASE WHEN %s AND vista IS NOT NULL THEN '-taller' ELSE '' END AS sha
           FROM archivos_diseno WHERE id = %s""", (reducida, archivo_id)).fetchone()
    if fila is None:
        raise HTTPException(404, "Archivo no encontrado")
    nombre_ascii = re.sub(r"[^A-Za-z0-9._-]", "_", fila["nombre"])
    # Las imágenes se muestran en la app; el PDF se descarga. La política "sandbox" impide
    # que un archivo abierto directamente ejecute código en el origen de la aplicación.
    disposicion = "attachment" if fila["tipo_mime"] == "application/pdf" else "inline"
    return Response(bytes(fila["contenido"]), media_type=fila["tipo_mime"], headers={
        "Content-Disposition": f'{disposicion}; filename="{nombre_ascii}"',
        "Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox",
        # Los archivos no cambian nunca (solo inserción): el teléfono puede guardarlos en caché.
        "Cache-Control": "private, max-age=86400, immutable",
        "ETag": f'"{fila["sha"]}"',
    })


# --------------------------------------------------------------------------- hoja de trabajo

@router.get("/ordenes/{orden_id}/qr.svg")
def codigo_qr(orden_id: int, request: Request, _: Usuario = Depends(requiere()),
              conn: psycopg.Connection = Depends(conexion, scope="function")) -> Response:
    """Código QR de la hoja de trabajo impresa: al escanearlo se abre la orden en el sistema.

    Solo contiene la dirección de la orden (ningún dato del cliente): quien lo escanee sin una
    cuenta del taller llega a la pantalla de ingreso."""
    _orden_o_404(conn, orden_id)
    base = request.app.state.config.url_publica or str(request.base_url).rstrip("/")
    salida = io.BytesIO()
    segno.make(f"{base}/#/orden/{orden_id}", error="m").save(
        salida, kind="svg", scale=6, border=2, dark="#111316", xmldecl=False, title=f"Orden {orden_id}")
    return Response(salida.getvalue(), media_type="image/svg+xml",
                    headers={"Cache-Control": "private, max-age=3600"})


# --------------------------------------------------------------------------- notas

@router.post("/ordenes/{orden_id}/notas", status_code=201)
def agregar_nota(orden_id: int, datos: NotaNueva, usuario: Usuario = Depends(requiere()),
                 conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    _orden_o_404(conn, orden_id)
    return conn.execute(
        """INSERT INTO notas_orden (orden_id, autor_id, texto) VALUES (%s, %s, %s)
           RETURNING id, texto, creada_en""", (orden_id, usuario.id, datos.texto)).fetchone()


# --------------------------------------------------------------------------- materiales

@router.post("/ordenes/{orden_id}/materiales", status_code=201)
def agregar_material(orden_id: int, datos: MaterialNuevo, usuario: Usuario = Depends(requiere("crear_ordenes")),
                     conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    # Ventas: solo antes de que empiece la producción y sin marcarlo disponible;
    # coordinación y administración: mientras la etapa del material no comience (función en la BD).
    _bloquear_orden(conn, orden_id)
    nuevo = conn.execute("SELECT agregar_material(%s, %s, %s, %s, %s, %s) AS id",
                         (orden_id, usuario.id, datos.etapa_id, datos.descripcion, datos.cantidad, datos.disponible)).fetchone()["id"]
    fila = conn.execute("SELECT id, descripcion, cantidad, disponible, etapa_id FROM materiales_orden WHERE id = %s",
                        (nuevo,)).fetchone()
    auditar(conn, usuario.id, "agregar_material", "orden", orden_id, {"material_id": fila["id"], "descripcion": datos.descripcion})
    return fila


def _material_o_404(conn: psycopg.Connection, material_id: int) -> dict:
    fila = conn.execute("SELECT * FROM materiales_orden WHERE id = %s", (material_id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "Material no encontrado")
    return fila


@router.patch("/materiales/{material_id}")
def marcar_material(material_id: int, datos: MaterialCambio, usuario: Usuario = Depends(requiere("planificar")),
                    conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    # Marcarlo disponible desbloquea la etapa: lo confirma coordinación, que sabe si el insumo llegó.
    m = _material_o_404(conn, material_id)
    conn.execute("SELECT marcar_material(%s, %s, %s)", (material_id, usuario.id, datos.disponible))
    fila = conn.execute("SELECT id, descripcion, disponible FROM materiales_orden WHERE id = %s", (material_id,)).fetchone()
    auditar(conn, usuario.id, "marcar_material", "orden", m["orden_id"],
            {"material_id": material_id, "disponible": datos.disponible})
    return fila


@router.delete("/materiales/{material_id}", status_code=204)
def quitar_material(material_id: int, usuario: Usuario = Depends(requiere("crear_ordenes")),
                    conn: psycopg.Connection = Depends(conexion, scope="function")) -> Response:
    m = _material_o_404(conn, material_id)
    conn.execute("SELECT quitar_material(%s, %s)", (material_id, usuario.id))
    auditar(conn, usuario.id, "quitar_material", "orden", m["orden_id"], {"descripcion": m["descripcion"]})
    return Response(status_code=204)


# --------------------------------------------------------------------------- productos

@router.post("/ordenes/{orden_id}/lineas", status_code=201)
def agregar_linea(orden_id: int, datos: LineaNueva, usuario: Usuario = Depends(requiere("crear_ordenes")),
                  conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    _bloquear_orden(conn, orden_id)
    if _lineas_de(conn, orden_id) >= 30:
        raise HTTPException(409, "Una orden admite hasta 30 productos")
    fila = conn.execute(
        """INSERT INTO lineas_orden (orden_id, producto, cantidad, especificaciones) VALUES (%s, %s, %s, %s)
           RETURNING id, producto, cantidad, especificaciones""",
        (orden_id, datos.producto, datos.cantidad, Jsonb(datos.especificaciones))).fetchone()
    auditar(conn, usuario.id, "agregar_producto", "orden", orden_id, {"linea_id": fila["id"], "producto": datos.producto})
    return fila


def _linea_o_404(conn: psycopg.Connection, linea_id: int) -> dict:
    fila = conn.execute("SELECT * FROM lineas_orden WHERE id = %s", (linea_id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "Producto no encontrado")
    return fila


@router.patch("/lineas/{linea_id}")
def editar_linea(linea_id: int, datos: LineaCambio, usuario: Usuario = Depends(requiere("crear_ordenes")),
                 conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    linea = _linea_o_404(conn, linea_id)
    _bloquear_orden(conn, linea["orden_id"])
    cambios = {k: v for k, v in datos.model_dump(exclude_unset=True).items() if v is not None}
    if not cambios:
        raise HTTPException(422, "No hay cambios")
    if "especificaciones" in cambios:
        cambios["especificaciones"] = Jsonb(cambios["especificaciones"])
    sets = ", ".join(f"{c} = %({c})s" for c in cambios if c in {"producto", "cantidad", "especificaciones"})
    fila = conn.execute(f"UPDATE lineas_orden SET {sets} WHERE id = %(id)s RETURNING id, producto, cantidad, especificaciones",
                        {**cambios, "id": linea_id}).fetchone()  # el trigger exige que la producción no haya comenzado
    auditar(conn, usuario.id, "editar_producto", "orden", linea["orden_id"],
            {"linea_id": linea_id, "antes": {"producto": linea["producto"], "cantidad": linea["cantidad"]},
             "despues": {"producto": fila["producto"], "cantidad": fila["cantidad"]}})
    return fila


@router.delete("/lineas/{linea_id}", status_code=204)
def quitar_linea(linea_id: int, usuario: Usuario = Depends(requiere("crear_ordenes")),
                 conn: psycopg.Connection = Depends(conexion, scope="function")) -> Response:
    linea = _linea_o_404(conn, linea_id)
    _bloquear_orden(conn, linea["orden_id"])
    if _lineas_de(conn, linea["orden_id"]) <= 1:
        raise HTTPException(409, "La orden debe conservar al menos un producto")
    conn.execute("DELETE FROM lineas_orden WHERE id = %s", (linea_id,))
    auditar(conn, usuario.id, "quitar_producto", "orden", linea["orden_id"], {"producto": linea["producto"]})
    return Response(status_code=204)


# --------------------------------------------------------------------------- cierre

@router.post("/ordenes/{orden_id}/cierre")
def cerrar(orden_id: int, datos: Cierre, usuario: Usuario = Depends(requiere()),
           conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    """Entregar (todas las etapas completadas) o anular (con motivo). Reglas y capacidades (entregar_ordenes,
    anular_ordenes) en cerrar_orden(): sin la capacidad responde 403."""
    conn.execute("SELECT cerrar_orden(%s, %s, %s, %s)", (orden_id, datos.cierre, usuario.id, datos.motivo))
    auditar(conn, usuario.id, "entregar" if datos.cierre == "entregada" else "anular", "orden", orden_id,
            {"motivo": datos.motivo} if datos.motivo else {})
    return _orden_o_404(conn, orden_id)


# --------------------------------------------------------------------------- etapas

@router.post("/etapas/{etapa_id}/mover")
def mover_etapa(etapa_id: int, datos: Movimiento, usuario: Usuario = Depends(requiere("planificar")),
                conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    """Intercambia la etapa con la anterior o la siguiente. Solo entre etapas pendientes."""
    etapa = conn.execute("SELECT * FROM etapas_orden WHERE id = %s", (etapa_id,)).fetchone()
    if etapa is None:
        raise HTTPException(404, "Etapa no encontrada")
    _bloquear_orden(conn, etapa["orden_id"])
    vecina = conn.execute(
        f"""SELECT * FROM etapas_orden WHERE orden_id = %s AND posicion {'<' if datos.direccion == 'subir' else '>'} %s
            ORDER BY posicion {'DESC' if datos.direccion == 'subir' else 'ASC'} LIMIT 1""",
        (etapa["orden_id"], etapa["posicion"])).fetchone()
    if vecina is None:
        raise HTTPException(409, "La etapa ya está en el extremo de la ruta")
    if etapa["estado"] != "pendiente" or vecina["estado"] != "pendiente":
        raise HTTPException(409, "Solo se reordenan etapas pendientes")
    temporal = conn.execute("SELECT max(posicion) + 1 AS p FROM etapas_orden WHERE orden_id = %s",
                            (etapa["orden_id"],)).fetchone()["p"]
    # Intercambio en tres pasos: (orden, posición) es único.
    conn.execute("UPDATE etapas_orden SET posicion = %s WHERE id = %s", (temporal, etapa_id))
    conn.execute("UPDATE etapas_orden SET posicion = %s WHERE id = %s", (etapa["posicion"], vecina["id"]))
    conn.execute("UPDATE etapas_orden SET posicion = %s WHERE id = %s", (vecina["posicion"], etapa_id))
    auditar(conn, usuario.id, "mover_etapa", "orden", etapa["orden_id"],
            {"etapa_id": etapa_id, "actividad": etapa["actividad"], "direccion": datos.direccion})
    return {"id": etapa_id, "posicion": vecina["posicion"]}


@router.post("/etapas/{etapa_id}/tomar")
def tomar_etapa(etapa_id: int, usuario: Usuario = Depends(requiere("tomar_etapas")),
                conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    """El operario toma una etapa sin responsable de su propia área, sin esperar a coordinación."""
    if usuario.area_id is None:
        raise HTTPException(409, "Tu cuenta no tiene área asignada; pide a administración que la defina")
    # Una sola sentencia condicional: si dos personas la toman a la vez, solo una lo logra.
    fila = conn.execute(
        """UPDATE etapas_orden e SET responsable_id = %(u)s
           FROM ordenes_trabajo o
           WHERE e.id = %(id)s AND o.id = e.orden_id AND o.cierre IS NULL
             AND e.responsable_id IS NULL AND e.area_id = %(area)s AND e.estado <> 'completada'
           RETURNING e.id, e.orden_id, e.actividad""",
        {"u": usuario.id, "id": etapa_id, "area": usuario.area_id}).fetchone()
    if fila is None:
        raise HTTPException(409, "La etapa ya tiene responsable o no pertenece a tu área")
    auditar(conn, usuario.id, "tomar_etapa", "orden", fila["orden_id"], {"etapa_id": etapa_id, "actividad": fila["actividad"]})
    return fila

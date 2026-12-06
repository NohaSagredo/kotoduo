"""Órdenes de trabajo, su ruta de etapas, diseños e historial."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
import psycopg
from psycopg.types.json import Jsonb

from ..db import auditar, conexion
from ..modelos import (DisenoNuevo, EtapaCambio, EtapaNueva, OrdenCambio, OrdenNueva, ProduccionNueva, Revision,
                       Transicion)
from ..security import Usuario, requiere, usuario_actual

router = APIRouter(prefix="/api", tags=["órdenes"])


EstadoFiltro = Literal["sin_planificar", "pendiente", "en_proceso", "pausada", "completada", "entregada", "anulada"]
CERRADAS = {"entregada", "anulada"}
# Primero lo urgente, luego lo que vence antes.
ORDEN_COLA = "(prioridad = 'urgente') DESC, fecha_compromiso NULLS LAST"
DisenoFiltro = Literal["sin_diseno", "pendiente", "aprobado", "rechazado", "no_requerido"]


def _orden_o_404(conn: psycopg.Connection, orden_id: int) -> dict:
    fila = conn.execute("SELECT * FROM resumen_ordenes WHERE id = %s", (orden_id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "Orden no encontrada")
    return fila


def _validar_responsable(conn: psycopg.Connection, responsable_id: int | None) -> None:
    if responsable_id is None:
        return
    fila = conn.execute(
        """SELECT r.codigo FROM usuarios u JOIN roles r ON r.id = u.rol_id
           WHERE u.id = %s AND u.activo""", (responsable_id,)).fetchone()
    if fila is None or fila["codigo"] not in ("operacion", "coordinacion"):
        raise HTTPException(422, "El responsable debe ser un usuario activo de operación o coordinación")


def _validar_area(conn: psycopg.Connection, area_id: int) -> None:
    if conn.execute("SELECT 1 FROM areas WHERE id = %s AND activa", (area_id,)).fetchone() is None:
        raise HTTPException(422, "Área inexistente o inactiva")


# --------------------------------------------------------------------------- consulta

@router.get("/ordenes")
def listar(q: str | None = Query(default=None, max_length=60),
           estado: list[EstadoFiltro] = Query(default=[], max_length=5),
           area_id: int | None = Query(default=None, gt=0),
           diseno: list[DisenoFiltro] = Query(default=[], max_length=5),
           atrasadas: bool = False,
           prioridad: Literal["normal", "urgente"] | None = None,
           limite: int = Query(default=100, ge=1, le=500),
           _: Usuario = Depends(requiere()),
           conn: psycopg.Connection = Depends(conexion, scope="function")) -> list[dict]:
    condiciones, params = [], {}
    if q:
        # Búsqueda parametrizada: los comodines escritos por el usuario se escapan.
        patron = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        condiciones.append("(codigo ILIKE %(q)s OR cliente ILIKE %(q)s OR descripcion ILIKE %(q)s)")
        params["q"] = patron
    # Se aceptan varios valores para que cada indicador del tablero tenga un filtro equivalente
    # (hallazgo AUD-02: "Por iniciar" contaba pendiente + sin_planificar y filtraba solo pendiente).
    if estado:
        condiciones.append("estado = ANY(%(estado)s)")
        params["estado"] = list(estado)
    if not CERRADAS & set(estado):
        # Las órdenes entregadas o anuladas salen del tablero salvo que se pidan explícitamente.
        condiciones.append("cierre IS NULL")
    if prioridad:
        condiciones.append("prioridad = %(prioridad)s")
        params["prioridad"] = prioridad
    if area_id:
        condiciones.append("area_actual_id = %(area)s")
        params["area"] = area_id
    if diseno:
        condiciones.append("estado_diseno = ANY(%(diseno)s)")
        params["diseno"] = list(diseno)
    if atrasadas:
        condiciones.append("estado NOT IN ('completada', 'entregada', 'anulada') AND fecha_compromiso < current_date")
    where = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
    params["limite"] = limite
    return conn.execute(
        f"""SELECT * FROM resumen_ordenes {where}
            ORDER BY (cierre IS NOT NULL), (estado = 'completada'), {ORDEN_COLA}, id DESC
            LIMIT %(limite)s""",
        params,
    ).fetchall()


@router.get("/ordenes/resumen")
def indicadores(_: Usuario = Depends(requiere()),
                conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    fila = conn.execute(
        """SELECT count(*) FILTER (WHERE estado = 'en_proceso')::int AS en_proceso,
                  count(*) FILTER (WHERE estado = 'pausada')::int AS pausadas,
                  count(*) FILTER (WHERE estado IN ('pendiente', 'sin_planificar'))::int AS por_iniciar,
                  count(*) FILTER (WHERE estado = 'completada')::int AS completadas,
                  count(*) FILTER (WHERE estado_diseno IN ('pendiente', 'sin_diseno', 'rechazado'))::int AS diseno_pendiente,
                  count(*) FILTER (WHERE estado <> 'completada' AND fecha_compromiso < current_date)::int AS atrasadas,
                  count(*) FILTER (WHERE prioridad = 'urgente')::int AS urgentes
           FROM resumen_ordenes WHERE cierre IS NULL""").fetchone()
    return fila


# La última incidencia de la etapa (abierta o resuelta, con su comentario): la pantalla la muestra si está detenida.
INCIDENCIA_ETAPA = """(SELECT json_build_object('id', i.id, 'abierta_en', i.abierta_en, 'resuelta_en', i.resuelta_en,
                                                 'via', i.via, 'comentario', i.comentario, 'resuelta_por', ur.nombre)
                        FROM incidencias i LEFT JOIN usuarios ur ON ur.id = i.resuelta_por
                        WHERE i.etapa_id = e.id ORDER BY i.abierta_en DESC, i.id DESC LIMIT 1) AS incidencia"""


@router.get("/ordenes/{orden_id}")
def detalle(orden_id: int, usuario: Usuario = Depends(requiere()),
            conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    orden = _orden_o_404(conn, orden_id)
    extra = conn.execute(
        """SELECT o.requiere_diseno, u.nombre AS cerrada_por, t.codigo AS tipo_codigo FROM ordenes_trabajo o
           LEFT JOIN usuarios u ON u.id = o.cerrada_por
           LEFT JOIN tipos_trabajo t ON t.id = o.tipo_trabajo_id WHERE o.id = %s""", (orden_id,)).fetchone()
    orden.update(extra)
    orden["cantidad_total"] = conn.execute(
        "SELECT coalesce(sum(cantidad), 0)::int AS n FROM lineas_orden WHERE orden_id = %s", (orden_id,)).fetchone()["n"]
    orden["lineas"] = conn.execute(
        "SELECT id, producto, cantidad, especificaciones FROM lineas_orden WHERE orden_id = %s ORDER BY id",
        (orden_id,)).fetchall()
    orden["etapas"] = conn.execute(
        """SELECT e.id, e.posicion, e.actividad, e.estado, e.area_id, a.nombre AS area,
                  e.en_paralelo, e.traspaso_parcial,
                  CASE WHEN e.estado = 'pendiente' THEN motivo_espera(e.id) END AS espera,
                  etapa_disponible(e.id) AS disponible, bloqueo_etapa(e.id) AS bloqueo,
                  acciones_etapa(e.id, %(actor)s) AS acciones,
                  unidades_recibidas(e.id) AS recibidas,
                  e.responsable_id, u.nombre AS responsable,
                  (SELECT coalesce(sum(p.buenas), 0)::int FROM registros_produccion p WHERE p.etapa_id = e.id) AS buenas,
                  (SELECT coalesce(sum(p.merma), 0)::int FROM registros_produccion p WHERE p.etapa_id = e.id) AS merma,
                  (SELECT h.motivo FROM historial_etapas h
                   WHERE h.etapa_id = e.id AND h.estado_nuevo = 'pausada'
                   ORDER BY h.ocurrido_en DESC LIMIT 1) AS motivo_pausa,
                  (SELECT h.categoria FROM historial_etapas h
                   WHERE h.etapa_id = e.id AND h.estado_nuevo = 'pausada'
                   ORDER BY h.ocurrido_en DESC LIMIT 1) AS categoria_pausa,
                  materiales_faltantes(e.id) AS materiales_faltantes, """ + INCIDENCIA_ETAPA + """
           FROM etapas_orden e
           JOIN areas a ON a.id = e.area_id
           LEFT JOIN usuarios u ON u.id = e.responsable_id
           WHERE e.orden_id = %(orden)s ORDER BY e.posicion""", {"orden": orden_id, "actor": usuario.id}).fetchall()
    # Incidencias: lo que reportó el operario y, si ya se resolvió, quién, cuándo, por qué vía y su comentario.
    orden["incidencias"] = conn.execute(
        """SELECT i.id, i.etapa_id, e.actividad, a.nombre AS area, i.abierta_en, h.categoria, h.motivo, ua.nombre AS reporto,
                  i.resuelta_en, i.via, i.comentario, ur.nombre AS resuelta_por
           FROM incidencias i
           JOIN historial_etapas h ON h.id = i.evento_id
           JOIN etapas_orden e ON e.id = i.etapa_id
           JOIN areas a ON a.id = e.area_id
           JOIN usuarios ua ON ua.id = h.actor_id
           LEFT JOIN usuarios ur ON ur.id = i.resuelta_por
           WHERE e.orden_id = %s ORDER BY i.abierta_en DESC, i.id DESC""", (orden_id,)).fetchall()
    orden["disenos"] = conn.execute(
        """SELECT d.id, d.version, d.descripcion, d.referencia, d.estado, d.observaciones,
                  d.registrado_en, ur.nombre AS registrado_por, d.revisado_en, uv.nombre AS revisado_por
           FROM disenos d
           JOIN usuarios ur ON ur.id = d.registrado_por
           LEFT JOIN usuarios uv ON uv.id = d.revisado_por
           WHERE d.orden_id = %s ORDER BY d.version DESC""", (orden_id,)).fetchall()
    archivos = conn.execute(
        """SELECT f.id, f.diseno_id, f.nombre, f.tipo_mime, f.tamano, encode(f.sha256, 'hex') AS sha256,
                  f.subido_en, u.nombre AS subido_por
           FROM archivos_diseno f JOIN disenos d ON d.id = f.diseno_id JOIN usuarios u ON u.id = f.subido_por
           WHERE d.orden_id = %s ORDER BY f.id""", (orden_id,)).fetchall()
    for d in orden["disenos"]:
        d["archivos"] = [f for f in archivos if f["diseno_id"] == d["id"]]
    orden["notas"] = conn.execute(
        """SELECT n.id, n.texto, n.creada_en, u.nombre AS autor, r.codigo AS rol_autor
           FROM notas_orden n JOIN usuarios u ON u.id = n.autor_id JOIN roles r ON r.id = u.rol_id
           WHERE n.orden_id = %s ORDER BY n.creada_en DESC, n.id DESC""", (orden_id,)).fetchall()
    orden["materiales"] = conn.execute(
        """SELECT m.id, m.descripcion, m.cantidad, m.disponible, m.etapa_id, e.actividad AS etapa,
                  m.actualizado_en, u.nombre AS actualizado_por
           FROM materiales_orden m JOIN usuarios u ON u.id = m.actualizado_por
           LEFT JOIN etapas_orden e ON e.id = m.etapa_id
           WHERE m.orden_id = %s ORDER BY m.disponible, m.id""", (orden_id,)).fetchall()
    orden["produccion"] = conn.execute(
        """SELECT p.id, p.ocurrido_en, e.actividad, p.buenas, p.merma, p.nota, u.nombre AS actor
           FROM registros_produccion p
           JOIN etapas_orden e ON e.id = p.etapa_id
           JOIN usuarios u ON u.id = p.actor_id
           WHERE e.orden_id = %s ORDER BY p.ocurrido_en DESC, p.id DESC""", (orden_id,)).fetchall()
    orden["historial"] = conn.execute(
        """SELECT h.id, h.etapa_id, h.ocurrido_en, e.actividad, a.nombre AS area, h.estado_anterior, h.estado_nuevo,
                  h.motivo, h.categoria, u.nombre AS actor
           FROM historial_etapas h
           JOIN etapas_orden e ON e.id = h.etapa_id
           JOIN areas a ON a.id = e.area_id
           JOIN usuarios u ON u.id = h.actor_id
           WHERE e.orden_id = %s ORDER BY h.ocurrido_en DESC, h.id DESC""", (orden_id,)).fetchall()
    if "planificar" not in usuario.capacidades:
        # La bitácora administrativa solo la ven coordinación y administración (AUD-03).
        orden["auditoria"] = []
        return orden
    orden["auditoria"] = conn.execute(
        """SELECT au.ocurrido_en, au.accion, au.detalle, u.nombre AS actor
           FROM auditoria au LEFT JOIN usuarios u ON u.id = au.actor_id
           WHERE au.entidad = 'orden' AND au.entidad_id = %s
           ORDER BY au.ocurrido_en DESC, au.id DESC""", (orden_id,)).fetchall()
    return orden


@router.get("/mi-trabajo")
def mi_trabajo(usuario: Usuario = Depends(requiere("operar_etapas")),
               conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    """Etapas asignadas al usuario y, aparte, trabajo sin asignar de su área."""
    consulta = """
        SELECT e.id, e.posicion, e.actividad, e.estado, a.nombre AS area,
               o.id AS orden_id, o.codigo, o.cliente, o.descripcion, o.fecha_compromiso,
               r.estado_diseno, sig.actividad AS siguiente_actividad, sig.area AS siguiente_area,
               -- Disponible: ya empezó o la ruta permite iniciarla (secuencial, en paralelo o con traspaso).
               etapa_disponible(e.id) AS disponible, bloqueo_etapa(e.id) AS bloqueo,
               acciones_etapa(e.id, %(actor)s) AS acciones,
               CASE WHEN e.estado = 'pendiente' THEN motivo_espera(e.id) END AS espera,
               unidades_recibidas(e.id) AS recibidas, e.en_paralelo, e.traspaso_parcial,
               (SELECT coalesce(sum(p.buenas), 0)::int FROM registros_produccion p WHERE p.etapa_id = e.id) AS buenas,
               (SELECT coalesce(sum(p.merma), 0)::int FROM registros_produccion p WHERE p.etapa_id = e.id) AS merma,
               (SELECT coalesce(sum(l.cantidad), 0)::int FROM lineas_orden l WHERE l.orden_id = o.id) AS cantidad_total,
               (SELECT h.motivo FROM historial_etapas h WHERE h.etapa_id = e.id AND h.estado_nuevo = 'pausada'
                ORDER BY h.ocurrido_en DESC LIMIT 1) AS motivo_pausa,
               (SELECT h.categoria FROM historial_etapas h WHERE h.etapa_id = e.id AND h.estado_nuevo = 'pausada'
                ORDER BY h.ocurrido_en DESC LIMIT 1) AS categoria_pausa,
               o.prioridad, materiales_faltantes(e.id) AS materiales_faltantes,
               (SELECT count(*)::int FROM notas_orden n WHERE n.orden_id = o.id) AS notas,
               (SELECT count(*)::int FROM incidencias i JOIN etapas_orden x ON x.id = i.etapa_id
                WHERE x.orden_id = o.id) AS incidencias,
               """ + INCIDENCIA_ETAPA + """,
               dis.archivo_id AS diseno_archivo_id, dis.tipo_mime AS diseno_tipo, dis.descripcion AS diseno_descripcion,
               dis.version AS diseno_version, dis.imagenes AS diseno_imagenes,
               (SELECT t.codigo FROM tipos_trabajo t WHERE t.id = o.tipo_trabajo_id) AS tipo_codigo
        FROM etapas_orden e
        JOIN ordenes_trabajo o ON o.id = e.orden_id
        JOIN resumen_ordenes r ON r.id = o.id
        JOIN areas a ON a.id = e.area_id
        -- El operario ve la última versión del diseño y su primer archivo (lo que debe producir).
        LEFT JOIN LATERAL (
            SELECT d.version, d.descripcion, f.id AS archivo_id, f.tipo_mime,
                   (SELECT coalesce(json_agg(json_build_object('id', i.id, 'nombre', i.nombre) ORDER BY i.id), '[]')
                    FROM archivos_diseno i WHERE i.diseno_id = d.id AND i.tipo_mime LIKE 'image/%%') AS imagenes
            FROM disenos d LEFT JOIN LATERAL (
                SELECT id, tipo_mime FROM archivos_diseno WHERE diseno_id = d.id
                ORDER BY (tipo_mime LIKE 'image/%%') DESC, id LIMIT 1) f ON true
            WHERE d.orden_id = o.id ORDER BY d.version DESC LIMIT 1
        ) dis ON true
        -- Lo que sigue después de esta etapa: la primera que no corre en paralelo con ella.
        LEFT JOIN LATERAL (
            SELECT x.actividad, ax.nombre AS area FROM etapas_orden x JOIN areas ax ON ax.id = x.area_id
            WHERE x.orden_id = o.id AND x.posicion > e.posicion AND NOT x.en_paralelo
            ORDER BY x.posicion LIMIT 1
        ) sig ON true
        WHERE e.estado <> 'completada' AND o.cierre IS NULL AND {filtro}
        ORDER BY etapa_disponible(e.id) DESC, (e.estado = 'en_proceso') DESC,
                 (o.prioridad = 'urgente') DESC, o.fecha_compromiso NULLS LAST, e.posicion
        LIMIT 100"""
    asignadas = conn.execute(consulta.format(filtro="e.responsable_id = %(actor)s"), {"actor": usuario.id}).fetchall()
    del_area = []
    if usuario.area_id:
        del_area = conn.execute(consulta.format(filtro="e.responsable_id IS NULL AND e.area_id = %(area)s"),
                                {"actor": usuario.id, "area": usuario.area_id}).fetchall()
    return {"asignadas": asignadas, "sin_asignar_area": del_area}


# --------------------------------------------------------------------------- creación y edición

@router.post("/ordenes", status_code=201)
def crear(datos: OrdenNueva, usuario: Usuario = Depends(requiere("crear_ordenes")),
          conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    orden_id = insertar_orden(conn, datos, usuario)
    return _orden_o_404(conn, orden_id)


def insertar_orden(conn: psycopg.Connection, datos: OrdenNueva, usuario: Usuario, origen: str | None = None) -> int:
    """Crea la orden con sus productos, materiales y la ruta modelo de su tipo de trabajo."""
    requiere_diseno = True if datos.requiere_diseno is None else datos.requiere_diseno
    plantilla = []
    if datos.tipo_trabajo_id is not None:
        tipo = conn.execute("SELECT * FROM tipos_trabajo WHERE id = %s AND activo",
                            (datos.tipo_trabajo_id,)).fetchone()
        if tipo is None:
            raise HTTPException(422, "Tipo de trabajo inexistente")
        if datos.requiere_diseno is None:
            requiere_diseno = tipo["requiere_diseno"]
        plantilla = conn.execute(
            """SELECT posicion, actividad, area_id, en_paralelo, traspaso_parcial
               FROM plantilla_etapas WHERE tipo_trabajo_id = %s ORDER BY posicion""",
            (tipo["id"],)).fetchall()

    orden_id = conn.execute(
        """INSERT INTO ordenes_trabajo (codigo, cliente, descripcion, fecha_compromiso, creada_por,
                                        tipo_trabajo_id, requiere_diseno, prioridad)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (datos.codigo, datos.cliente, datos.descripcion, datos.fecha_compromiso, usuario.id,
         datos.tipo_trabajo_id, requiere_diseno, datos.prioridad),
    ).fetchone()["id"]
    for linea in datos.lineas:
        conn.execute(
            "INSERT INTO lineas_orden (orden_id, producto, cantidad, especificaciones) VALUES (%s, %s, %s, %s)",
            (orden_id, linea.producto, linea.cantidad, Jsonb(linea.especificaciones)))
    for paso in plantilla:
        conn.execute(
            """INSERT INTO etapas_orden (orden_id, posicion, actividad, area_id, en_paralelo, traspaso_parcial)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (orden_id, paso["posicion"], paso["actividad"], paso["area_id"], paso["en_paralelo"], paso["traspaso_parcial"]))
    for m in datos.materiales:
        if m.etapa_id is not None:
            raise HTTPException(422, "Al crear la orden los materiales son generales; asígnalos a una etapa después")
        # La función valida el perfil: ventas no puede dejarlo como disponible.
        conn.execute("SELECT agregar_material(%s, %s, NULL, %s, %s, %s)",
                     (orden_id, usuario.id, m.descripcion, m.cantidad, m.disponible))
    auditar(conn, usuario.id, "crear", "orden", orden_id,
            {"codigo": datos.codigo, "lineas": len(datos.lineas), "etapas_plantilla": len(plantilla),
             "prioridad": datos.prioridad, "materiales": len(datos.materiales),
             **({"origen": origen} if origen else {})})
    return orden_id


@router.patch("/ordenes/{orden_id}")
def editar(orden_id: int, datos: OrdenCambio, usuario: Usuario = Depends(requiere("crear_ordenes")),
           conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    cambios = datos.model_dump(exclude_unset=True)
    if not cambios:
        raise HTTPException(422, "No hay cambios")
    if "descripcion" in cambios and cambios["descripcion"] is None:
        raise HTTPException(422, "La descripción no puede quedar vacía")
    _orden_o_404(conn, orden_id)
    if "prioridad" in cambios and cambios["prioridad"] is None:
        raise HTTPException(422, "Prioridad no válida")
    columnas = {"cliente", "descripcion", "fecha_compromiso", "prioridad"}  # lista blanca de columnas
    sets = ", ".join(f"{c} = %({c})s" for c in cambios if c in columnas)
    conn.execute(f"UPDATE ordenes_trabajo SET {sets} WHERE id = %(id)s", {**cambios, "id": orden_id})
    auditar(conn, usuario.id, "editar", "orden", orden_id, {k: str(v) for k, v in cambios.items()})
    return _orden_o_404(conn, orden_id)


@router.post("/ordenes/{orden_id}/etapas", status_code=201)
def agregar_etapa(orden_id: int, datos: EtapaNueva, usuario: Usuario = Depends(requiere("planificar")),
                  conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    conn.execute("SELECT 1 FROM ordenes_trabajo WHERE id = %s FOR UPDATE", (orden_id,))
    orden = _orden_o_404(conn, orden_id)
    if orden["estado"] == "completada":
        raise HTTPException(409, "La orden ya está completada")
    _validar_area(conn, datos.area_id)
    _validar_responsable(conn, datos.responsable_id)
    etapa = conn.execute(
        """INSERT INTO etapas_orden (orden_id, posicion, actividad, area_id, responsable_id, en_paralelo, traspaso_parcial)
           SELECT %s, coalesce(max(posicion), 0) + 10, %s, %s, %s, %s, %s FROM etapas_orden WHERE orden_id = %s
           RETURNING id, posicion""",
        (orden_id, datos.actividad, datos.area_id, datos.responsable_id, datos.en_paralelo, datos.traspaso_parcial,
         orden_id)).fetchone()
    auditar(conn, usuario.id, "agregar_etapa", "orden", orden_id,
            {"etapa_id": etapa["id"], "actividad": datos.actividad})
    return etapa


def _etapa_o_404(conn: psycopg.Connection, etapa_id: int) -> dict:
    fila = conn.execute("SELECT * FROM etapas_orden WHERE id = %s", (etapa_id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "Etapa no encontrada")
    return fila


@router.patch("/etapas/{etapa_id}")
def editar_etapa(etapa_id: int, datos: EtapaCambio, usuario: Usuario = Depends(requiere("planificar")),
                 conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    etapa = _etapa_o_404(conn, etapa_id)
    if etapa["estado"] == "completada":
        raise HTTPException(409, "Una etapa completada no se modifica")
    cambios: dict = {}
    if datos.actividad is not None:
        cambios["actividad"] = datos.actividad
    if datos.area_id is not None:
        _validar_area(conn, datos.area_id)
        cambios["area_id"] = datos.area_id
    if datos.quitar_responsable:
        cambios["responsable_id"] = None
    elif datos.responsable_id is not None:
        _validar_responsable(conn, datos.responsable_id)
        cambios["responsable_id"] = datos.responsable_id
    for forma in ("en_paralelo", "traspaso_parcial"):
        if getattr(datos, forma) is not None:
            cambios[forma] = getattr(datos, forma)
    # Las dos formas se excluyen: activar una apaga la otra.
    if cambios.get("en_paralelo"):
        cambios["traspaso_parcial"] = False
    elif cambios.get("traspaso_parcial"):
        cambios["en_paralelo"] = False
    if not cambios:
        raise HTTPException(422, "No hay cambios")
    sets = ", ".join(f"{c} = %({c})s" for c in cambios)
    conn.execute(f"UPDATE etapas_orden SET {sets} WHERE id = %(id)s", {**cambios, "id": etapa_id})
    auditar(conn, usuario.id, "editar_etapa", "orden", etapa["orden_id"],
            {"etapa_id": etapa_id, **{k: v for k, v in cambios.items()}})
    return _etapa_o_404(conn, etapa_id)


@router.delete("/etapas/{etapa_id}", status_code=204)
def eliminar_etapa(etapa_id: int, usuario: Usuario = Depends(requiere("planificar")),
                   conn: psycopg.Connection = Depends(conexion, scope="function")) -> Response:
    etapa = _etapa_o_404(conn, etapa_id)
    conn.execute("DELETE FROM etapas_orden WHERE id = %s", (etapa_id,))  # el trigger exige 'pendiente'
    auditar(conn, usuario.id, "eliminar_etapa", "orden", etapa["orden_id"],
            {"etapa_id": etapa_id, "actividad": etapa["actividad"]})
    return Response(status_code=204)


@router.post("/etapas/{etapa_id}/transicion")
def cambiar_estado(etapa_id: int, datos: Transicion, usuario: Usuario = Depends(requiere("operar_etapas")),
                   conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    etapa = _etapa_o_404(conn, etapa_id)
    # Reglas de transición, asignación, orden de etapas y diseño: se validan en la BD.
    evento = conn.execute("SELECT cambiar_estado_etapa(%s, %s, %s, %s, %s) AS id",
                          (etapa_id, datos.estado, usuario.id, datos.motivo, datos.categoria)).fetchone()["id"]
    orden = _orden_o_404(conn, etapa["orden_id"])
    return {"evento_id": evento, "orden": orden}


@router.post("/etapas/{etapa_id}/produccion", status_code=201)
def registrar_produccion(etapa_id: int, datos: ProduccionNueva, usuario: Usuario = Depends(requiere("operar_etapas")),
                         conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    """Registra unidades buenas y merma de una etapa en proceso (reglas validadas en la BD)."""
    _etapa_o_404(conn, etapa_id)
    conn.execute("SELECT registrar_produccion(%s, %s, %s, %s, %s)",
                 (etapa_id, usuario.id, datos.buenas, datos.merma, datos.nota))
    return conn.execute(
        """SELECT e.id AS etapa_id,
                  coalesce(sum(p.buenas), 0)::int AS buenas, coalesce(sum(p.merma), 0)::int AS merma,
                  (SELECT coalesce(sum(cantidad), 0)::int FROM lineas_orden WHERE orden_id = e.orden_id) AS cantidad_total
           FROM etapas_orden e LEFT JOIN registros_produccion p ON p.etapa_id = e.id
           WHERE e.id = %s GROUP BY e.id""", (etapa_id,)).fetchone()


# --------------------------------------------------------------------------- diseño

@router.get("/disenos/pendientes")
def disenos_pendientes(_: Usuario = Depends(requiere("registrar_diseno")),
                       conn: psycopg.Connection = Depends(conexion, scope="function")) -> list[dict]:
    return conn.execute(
        """SELECT r.id AS orden_id, r.codigo, r.cliente, r.descripcion, r.fecha_compromiso, r.estado_diseno,
                  d.id AS diseno_id, d.version, d.descripcion AS diseno, d.referencia, d.observaciones,
                  d.registrado_en, r.prioridad,
                  (SELECT t.codigo FROM ordenes_trabajo o JOIN tipos_trabajo t ON t.id = o.tipo_trabajo_id
                   WHERE o.id = r.id) AS tipo_codigo,
                  (SELECT coalesce(json_agg(json_build_object('id', f.id, 'nombre', f.nombre, 'tipo_mime', f.tipo_mime)
                                            ORDER BY f.id), '[]')
                   FROM archivos_diseno f WHERE f.diseno_id = d.id) AS archivos
           FROM resumen_ordenes r
           LEFT JOIN LATERAL (SELECT * FROM disenos WHERE orden_id = r.id ORDER BY version DESC LIMIT 1) d ON true
           WHERE r.estado_diseno IN ('pendiente', 'sin_diseno', 'rechazado') AND r.cierre IS NULL
           ORDER BY (r.estado_diseno = 'pendiente') DESC, (r.prioridad = 'urgente') DESC,
                    r.fecha_compromiso NULLS LAST, r.id""").fetchall()


@router.post("/ordenes/{orden_id}/disenos", status_code=201)
def registrar_diseno(orden_id: int, datos: DisenoNuevo, usuario: Usuario = Depends(requiere("registrar_diseno")),
                     conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    diseno_id = conn.execute("SELECT registrar_diseno(%s, %s, %s, %s) AS id",
                             (orden_id, usuario.id, datos.descripcion, datos.referencia)).fetchone()["id"]
    auditar(conn, usuario.id, "registrar_diseno", "orden", orden_id, {"diseno_id": diseno_id})
    return conn.execute("SELECT * FROM disenos WHERE id = %s", (diseno_id,)).fetchone()


@router.post("/disenos/{diseno_id}/revision")
def revisar_diseno(diseno_id: int, datos: Revision, usuario: Usuario = Depends(requiere("revisar_diseno")),
                   conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    conn.execute("SELECT revisar_diseno(%s, %s, %s, %s)",
                 (diseno_id, datos.decision, usuario.id, datos.observaciones))
    fila = conn.execute("SELECT * FROM disenos WHERE id = %s", (diseno_id,)).fetchone()
    auditar(conn, usuario.id, "revisar_diseno", "orden", fila["orden_id"],
            {"diseno_id": diseno_id, "decision": datos.decision})
    return fila

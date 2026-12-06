"""Avisos dentro de la app: lo que cada perfil necesita saber sin preguntar.

* Operación: una etapa suya (o libre en su área) ya se puede iniciar, o se aprobó el diseño
  de un trabajo que tiene pendiente.
* Coordinación y administración: incidencias sin resolver (etapas detenidas) y órdenes listas para entregar.
* Ventas: órdenes listas para entregar.
* Diseño: versiones por revisar.

No se guarda nada nuevo: los avisos se derivan del historial que el taller ya registra. El
navegador consulta cada minuto y recuerda qué avisos ya se vieron; en HTTPS además puede
mostrarlos como notificación del sistema.
"""

from fastapi import APIRouter, Depends
import psycopg

from ..db import conexion
from ..security import Usuario, requiere

router = APIRouter(prefix="/api", tags=["avisos"])

RECIENTE = "now() - interval '3 days'"

# Etapas que la persona puede hacer: asignadas a ella o libres en su área.
MIAS = "(x.responsable_id = %(u)s OR (x.responsable_id IS NULL AND x.area_id = %(area)s))"

CONSULTAS = {
    "disponible": f"""
        SELECT DISTINCT ON (x.id) 'h' || h.id AS id, 'disponible' AS tipo, h.ocurrido_en, o.id AS orden_id, o.codigo,
               x.actividad, NULL::text AS detalle
        FROM historial_etapas h
        JOIN etapas_orden e ON e.id = h.etapa_id
        JOIN ordenes_trabajo o ON o.id = e.orden_id AND o.cierre IS NULL
        JOIN etapas_orden x ON x.orden_id = o.id AND x.estado = 'pendiente' AND x.posicion > e.posicion
        WHERE h.estado_nuevo = 'completada' AND h.ocurrido_en > {RECIENTE} AND {MIAS}
          AND etapa_disponible(x.id)
        ORDER BY x.id, h.ocurrido_en DESC""",
    "diseno_aprobado": f"""
        SELECT 'd' || d.id AS id, 'diseno_aprobado' AS tipo, d.revisado_en AS ocurrido_en, o.id AS orden_id, o.codigo,
               NULL AS actividad, 'versión ' || d.version AS detalle
        FROM disenos d JOIN ordenes_trabajo o ON o.id = d.orden_id AND o.cierre IS NULL
        WHERE d.estado = 'aprobado' AND d.revisado_en > {RECIENTE}
          AND EXISTS (SELECT 1 FROM etapas_orden x WHERE x.orden_id = o.id AND x.estado = 'pendiente' AND {MIAS})""",
    "detenida": f"""
        SELECT DISTINCT ON (e.id) 'h' || h.id AS id, 'detenida' AS tipo, h.ocurrido_en, o.id AS orden_id, o.codigo,
               e.actividad, h.motivo AS detalle, h.categoria, i.id AS incidencia_id, u.nombre AS reporto
        FROM historial_etapas h
        JOIN etapas_orden e ON e.id = h.etapa_id AND e.estado = 'pausada'
        -- Una incidencia ya resuelta deja de avisar, aunque la etapa siga detenida hasta que la reanuden.
        JOIN incidencias i ON i.evento_id = h.id AND i.resuelta_en IS NULL
        JOIN usuarios u ON u.id = h.actor_id
        JOIN ordenes_trabajo o ON o.id = e.orden_id AND o.cierre IS NULL
        WHERE h.estado_nuevo = 'pausada' AND h.ocurrido_en > {RECIENTE}
        ORDER BY e.id, h.ocurrido_en DESC""",
    "lista": f"""
        SELECT 'c' || r.id AS id, 'lista' AS tipo, t.ocurrido_en, r.id AS orden_id, r.codigo,
               NULL AS actividad, r.cliente AS detalle
        FROM resumen_ordenes r
        CROSS JOIN LATERAL (SELECT max(h.ocurrido_en) AS ocurrido_en FROM historial_etapas h
                            JOIN etapas_orden e ON e.id = h.etapa_id WHERE e.orden_id = r.id) t
        WHERE r.estado = 'completada' AND t.ocurrido_en > {RECIENTE}""",
    "diseno_pendiente": f"""
        SELECT 'v' || d.id AS id, 'diseno_pendiente' AS tipo, d.registrado_en AS ocurrido_en, o.id AS orden_id, o.codigo,
               NULL AS actividad, 'versión ' || d.version AS detalle
        FROM disenos d JOIN ordenes_trabajo o ON o.id = d.orden_id AND o.cierre IS NULL
        WHERE d.estado = 'pendiente' AND d.registrado_en > {RECIENTE}""",
}

POR_ROL = {
    "operacion": ("disponible", "diseno_aprobado"),
    "coordinacion": ("detenida", "lista"),
    "administracion": ("detenida", "lista", "diseno_pendiente"),
    "ventas": ("lista",),
    "diseno": ("diseno_pendiente",),
}


@router.get("/avisos")
def avisos(usuario: Usuario = Depends(requiere()), conn: psycopg.Connection = Depends(conexion, scope="function")) -> list[dict]:
    """Avisos de los últimos 3 días para el perfil de quien consulta, del más reciente al más antiguo."""
    p = {"u": usuario.id, "area": usuario.area_id}
    filas = []
    for tipo in POR_ROL[usuario.rol]:
        filas += conn.execute(CONSULTAS[tipo], p).fetchall()
    filas.sort(key=lambda f: f["ocurrido_en"], reverse=True)
    return filas[:30]

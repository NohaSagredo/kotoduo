"""Indicadores de gestión: dónde se demora el trabajo, cuánto se pierde y si se cumple al cliente.

Todo se calcula a partir de lo que el taller ya registra al trabajar (historial de etapas,
registros de producción y cierres de órdenes): no hay que digitar nada adicional.
"""

from fastapi import APIRouter, Depends, Query
import psycopg

from ..db import conexion
from ..security import Usuario, requiere

router = APIRouter(prefix="/api", tags=["indicadores"])

VEN_INDICADORES = ("administracion", "coordinacion")

# Tramos de cada etapa reconstruidos desde el historial: cuánto estuvo en proceso y cuánto
# detenida. La espera es el tiempo entre que la etapa quedó disponible (la anterior terminó o,
# si es la primera, se creó la orden) y su primer inicio.
TRAMOS = """
WITH ev AS (
    SELECT h.etapa_id, h.estado_nuevo, h.categoria, h.ocurrido_en,
           lead(h.ocurrido_en) OVER (PARTITION BY h.etapa_id ORDER BY h.ocurrido_en, h.id) AS hasta
    FROM historial_etapas h
),
etapa AS (
    SELECT e.id, e.orden_id, e.posicion, e.area_id,
           min(ev.ocurrido_en) FILTER (WHERE ev.estado_nuevo = 'en_proceso') AS inicio,
           max(ev.ocurrido_en) FILTER (WHERE ev.estado_nuevo = 'completada') AS termino,
           coalesce(sum(extract(epoch FROM ev.hasta - ev.ocurrido_en))
                    FILTER (WHERE ev.estado_nuevo = 'en_proceso'), 0) / 3600 AS h_trabajo,
           coalesce(sum(extract(epoch FROM ev.hasta - ev.ocurrido_en))
                    FILTER (WHERE ev.estado_nuevo = 'pausada'), 0) / 3600 AS h_detenida
    FROM etapas_orden e JOIN ev ON ev.etapa_id = e.id
    WHERE e.estado = 'completada'
    GROUP BY e.id
),
con_espera AS (
    SELECT et.*, extract(epoch FROM et.inicio - coalesce(
               lag(et.termino) OVER (PARTITION BY et.orden_id ORDER BY et.posicion), o.creada_en)) / 3600 AS h_espera
    FROM etapa et JOIN ordenes_trabajo o ON o.id = et.orden_id
)
"""


@router.get("/indicadores")
def indicadores(dias: int = Query(default=90, ge=7, le=365),
                _: Usuario = Depends(requiere(*VEN_INDICADORES)),
                conn: psycopg.Connection = Depends(conexion)) -> dict:
    p = {"dias": dias}
    desde = "now() - make_interval(days => %(dias)s)"

    resumen = conn.execute(
        f"""SELECT count(*) FILTER (WHERE cierre = 'entregada')::int AS entregadas,
                   count(*) FILTER (WHERE cierre = 'entregada'
                                    AND (cerrada_en AT TIME ZONE 'America/Santiago')::date <= fecha_compromiso)::int AS a_tiempo,
                   count(*) FILTER (WHERE cierre = 'anulada')::int AS anuladas,
                   round((avg(extract(epoch FROM cerrada_en - creada_en)) FILTER (WHERE cierre = 'entregada')
                          / 86400)::numeric, 1)::float AS dias_promedio
            FROM ordenes_trabajo WHERE cerrada_en >= {desde}""", p).fetchone()
    produccion = conn.execute(
        f"""SELECT coalesce(sum(buenas), 0)::int AS buenas, coalesce(sum(merma), 0)::int AS merma
            FROM registros_produccion WHERE ocurrido_en >= {desde}""", p).fetchone()
    detenciones_total = conn.execute(
        f"""SELECT count(*)::int AS n FROM historial_etapas
            WHERE estado_nuevo = 'pausada' AND ocurrido_en >= {desde}""", p).fetchone()["n"]

    por_area = conn.execute(
        TRAMOS + f"""
        SELECT a.nombre AS area, count(*)::int AS etapas,
               round(avg(greatest(c.h_espera, 0))::numeric, 1)::float AS espera_h,
               round(avg(c.h_trabajo)::numeric, 1)::float AS trabajo_h,
               round(avg(c.h_detenida)::numeric, 1)::float AS detenida_h
        FROM con_espera c JOIN areas a ON a.id = c.area_id
        WHERE c.termino >= {desde}
        GROUP BY a.nombre
        ORDER BY avg(greatest(c.h_espera, 0) + c.h_trabajo + c.h_detenida) DESC""", p).fetchall()

    merma = conn.execute(
        f"""SELECT a.nombre AS area, sum(r.buenas)::int AS buenas, sum(r.merma)::int AS merma,
                   round(100.0 * sum(r.merma) / nullif(sum(r.buenas + r.merma), 0), 1)::float AS tasa
            FROM registros_produccion r JOIN etapas_orden e ON e.id = r.etapa_id JOIN areas a ON a.id = e.area_id
            WHERE r.ocurrido_en >= {desde}
            GROUP BY a.nombre HAVING sum(r.buenas + r.merma) > 0
            ORDER BY tasa DESC, a.nombre""", p).fetchall()

    detenciones = conn.execute(
        f"""WITH ev AS (
                SELECT h.categoria, h.estado_nuevo, h.ocurrido_en,
                       lead(h.ocurrido_en) OVER (PARTITION BY h.etapa_id ORDER BY h.ocurrido_en, h.id) AS hasta
                FROM historial_etapas h)
            SELECT coalesce(categoria, 'otro') AS categoria, count(*)::int AS veces,
                   round((sum(extract(epoch FROM coalesce(hasta, now()) - ocurrido_en)) / 3600)::numeric, 1)::float AS horas
            FROM ev WHERE estado_nuevo = 'pausada' AND ocurrido_en >= {desde}
            GROUP BY 1 ORDER BY horas DESC, veces DESC""", p).fetchall()

    semanas = conn.execute(
        f"""SELECT to_char(date_trunc('week', cerrada_en AT TIME ZONE 'America/Santiago'), 'YYYY-MM-DD') AS semana,
                   count(*) FILTER (WHERE (cerrada_en AT TIME ZONE 'America/Santiago')::date <= fecha_compromiso)::int AS a_tiempo,
                   count(*) FILTER (WHERE (cerrada_en AT TIME ZONE 'America/Santiago')::date > fecha_compromiso)::int AS atrasadas
            FROM ordenes_trabajo
            WHERE cierre = 'entregada' AND cerrada_en >= {desde}
            GROUP BY 1 ORDER BY 1""", p).fetchall()

    total_unidades = produccion["buenas"] + produccion["merma"]
    return {
        "dias": dias,
        "resumen": {
            **resumen,
            "cumplimiento": round(100 * resumen["a_tiempo"] / resumen["entregadas"], 1) if resumen["entregadas"] else None,
            "unidades_buenas": produccion["buenas"],
            "unidades_merma": produccion["merma"],
            "tasa_merma": round(100 * produccion["merma"] / total_unidades, 1) if total_unidades else None,
            "detenciones": detenciones_total,
        },
        "por_area": por_area,
        "merma": merma,
        "detenciones": detenciones,
        "entregas_semana": semanas,
    }

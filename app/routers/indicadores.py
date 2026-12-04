"""Indicadores de gestión: dónde se demora el trabajo, cuánto se pierde y si se cumple al cliente.

Todo se calcula a partir de lo que el taller ya registra al trabajar (historial de etapas,
registros de producción y cierres de órdenes): no hay que digitar nada adicional.
"""

import csv
from datetime import date, datetime, time, timedelta
import io

from fastapi import APIRouter, Depends, HTTPException, Query, Response
import psycopg

from ..db import conexion
from ..security import Usuario, requiere

router = APIRouter(prefix="/api", tags=["indicadores"])

VEN_INDICADORES = ("administracion", "coordinacion")

ZONA = "America/Santiago"

# Tramos de cada etapa reconstruidos desde el historial: cuánto estuvo en proceso y cuánto
# detenida. La espera es el tiempo entre que la etapa quedó disponible (terminó el grupo de
# etapas anterior o, si es la primera, se creó la orden) y su primer inicio. Las etapas en
# paralelo comparten grupo, así que ninguna "espera" a su compañera.
TRAMOS = """
WITH grupos AS (
    SELECT id, coalesce(max(posicion) FILTER (WHERE NOT en_paralelo)
                        OVER (PARTITION BY orden_id ORDER BY posicion), posicion) AS grupo
    FROM etapas_orden
),
ev AS (
    SELECT h.etapa_id, h.estado_nuevo, h.categoria, h.ocurrido_en,
           lead(h.ocurrido_en) OVER (PARTITION BY h.etapa_id ORDER BY h.ocurrido_en, h.id) AS hasta
    FROM historial_etapas h
),
etapa AS (
    SELECT e.id, e.orden_id, e.posicion, e.area_id, max(g.grupo) AS grupo,
           min(ev.ocurrido_en) FILTER (WHERE ev.estado_nuevo = 'en_proceso') AS inicio,
           max(ev.ocurrido_en) FILTER (WHERE ev.estado_nuevo = 'completada') AS termino,
           coalesce(sum(extract(epoch FROM ev.hasta - ev.ocurrido_en))
                    FILTER (WHERE ev.estado_nuevo = 'en_proceso'), 0) / 3600 AS h_trabajo,
           coalesce(sum(extract(epoch FROM ev.hasta - ev.ocurrido_en))
                    FILTER (WHERE ev.estado_nuevo = 'pausada'), 0) / 3600 AS h_detenida
    FROM etapas_orden e JOIN ev ON ev.etapa_id = e.id JOIN grupos g ON g.id = e.id
    WHERE e.estado = 'completada'
    GROUP BY e.id
),
con_espera AS (
    SELECT et.*, extract(epoch FROM et.inicio - coalesce(
               max(et.termino) OVER (PARTITION BY et.orden_id ORDER BY et.grupo
                                     RANGE BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING),
               o.creada_en)) / 3600 AS h_espera
    FROM etapa et JOIN ordenes_trabajo o ON o.id = et.orden_id
)
"""


def calcular(conn: psycopg.Connection, desde: datetime, hasta: datetime) -> dict:
    """Indicadores del período [desde, hasta). Lo usan la vista, la descarga CSV y la
    comparación del piloto (scripts/comparar_piloto.py)."""
    p = {"desde": desde, "hasta": hasta}
    periodo = "BETWEEN %(desde)s AND %(hasta)s"

    resumen = conn.execute(
        f"""SELECT count(*) FILTER (WHERE cierre = 'entregada')::int AS entregadas,
                   count(*) FILTER (WHERE cierre = 'entregada'
                                    AND (cerrada_en AT TIME ZONE 'America/Santiago')::date <= fecha_compromiso)::int AS a_tiempo,
                   count(*) FILTER (WHERE cierre = 'anulada')::int AS anuladas,
                   round((avg(extract(epoch FROM cerrada_en - creada_en)) FILTER (WHERE cierre = 'entregada')
                          / 86400)::numeric, 1)::float AS dias_promedio
            FROM ordenes_trabajo WHERE cerrada_en {periodo}""", p).fetchone()
    produccion = conn.execute(
        f"""SELECT coalesce(sum(buenas), 0)::int AS buenas, coalesce(sum(merma), 0)::int AS merma
            FROM registros_produccion WHERE ocurrido_en {periodo}""", p).fetchone()
    detenciones_total = conn.execute(
        f"""SELECT count(*)::int AS n FROM historial_etapas
            WHERE estado_nuevo = 'pausada' AND ocurrido_en {periodo}""", p).fetchone()["n"]

    por_area = conn.execute(
        TRAMOS + f"""
        SELECT a.nombre AS area, count(*)::int AS etapas,
               round(avg(greatest(c.h_espera, 0))::numeric, 1)::float AS espera_h,
               round(avg(c.h_trabajo)::numeric, 1)::float AS trabajo_h,
               round(avg(c.h_detenida)::numeric, 1)::float AS detenida_h
        FROM con_espera c JOIN areas a ON a.id = c.area_id
        WHERE c.termino {periodo}
        GROUP BY a.nombre
        ORDER BY avg(greatest(c.h_espera, 0) + c.h_trabajo + c.h_detenida) DESC""", p).fetchall()

    merma = conn.execute(
        f"""SELECT a.nombre AS area, sum(r.buenas)::int AS buenas, sum(r.merma)::int AS merma,
                   round(100.0 * sum(r.merma) / nullif(sum(r.buenas + r.merma), 0), 1)::float AS tasa
            FROM registros_produccion r JOIN etapas_orden e ON e.id = r.etapa_id JOIN areas a ON a.id = e.area_id
            WHERE r.ocurrido_en {periodo}
            GROUP BY a.nombre HAVING sum(r.buenas + r.merma) > 0
            ORDER BY tasa DESC, a.nombre""", p).fetchall()

    detenciones = conn.execute(
        f"""WITH ev AS (
                SELECT h.categoria, h.estado_nuevo, h.ocurrido_en,
                       lead(h.ocurrido_en) OVER (PARTITION BY h.etapa_id ORDER BY h.ocurrido_en, h.id) AS hasta
                FROM historial_etapas h)
            SELECT coalesce(categoria, 'otro') AS categoria, count(*)::int AS veces,
                   round((sum(extract(epoch FROM coalesce(hasta, now()) - ocurrido_en)) / 3600)::numeric, 1)::float AS horas
            FROM ev WHERE estado_nuevo = 'pausada' AND ocurrido_en {periodo}
            GROUP BY 1 ORDER BY horas DESC, veces DESC""", p).fetchall()

    semanas = conn.execute(
        f"""SELECT to_char(date_trunc('week', cerrada_en AT TIME ZONE 'America/Santiago'), 'YYYY-MM-DD') AS semana,
                   count(*) FILTER (WHERE (cerrada_en AT TIME ZONE 'America/Santiago')::date <= fecha_compromiso)::int AS a_tiempo,
                   count(*) FILTER (WHERE (cerrada_en AT TIME ZONE 'America/Santiago')::date > fecha_compromiso)::int AS atrasadas
            FROM ordenes_trabajo
            WHERE cierre = 'entregada' AND cerrada_en {periodo}
            GROUP BY 1 ORDER BY 1""", p).fetchall()

    total_unidades = produccion["buenas"] + produccion["merma"]
    return {
        "desde": desde.isoformat(timespec="minutes"),
        "hasta": hasta.isoformat(timespec="minutes"),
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


def _periodo(dias: int, desde: date | None, hasta: date | None) -> tuple[datetime, datetime]:
    """Últimos `dias` días, o un rango de fechas exacto (ambas inclusive, hora de Chile)."""
    if desde is None and hasta is None:
        fin = datetime.now().astimezone()
        return fin - timedelta(days=dias), fin
    if desde is None or hasta is None or hasta < desde or (hasta - desde).days > 366:
        raise HTTPException(422, "Indica desde y hasta, con un rango de hasta un año")
    from zoneinfo import ZoneInfo
    zona = ZoneInfo(ZONA)
    return (datetime.combine(desde, time.min, zona),
            datetime.combine(hasta + timedelta(days=1), time.min, zona) - timedelta(microseconds=1))


@router.get("/indicadores")
def indicadores(dias: int = Query(default=90, ge=7, le=365),
                desde: date | None = None, hasta: date | None = None,
                _: Usuario = Depends(requiere(*VEN_INDICADORES)),
                conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    datos = calcular(conn, *_periodo(dias, desde, hasta))
    return {"dias": dias, **datos}


def _n(v) -> str:
    """Número con coma decimal, como lo espera Excel en Chile."""
    return "" if v is None else str(v).replace(".", ",")


@router.get("/indicadores.csv")
def indicadores_csv(dias: int = Query(default=90, ge=7, le=365),
                    desde: date | None = None, hasta: date | None = None,
                    _: Usuario = Depends(requiere(*VEN_INDICADORES)),
                    conn: psycopg.Connection = Depends(conexion, scope="function")) -> Response:
    """Los mismos indicadores en una planilla (separador ";", coma decimal, UTF-8 con BOM)."""
    inicio, fin = _periodo(dias, desde, hasta)
    d = calcular(conn, inicio, fin)
    r = d["resumen"]
    filas = [
        ("Resumen", "Órdenes entregadas", "cantidad", r["entregadas"]),
        ("Resumen", "Entregadas a tiempo", "cantidad", r["a_tiempo"]),
        ("Resumen", "Entregas a tiempo", "%", r["cumplimiento"]),
        ("Resumen", "Del ingreso a la entrega", "días promedio", r["dias_promedio"]),
        ("Resumen", "Unidades buenas", "cantidad", r["unidades_buenas"]),
        ("Resumen", "Unidades de merma", "cantidad", r["unidades_merma"]),
        ("Resumen", "Merma", "%", r["tasa_merma"]),
        ("Resumen", "Detenciones", "cantidad", r["detenciones"]),
        ("Resumen", "Órdenes anuladas", "cantidad", r["anuladas"]),
    ]
    for a in d["por_area"]:
        filas += [("Tiempo por área", a["area"], "espera (h)", a["espera_h"]),
                  ("Tiempo por área", a["area"], "trabajo (h)", a["trabajo_h"]),
                  ("Tiempo por área", a["area"], "detenida (h)", a["detenida_h"]),
                  ("Tiempo por área", a["area"], "etapas", a["etapas"])]
    for m in d["merma"]:
        filas += [("Merma por área", m["area"], "buenas", m["buenas"]), ("Merma por área", m["area"], "merma", m["merma"]),
                  ("Merma por área", m["area"], "%", m["tasa"])]
    for x in d["detenciones"]:
        filas += [("Detenciones por causa", x["categoria"], "veces", x["veces"]),
                  ("Detenciones por causa", x["categoria"], "horas", x["horas"])]
    for w in d["entregas_semana"]:
        filas += [("Entregas por semana", w["semana"], "a tiempo", w["a_tiempo"]),
                  ("Entregas por semana", w["semana"], "atrasadas", w["atrasadas"])]
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=";", lineterminator="\r\n")
    escritor.writerow(["Sección", "Concepto", "Medida", "Valor"])
    escritor.writerows((s, c, m, _n(v)) for s, c, m, v in filas)
    nombre = f"indicadores-{inicio:%Y%m%d}-{fin:%Y%m%d}.csv"
    return Response("\ufeff" + salida.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})

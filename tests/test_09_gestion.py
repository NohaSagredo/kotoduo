"""Indicadores de gestión y protección de datos personales (Ley 21.719)."""

import json

import pytest


def test_indicadores_coordinacion(sesiones, evidencia):
    """CP-IND-01 · Coordinación ve los indicadores del taller
    Datos: GET /api/indicadores?dias=120 como coordinacion, con el historial de demostración (46 órdenes cerradas).
    Esperado: 200; entregas, cumplimiento, días promedio, merma y detenciones calculados; una fila por área con espera, trabajo y detención."""
    r = sesiones("coordinacion").get("/api/indicadores", params={"dias": 120})
    assert r.status_code == 200, r.text
    d = r.json()
    res = d["resumen"]
    assert res["entregadas"] >= 40 and res["anuladas"] >= 2
    assert 0 <= res["cumplimiento"] <= 100 and res["dias_promedio"] > 0
    assert 0 < res["tasa_merma"] < 10 and res["detenciones"] > 0
    areas = {a["area"] for a in d["por_area"]}
    assert {"Bordado", "Sublimación", "Terminaciones", "Despacho"} <= areas
    assert all(a["espera_h"] >= 0 and a["trabajo_h"] > 0 for a in d["por_area"])
    assert len(d["entregas_semana"]) >= 10
    evidencia["obtenido"] = (f"{res['entregadas']} entregadas ({res['cumplimiento']} % a tiempo), "
                             f"{res['dias_promedio']} días promedio, merma {res['tasa_merma']} %, "
                             f"{res['detenciones']} detenciones; {len(d['por_area'])} áreas; "
                             f"mayor tiempo total: {d['por_area'][0]['area']}")


def test_indicadores_consistentes(sesiones, evidencia):
    """CP-IND-02 · Los indicadores cuadran entre sí
    Datos: misma consulta; se suman las series de cada gráfico.
    Esperado: a tiempo + atrasadas por semana = entregadas; merma por área = merma total; detenciones por causa = total."""
    d = sesiones("coordinacion").get("/api/indicadores", params={"dias": 120}).json()
    res = d["resumen"]
    semanas = sum(s["a_tiempo"] + s["atrasadas"] for s in d["entregas_semana"])
    a_tiempo = sum(s["a_tiempo"] for s in d["entregas_semana"])
    merma = sum(m["merma"] for m in d["merma"])
    detenciones = sum(x["veces"] for x in d["detenciones"])
    assert semanas == res["entregadas"] and a_tiempo == res["a_tiempo"]
    assert merma == res["unidades_merma"] and detenciones == res["detenciones"]
    evidencia["obtenido"] = (f"semanas {semanas} = entregadas {res['entregadas']}; merma {merma} = {res['unidades_merma']}; "
                             f"detenciones {detenciones} = {res['detenciones']}")


def test_indicadores_periodo(sesiones, evidencia):
    """CP-IND-03 · El período acota los datos
    Datos: dias=7, 30 y 365.
    Esperado: las entregas crecen (o se mantienen) al ampliar el período; dias=3 y dias=400 → 422."""
    s = sesiones("coordinacion")
    n = {dias: s.get("/api/indicadores", params={"dias": dias}).json()["resumen"]["entregadas"] for dias in (7, 30, 365)}
    fuera = (s.get("/api/indicadores", params={"dias": 3}).status_code, s.get("/api/indicadores", params={"dias": 400}).status_code)
    assert n[7] <= n[30] <= n[365] and n[30] < n[365]
    assert fuera == (422, 422)
    evidencia["obtenido"] = f"entregadas 7 d = {n[7]}, 30 d = {n[30]}, 365 d = {n[365]}; fuera de rango → {fuera}"


@pytest.mark.parametrize("usuario,esperado", [
    ("administracion", 200), ("coordinacion", 200), ("ventas", 403), ("diseno", 403), ("operacion", 403)])
def test_indicadores_permisos(sesiones, usuario, esperado, evidencia):
    """CP-IND-04 · Solo coordinación y administración ven los indicadores
    Datos: GET /api/indicadores con cada perfil.
    Esperado: administración y coordinación 200; ventas, diseño y operación 403."""
    cuenta = {"administracion": "admin", "operacion": "lmunoz"}.get(usuario, usuario)
    r = sesiones(cuenta).get("/api/indicadores")
    assert r.status_code == esperado
    evidencia["obtenido"] = f"{usuario} → {r.status_code}"


def test_historial_demo_coherente(bd, evidencia):
    """CP-IND-05 · El historial de demostración respeta las reglas del negocio
    Datos: consulta directa a las órdenes OT-2026-00xx generadas por database/demo/historico.sql.
    Esperado: 0 etapas iniciadas antes de terminar la anterior; 0 órdenes cerradas con etapas sin completar; 0 registros que superen la cantidad; 0 pausas sin motivo."""
    fuera_de_orden = bd.execute("""
        WITH t AS (
            SELECT e.orden_id, e.posicion,
                   min(h.ocurrido_en) FILTER (WHERE h.estado_nuevo = 'en_proceso') AS inicio,
                   max(h.ocurrido_en) FILTER (WHERE h.estado_nuevo = 'completada') AS termino
            FROM etapas_orden e JOIN historial_etapas h ON h.etapa_id = e.id
            JOIN ordenes_trabajo o ON o.id = e.orden_id WHERE o.codigo LIKE 'OT-2026-00%'
            GROUP BY e.orden_id, e.posicion)
        SELECT count(*) AS n FROM t a JOIN t b ON b.orden_id = a.orden_id AND b.posicion < a.posicion
        WHERE a.inicio < b.termino""").fetchone()["n"]
    incompletas = bd.execute("""
        SELECT count(*) AS n FROM ordenes_trabajo o JOIN etapas_orden e ON e.orden_id = o.id
        WHERE o.codigo LIKE 'OT-2026-00%' AND (o.cierre IS NULL OR e.estado <> 'completada')""").fetchone()["n"]
    excedidas = bd.execute("""
        SELECT count(*) AS n FROM registros_produccion r JOIN etapas_orden e ON e.id = r.etapa_id
        JOIN lineas_orden l ON l.orden_id = e.orden_id WHERE r.buenas > l.cantidad""").fetchone()["n"]
    sin_motivo = bd.execute("SELECT count(*) AS n FROM historial_etapas WHERE estado_nuevo = 'pausada' AND motivo IS NULL").fetchone()["n"]
    ordenes = bd.execute("SELECT count(*) AS n FROM ordenes_trabajo WHERE codigo LIKE 'OT-2026-00%'").fetchone()["n"]
    assert (fuera_de_orden, incompletas, excedidas, sin_motivo) == (0, 0, 0, 0) and ordenes == 46
    evidencia["obtenido"] = f"{ordenes} órdenes; fuera de orden {fuera_de_orden}, incompletas {incompletas}, excedidas {excedidas}, pausas sin motivo {sin_motivo}"


def test_exportar_datos_personales(sesiones, bd, evidencia):
    """CP-PRI-01 · Administración exporta los datos personales de una persona
    Datos: GET /api/admin/usuarios/{id}/datos de lmunoz como admin.
    Esperado: 200 como archivo JSON adjunto con cuenta, accesos y actividad; sin hash de contraseña ni tokens; queda en la bitácora."""
    a = sesiones("admin")
    sesiones("lmunoz")  # asegura al menos un acceso registrado
    uid = next(u["id"] for u in a.get("/api/admin/usuarios").json() if u["identificador"] == "lmunoz")
    r = a.get(f"/api/admin/usuarios/{uid}/datos")
    assert r.status_code == 200
    assert r.headers["content-disposition"] == 'attachment; filename="datos-lmunoz.json"'
    d = r.json()
    texto = json.dumps(d)
    assert d["cuenta"]["identificador"] == "lmunoz" and d["cambios_de_etapa"] and d["registros_de_produccion"]
    assert d["intentos_de_acceso"] and "argon2" not in texto and "password" not in texto and "token" not in texto
    registrado = bd.execute("SELECT count(*) AS n FROM auditoria WHERE accion = 'exportar_datos' AND entidad_id = %s",
                            (uid,)).fetchone()["n"]
    assert registrado >= 1
    evidencia["obtenido"] = (f"200 adjunto; {len(d['cambios_de_etapa'])} cambios de etapa, "
                             f"{len(d['registros_de_produccion'])} registros de producción, "
                             f"{len(d['intentos_de_acceso'])} accesos; sin hash ni tokens; bitácora {registrado}")


@pytest.mark.parametrize("usuario", ["coordinacion", "ventas", "lmunoz"])
def test_exportar_datos_solo_admin(sesiones, usuario, evidencia):
    """CP-PRI-02 · Solo administración exporta datos personales
    Datos: GET /api/admin/usuarios/1/datos con coordinación, ventas y operación.
    Esperado: 403 en los tres casos."""
    r = sesiones(usuario).get("/api/admin/usuarios/1/datos")
    assert r.status_code == 403
    evidencia["obtenido"] = f"{usuario} → {r.status_code}"

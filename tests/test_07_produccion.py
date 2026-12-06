"""Registro de producción por etapa: unidades buenas y merma."""

import psycopg
import pytest


def _etapa_actual(s, codigo):
    o = s.get("/api/ordenes", params={"q": codigo}).json()[0]
    return o, s.get(f"/api/ordenes/{o['id']}").json()


def test_avance_demo_visible(sesiones, evidencia):
    """CP-PRO-01 · El operario ve el avance de su etapa
    Datos: "Mi trabajo" de lmunoz; OT-2026-0101 (60 unidades) con 35 buenas y 2 de merma cargadas en la demo.
    Esperado: la etapa actual informa buenas=35, merma=2, cantidad_total=60."""
    r = sesiones("lmunoz").get("/api/mi-trabajo")
    assert r.status_code == 200, r.text
    t = next(x for x in r.json()["asignadas"]
             if x["codigo"] == "OT-2026-0101" and x["disponible"])
    assert (t["buenas"], t["merma"], t["cantidad_total"]) == (35, 2, 60)
    evidencia["obtenido"] = f"{t['buenas']} buenas, {t['merma']} merma de {t['cantidad_total']}"


def test_registrar_buenas_y_merma(sesiones, evidencia):
    """CP-PRO-02 · Registrar unidades buenas y merma con explicación
    Datos: lmunoz registra 10 buenas y luego 5 buenas + 1 merma "Mancha de aceite" en OT-2026-0101.
    Esperado: 201 en ambos; acumulado 50 buenas y 3 merma; el detalle lista los registros con actor y nota."""
    s = sesiones("lmunoz")
    o, det = _etapa_actual(s, "OT-2026-0101")
    eid = o["etapa_actual_id"]
    r1 = s.post(f"/api/etapas/{eid}/produccion", json={"buenas": 10})
    r2 = s.post(f"/api/etapas/{eid}/produccion", json={"buenas": 5, "merma": 1, "nota": "Mancha de aceite"})
    reg = s.get(f"/api/ordenes/{o['id']}").json()["produccion"]
    assert (r1.status_code, r2.status_code) == (201, 201)
    assert (r2.json()["buenas"], r2.json()["merma"]) == (50, 3)
    assert reg[0]["nota"] == "Mancha de aceite" and reg[0]["actor"] == "Luis Muñoz"
    evidencia["obtenido"] = f"{r1.status_code}, {r2.status_code}; acumulado {r2.json()['buenas']} buenas / {r2.json()['merma']} merma; {len(reg)} registros"


@pytest.mark.parametrize("cuerpo,esperado", [
    ({"buenas": 0, "merma": 0}, 422),
    ({"merma": 2}, 422),
    ({"buenas": -1}, 422),
    ({"buenas": 11}, 409),
], ids=["sin cantidades", "merma sin explicación", "negativo", "supera el total"])
def test_validaciones_produccion(sesiones, evidencia, cuerpo, esperado):
    """CP-PRO-03 · Reglas del registro de producción
    Datos: sobre OT-2026-0101 (50 de 60 buenas): 0+0; merma sin nota; buenas negativas; 11 buenas (sumaría 61 > 60).
    Esperado: 422 en las tres primeras (API); 409 al superar el total de la orden (regla de la BD)."""
    s = sesiones("lmunoz")
    o, _ = _etapa_actual(s, "OT-2026-0101")
    r = s.post(f"/api/etapas/{o['etapa_actual_id']}/produccion", json=cuerpo)
    assert r.status_code == esperado, r.text
    evidencia["obtenido"] = f"{cuerpo} → HTTP {r.status_code}: {r.json()['detail']}"


def test_produccion_solo_en_proceso_y_asignada(sesiones, evidencia):
    """CP-PRO-04 · Solo se registra producción en etapas en proceso y por su responsable
    Datos: coordinación en la etapa siguiente (pendiente) de OT-2026-0101; rjara en la etapa actual (asignada a lmunoz); ventas.
    Esperado: 409 (no está en proceso); 403 (no asignada); 403 (perfil sin permiso)."""
    s = sesiones("lmunoz")
    o, det = _etapa_actual(s, "OT-2026-0101")
    pendiente = next(e for e in det["etapas"] if e["estado"] == "pendiente")
    # Coordinación puede operar cualquier etapa: así se aísla la regla "solo en proceso".
    r1 = sesiones("coordinacion").post(f"/api/etapas/{pendiente['id']}/produccion", json={"buenas": 1})
    r2 = sesiones("rjara").post(f"/api/etapas/{o['etapa_actual_id']}/produccion", json={"buenas": 1})
    r3 = sesiones("ventas").post(f"/api/etapas/{o['etapa_actual_id']}/produccion", json={"buenas": 1})
    assert (r1.status_code, r2.status_code, r3.status_code) == (409, 403, 403)
    evidencia["obtenido"] = f"pendiente → {r1.status_code}; no asignada → {r2.status_code}; ventas → {r3.status_code}"


def test_produccion_inalterable(bd_app, bd, evidencia):
    """CP-PRO-05 · Los registros de producción no se insertan por fuera ni se modifican
    Datos: kotoduo_app intenta INSERT directo; el propietario intenta UPDATE.
    Esperado: privilegio denegado y bloqueo del trigger de solo inserción."""
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        bd_app.execute("INSERT INTO registros_produccion (etapa_id, actor_id, buenas) VALUES (1, 1, 1)")
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as e:
        bd.execute("UPDATE registros_produccion SET buenas = 0")
    evidencia["obtenido"] = f"INSERT app: denegado; UPDATE propietario: {e.value.diag.message_primary}"

"""Recorrido de negocio completo: venta → diseño → planificación → producción → consulta.

Las pruebas de este archivo comparten una orden (FLUJO-01) y se ejecutan en orden.
"""

import pytest

CODIGO = "FLUJO-01"
estado: dict = {}


def _tipo(s, codigo):
    return next(t for t in s.get("/api/tipos-trabajo").json() if t["codigo"] == codigo)


def _etapas(s):
    return s.get(f"/api/ordenes/{estado['orden']}").json()["etapas"]


def test_ventas_registra_orden_con_ruta(sesiones, evidencia):
    """CP-FUN-01 · Ventas registra una orden y se carga la ruta del tipo de trabajo
    Datos: código "flujo-01" (minúsculas), cliente Club Prueba, tipo Bordado industrial, 2 productos con especificaciones.
    Esperado: HTTP 201; código normalizado a FLUJO-01; 4 etapas de la plantilla; estado "pendiente"; diseño "sin_diseno"."""
    s = sesiones("ventas")
    tipo = _tipo(s, "BORDADO")
    r = s.post("/api/ordenes", json={
        "codigo": "flujo-01", "cliente": "Club Prueba", "descripcion": "Polerones con logo bordado",
        "fecha_compromiso": "2026-12-15", "tipo_trabajo_id": tipo["id"],
        "lineas": [{"producto": "Polerón", "cantidad": 30, "especificaciones": {"talla": "M", "color": "Gris"}},
                   {"producto": "Gorro", "cantidad": 30, "especificaciones": {"bordado": "Frontal 5 cm"}}]})
    assert r.status_code == 201, r.text
    o = r.json()
    estado["orden"] = o["id"]
    assert o["codigo"] == CODIGO and o["total"] == 4 and o["estado"] == "pendiente" and o["estado_diseno"] == "sin_diseno"
    evidencia["obtenido"] = (f"HTTP 201; código={o['codigo']}; etapas={o['total']}; estado={o['estado']}; "
                             f"diseño={o['estado_diseno']}; actual='{o['actividad_actual']}' en {o['area_actual']}")


def test_coordinacion_asigna_responsables(sesiones, evidencia):
    """CP-FUN-02 · Coordinación asigna un responsable a cada etapa
    Datos: lmunoz para etapas de Bordado; rjara para Terminaciones y Despacho.
    Esperado: HTTP 200 en cada asignación; la orden informa responsable actual "Luis Muñoz"."""
    c = sesiones("coordinacion")
    personas = {p["nombre"]: p["id"] for p in c.get("/api/personas").json()}
    codigos = []
    for e in _etapas(c):
        quien = personas["Luis Muñoz"] if e["area"] == "Bordado" else personas["Rosa Jara"]
        codigos.append(c.patch(f"/api/etapas/{e['id']}", json={"responsable_id": quien}).status_code)
    o = c.get(f"/api/ordenes/{estado['orden']}").json()
    assert codigos == [200] * 4 and o["responsable_actual"] == "Luis Muñoz"
    evidencia["obtenido"] = f"asignaciones: {codigos}; responsable actual: {o['responsable_actual']}"


def test_produccion_bloqueada_sin_diseno(sesiones, evidencia):
    """CP-FUN-03 · No se puede iniciar producción sin diseño aprobado
    Datos: lmunoz intenta iniciar la primera etapa de FLUJO-01 (diseño "sin_diseno").
    Esperado: HTTP 409 "El diseño de la orden no está aprobado"; la etapa sigue pendiente; sin historial."""
    op = sesiones("lmunoz")
    primera = _etapas(op)[0]
    r = op.post(f"/api/etapas/{primera['id']}/transicion", json={"estado": "en_proceso"})
    det = op.get(f"/api/ordenes/{estado['orden']}").json()
    assert r.status_code == 409 and "diseño" in r.json()["detail"]
    assert det["etapas"][0]["estado"] == "pendiente" and det["historial"] == []
    evidencia["obtenido"] = f"HTTP {r.status_code}: {r.json()['detail']}; etapa={det['etapas'][0]['estado']}; historial={len(det['historial'])}"


def test_rechazo_exige_observaciones(sesiones, evidencia):
    """CP-FUN-04 · Diseño registra versión 1 y la rechaza; el rechazo exige observaciones
    Datos: diseno registra "Logo v1"; rechaza sin observaciones y luego con "Ajustar tamaño".
    Esperado: sin observaciones → 409; con observaciones → 200; estado de diseño "rechazado"."""
    d = sesiones("diseno")
    v1 = d.post(f"/api/ordenes/{estado['orden']}/disenos", json={"descripcion": "Logo v1", "referencia": "Drive/logo-v1.pdf"})
    assert v1.status_code == 201, v1.text
    sin = d.post(f"/api/disenos/{v1.json()['id']}/revision", json={"decision": "rechazado"})
    con = d.post(f"/api/disenos/{v1.json()['id']}/revision", json={"decision": "rechazado", "observaciones": "Ajustar tamaño"})
    o = d.get(f"/api/ordenes/{estado['orden']}").json()
    assert sin.status_code == 409 and con.status_code == 200 and o["estado_diseno"] == "rechazado"
    evidencia["obtenido"] = f"sin observaciones → {sin.status_code} ({sin.json()['detail']}); con observaciones → {con.status_code}; estado={o['estado_diseno']}"


def test_aprobacion_version_2(sesiones, evidencia):
    """CP-FUN-05 · Se aprueba la versión 2 y no se puede revisar dos veces
    Datos: diseno registra "Logo v2" y la aprueba; intenta aprobarla de nuevo; intenta revisar la v1 antigua.
    Esperado: aprobación 200; segunda revisión 409; revisar versión antigua 409; estado de diseño "aprobado"."""
    d = sesiones("diseno")
    v2 = d.post(f"/api/ordenes/{estado['orden']}/disenos", json={"descripcion": "Logo v2"}).json()
    ok = d.post(f"/api/disenos/{v2['id']}/revision", json={"decision": "aprobado"})
    otra = d.post(f"/api/disenos/{v2['id']}/revision", json={"decision": "aprobado"})
    v1 = d.get(f"/api/ordenes/{estado['orden']}").json()["disenos"][1]
    vieja = d.post(f"/api/disenos/{v1['id']}/revision", json={"decision": "aprobado"})
    o = d.get(f"/api/ordenes/{estado['orden']}").json()
    assert ok.status_code == 200 and otra.status_code == 409 and vieja.status_code == 409
    assert o["estado_diseno"] == "aprobado" and v2["version"] == 2
    evidencia["obtenido"] = f"aprobar v2 → {ok.status_code}; repetir → {otra.status_code}; revisar v1 → {vieja.status_code}; estado={o['estado_diseno']}"


def test_no_se_salta_etapas(sesiones, evidencia):
    """CP-FUN-06 · No se puede iniciar una etapa si la anterior no está completada
    Datos: coordinacion intenta iniciar la etapa 2 de FLUJO-01 con la etapa 1 pendiente.
    Esperado: HTTP 409 "Existen etapas anteriores sin completar"."""
    c = sesiones("coordinacion")
    r = c.post(f"/api/etapas/{_etapas(c)[1]['id']}/transicion", json={"estado": "en_proceso"})
    assert r.status_code == 409 and "anteriores" in r.json()["detail"]
    evidencia["obtenido"] = f"HTTP {r.status_code}: {r.json()['detail']}"


def test_operario_inicia_pausa_reanuda_completa(sesiones, evidencia):
    """CP-FUN-07 · Operario inicia, detiene con motivo, reanuda y completa su etapa
    Datos: lmunoz sobre la etapa 1; pausa sin motivo, pausa con "Rotura de aguja", reanudar, completar.
    Esperado: iniciar 200; pausa sin motivo 422; pausa con motivo 200; reanudar 200; completar 200 y la
    respuesta indica la nueva actividad actual "Bordar prendas"."""
    op = sesiones("lmunoz")
    eid = _etapas(op)[0]["id"]
    url = f"/api/etapas/{eid}/transicion"
    r1 = op.post(url, json={"estado": "en_proceso"})
    r2 = op.post(url, json={"estado": "pausada"})
    r3 = op.post(url, json={"estado": "pausada", "motivo": "Rotura de aguja"})
    r4 = op.post(url, json={"estado": "en_proceso"})
    r5 = op.post(url, json={"estado": "completada"})
    codigos = [r.status_code for r in (r1, r2, r3, r4, r5)]
    assert codigos == [200, 422, 200, 200, 200], codigos
    siguiente = r5.json()["orden"]
    assert siguiente["actividad_actual"] == "Bordar prendas"
    evidencia["obtenido"] = f"códigos {codigos}; ahora: '{siguiente['actividad_actual']}', luego: '{siguiente['siguiente_actividad']}' ({siguiente['siguiente_area']})"


def test_transicion_invalida(sesiones, evidencia):
    """CP-FUN-08 · Transiciones no permitidas por la máquina de estados
    Datos: completar una etapa pendiente (etapa 2); reabrir una completada (etapa 1).
    Esperado: HTTP 409 en ambas."""
    c = sesiones("coordinacion")
    et = _etapas(c)
    r1 = c.post(f"/api/etapas/{et[1]['id']}/transicion", json={"estado": "completada"})
    r2 = c.post(f"/api/etapas/{et[0]['id']}/transicion", json={"estado": "en_proceso"})
    assert r1.status_code == 409 and r2.status_code == 409
    evidencia["obtenido"] = f"pendiente→completada: {r1.status_code} ({r1.json()['detail']}); completada→en_proceso: {r2.status_code}"


def test_mi_trabajo_muestra_siguiente(sesiones, evidencia):
    """CP-FUN-09 · "Mi trabajo" muestra la etapa disponible y lo que sigue
    Datos: GET /api/mi-trabajo como lmunoz.
    Esperado: aparece FLUJO-01 "Bordar prendas" como actual, con siguiente "Revisar calidad y cortar hilos" en Terminaciones."""
    tareas = sesiones("lmunoz").get("/api/mi-trabajo").json()["asignadas"]
    t = next(x for x in tareas if x["codigo"] == CODIGO and x["disponible"])
    assert t["actividad"] == "Bordar prendas" and t["siguiente_actividad"] == "Revisar calidad y cortar hilos"
    evidencia["obtenido"] = f"{t['codigo']}: '{t['actividad']}' → luego '{t['siguiente_actividad']}' ({t['siguiente_area']})"


def test_completar_ruta_y_historial(sesiones, evidencia):
    """CP-FUN-10 · Completar toda la ruta y consultar el historial
    Datos: cada responsable inicia y completa las etapas 2, 3 y 4.
    Esperado: la orden queda "completada" (4 de 4); el historial registra 10 eventos con actor y
    el motivo "Rotura de aguja"; diseño ya no admite nuevas versiones (409)."""
    quien = {"Bordado": "lmunoz", "Terminaciones": "rjara", "Despacho": "rjara"}
    for e in _etapas(sesiones("coordinacion"))[1:]:
        s = sesiones(quien[e["area"]])
        assert s.post(f"/api/etapas/{e['id']}/transicion", json={"estado": "en_proceso"}).status_code == 200
        assert s.post(f"/api/etapas/{e['id']}/transicion", json={"estado": "completada"}).status_code == 200
    o = sesiones("coordinacion").get(f"/api/ordenes/{estado['orden']}").json()
    nueva = sesiones("diseno").post(f"/api/ordenes/{estado['orden']}/disenos", json={"descripcion": "v3 tardía"})
    motivos = [h["motivo"] for h in o["historial"] if h["motivo"]]
    assert o["estado"] == "completada" and o["completadas"] == 4
    assert len(o["historial"]) == 10 and all(h["actor"] for h in o["historial"])
    assert motivos == ["Rotura de aguja"] and nueva.status_code == 409
    evidencia["obtenido"] = (f"estado={o['estado']} ({o['completadas']}/{o['total']}); eventos={len(o['historial'])}; "
                             f"motivos={motivos}; nueva versión de diseño → {nueva.status_code}")


def test_tablero_filtros(sesiones, evidencia):
    """CP-FUN-11 · Tablero: búsqueda y filtros
    Datos: q="san josé"; estado=pausada; diseño=rechazado; indicadores.
    Esperado: OT-2026-0101; OT-2026-0103; OT-2026-0104; indicador "pausadas" = 1."""
    s = sesiones("ventas")
    a = [o["codigo"] for o in s.get("/api/ordenes", params={"q": "san josé"}).json()]
    b = [o["codigo"] for o in s.get("/api/ordenes", params={"estado": "pausada"}).json()]
    c = [o["codigo"] for o in s.get("/api/ordenes", params={"diseno": "rechazado"}).json()]
    k = s.get("/api/ordenes/resumen").json()
    assert a == ["OT-2026-0101"] and b == ["OT-2026-0103"] and c == ["OT-2026-0104"] and k["pausadas"] == 1
    evidencia["obtenido"] = f"q → {a}; pausada → {b}; rechazado → {c}; indicadores={k}"


def test_planificacion_manual(sesiones, evidencia):
    """CP-FUN-12 · Coordinación arma la ruta de una orden sin tipo y quita una etapa pendiente
    Datos: OT-2026-0106 (sin planificar): agrega "Imprimir pendones" (Impresión) y "Despachar" (Despacho); quita la segunda.
    Esperado: 201, 201, 204; la orden queda con 1 etapa y estado "pendiente"."""
    c = sesiones("coordinacion")
    o = c.get("/api/ordenes", params={"q": "OT-2026-0106"}).json()[0]
    areas = {a["codigo"]: a["id"] for a in c.get("/api/areas").json()}
    r1 = c.post(f"/api/ordenes/{o['id']}/etapas", json={"actividad": "Imprimir pendones", "area_id": areas["IMP"]})
    r2 = c.post(f"/api/ordenes/{o['id']}/etapas", json={"actividad": "Despachar", "area_id": areas["DES"]})
    r3 = c.delete(f"/api/etapas/{r2.json()['id']}")
    d = c.get(f"/api/ordenes/{o['id']}").json()
    assert (r1.status_code, r2.status_code, r3.status_code) == (201, 201, 204)
    assert d["total"] == 1 and d["estado"] == "pendiente"
    evidencia["obtenido"] = f"{r1.status_code}, {r2.status_code}, {r3.status_code}; etapas={d['total']}; estado={d['estado']}"


def test_auditoria_registra_cambios(sesiones, evidencia):
    """CP-FUN-13 · Las acciones administrativas quedan en la bitácora
    Datos: GET /api/ordenes/{FLUJO-01} como coordinación (sección auditoría).
    Esperado: incluye crear, editar_etapa, registrar_diseno y revisar_diseno con su actor."""
    o = sesiones("coordinacion").get(f"/api/ordenes/{estado['orden']}").json()
    acciones = {a["accion"] for a in o["auditoria"]}
    assert {"crear", "editar_etapa", "registrar_diseno", "revisar_diseno"} <= acciones
    assert all(a["actor"] for a in o["auditoria"])
    evidencia["obtenido"] = f"{len(o['auditoria'])} registros; acciones: {sorted(acciones)}"


def test_ventas_edita_orden(sesiones, evidencia):
    """CP-FUN-14 · Ventas corrige datos de una orden y el cambio queda auditado
    Datos: OT-2026-0106: nueva fecha de compromiso 2026-12-20 y descripción corregida; luego descripción vacía.
    Esperado: 200 con los datos nuevos; descripción vacía → 422; auditoría registra "editar"."""
    s = sesiones("ventas")
    o = s.get("/api/ordenes", params={"q": "OT-2026-0106"}).json()[0]
    r = s.patch(f"/api/ordenes/{o['id']}", json={"fecha_compromiso": "2026-12-20", "descripcion": "Pendones roller 80x200 para feria"})
    vacia = s.patch(f"/api/ordenes/{o['id']}", json={"descripcion": "   "})
    aud = sesiones("coordinacion").get(f"/api/ordenes/{o['id']}").json()["auditoria"]
    assert r.status_code == 200 and r.json()["fecha_compromiso"] == "2026-12-20"
    assert vacia.status_code == 422 and any(a["accion"] == "editar" for a in aud)
    evidencia["obtenido"] = f"edición → {r.status_code} (compromiso {r.json()['fecha_compromiso']}); vacía → {vacia.status_code}; auditado: sí"


def test_admin_gestiona_areas(sesiones, evidencia):
    """CP-FUN-15 · Administración crea y desactiva un área; un área inactiva no se usa en rutas
    Datos: área "SER" Serigrafía; se desactiva; coordinación intenta agregar una etapa en ella.
    Esperado: 201, 200 (activa=false) y 422 "Área inexistente o inactiva"."""
    a = sesiones("admin")
    nueva = a.post("/api/admin/areas", json={"codigo": "ser", "nombre": "Serigrafía"})
    off = a.patch(f"/api/admin/areas/{nueva.json()['id']}", json={"activa": False})
    c = sesiones("coordinacion")
    o = c.get("/api/ordenes", params={"q": "OT-2026-0106"}).json()[0]
    r = c.post(f"/api/ordenes/{o['id']}/etapas", json={"actividad": "Serigrafiar", "area_id": nueva.json()["id"]})
    assert nueva.status_code == 201 and nueva.json()["codigo"] == "SER"
    assert off.status_code == 200 and off.json()["activa"] is False and r.status_code == 422
    evidencia["obtenido"] = f"crear → {nueva.status_code} ({nueva.json()['codigo']}); desactivar → {off.status_code}; usar inactiva → {r.status_code}"


def test_responsable_debe_ser_operativo(sesiones, evidencia):
    """CP-FUN-16 · Solo personas de operación o coordinación pueden ser responsables de etapa
    Datos: coordinación asigna a "Tomás Vera" (ventas) una etapa pendiente de OT-2026-0102.
    Esperado: HTTP 422; la asignación no cambia."""
    c = sesiones("coordinacion")
    ventas_id = sesiones("ventas").perfil["id"]
    o = c.get("/api/ordenes", params={"q": "OT-2026-0102"}).json()[0]
    antes = c.get(f"/api/ordenes/{o['id']}").json()["etapas"][0]
    r = c.patch(f"/api/etapas/{antes['id']}", json={"responsable_id": ventas_id})
    despues = c.get(f"/api/ordenes/{o['id']}").json()["etapas"][0]
    assert r.status_code == 422 and despues["responsable_id"] == antes["responsable_id"]
    evidencia["obtenido"] = f"HTTP {r.status_code}: {r.json()['detail']}"


def test_indicadores_coinciden_con_filtros(sesiones, evidencia):
    """CP-FUN-17 · Cada indicador del tablero muestra las mismas órdenes que cuenta
    Datos: indicadores y sus filtros equivalentes (varios valores de estado/diseño y atrasadas) (hallazgo AUD-02).
    Esperado: para los 7 indicadores (incluye urgentes y listas para entregar), cantidad del indicador = cantidad de órdenes filtradas."""
    s = sesiones("coordinacion")
    k = s.get("/api/ordenes/resumen").json()
    filtros = {"en_proceso": [("estado", "en_proceso")], "pausadas": [("estado", "pausada")],
               "por_iniciar": [("estado", "pendiente"), ("estado", "sin_planificar")],
               "diseno_pendiente": [("diseno", "pendiente"), ("diseno", "sin_diseno"), ("diseno", "rechazado")],
               "atrasadas": [("atrasadas", "true")],
               "urgentes": [("prioridad", "urgente")], "completadas": [("estado", "completada")]}
    comparacion = {c: (k[c], len(s.get("/api/ordenes", params=f + [("limite", 500)]).json())) for c, f in filtros.items()}
    assert all(a == b for a, b in comparacion.values()), comparacion
    evidencia["obtenido"] = "; ".join(f"{c}: {a}={b}" for c, (a, b) in comparacion.items())

"""Lógica de negocio completa (migración 007): archivos de diseño, toma de trabajo, notas,
prioridad, entrega/anulación, edición de productos y ruta, materiales y tipos de detención."""

import hashlib
from io import BytesIO

from PIL import Image
import psycopg
import pytest


def _png(ancho=64, alto=64, color=(17, 19, 22)) -> bytes:
    salida = BytesIO()
    Image.new("RGB", (ancho, alto), color).save(salida, "PNG")
    return salida.getvalue()


PNG = _png()
ok_png = {"Content-Type": "image/png"}


def _areas(s):
    return {a["codigo"]: a["id"] for a in s.get("/api/areas").json()}


def _orden(s, codigo, *, diseno=False, prioridad="normal", etapas=("CON", "TER"), materiales=None):
    """Crea una orden con ruta propia; devuelve su detalle."""
    r = s.post("/api/ordenes", json={"codigo": codigo, "descripcion": "Prueba " + codigo, "requiere_diseno": diseno,
                                     "prioridad": prioridad, "materiales": materiales or [],
                                     "lineas": [{"producto": "Delantal", "cantidad": 10}]})
    assert r.status_code == 201, r.text
    oid = r.json()["id"]
    areas = _areas(s)
    for i, a in enumerate(etapas):
        assert s.post(f"/api/ordenes/{oid}/etapas", json={"actividad": f"Paso {i + 1}", "area_id": areas[a]}).status_code == 201
    return s.get(f"/api/ordenes/{oid}").json()


def _subir(s, diseno_id, contenido=PNG, tipo="image/png", nombre="escudo.png"):
    return s.post(f"/api/disenos/{diseno_id}/archivos", params={"nombre": nombre}, content=contenido,
                  headers={"Content-Type": tipo})


# ---------------------------------------------------------------- 1. archivos de diseño

def test_archivo_diseno_visible_para_operario(sesiones, evidencia):
    """CP-NEG-01 · El diseño se adjunta como imagen y el operario la ve
    Datos: coordinación crea ARCH-01; ventas registra la versión y sube un PNG; lmunoz (operación) la descarga.
    Esperado: 201 con SHA-256 calculado por la BD igual al del archivo guardado; GET devuelve esos bytes, image/png y CSP sandbox."""
    v, op = sesiones("ventas"), sesiones("lmunoz")
    o = _orden(sesiones("coordinacion"), "ARCH-01", diseno=True)
    d = v.post(f"/api/ordenes/{o['id']}/disenos", json={"descripcion": "Logo v1"}).json()
    r = _subir(v, d["id"])
    assert r.status_code == 201, r.text
    g = op.get(f"/api/archivos/{r.json()['id']}")
    assert g.status_code == 200 and g.headers["content-type"] == "image/png"
    assert r.json()["sha256"] == hashlib.sha256(g.content).hexdigest()
    assert Image.open(BytesIO(g.content)).size == (64, 64)
    assert "sandbox" in g.headers["content-security-policy"] and g.headers["x-content-type-options"] == "nosniff"
    det = op.get(f"/api/ordenes/{o['id']}").json()
    assert det["disenos"][0]["archivos"][0]["id"] == r.json()["id"]
    evidencia["obtenido"] = f"201; sha256 {r.json()['sha256'][:12]}… coincide; operario GET 200 {g.headers['content-type']}, {len(g.content)} bytes, CSP con sandbox"


@pytest.mark.parametrize("contenido,tipo,esperado", [
    (b"<svg onload=alert(1)>", "image/svg+xml", 415),
    (b"<html><script>alert(1)</script>", "image/png", 415),
    (b"%PDF-1.7 contenido", "image/png", 415),
    (b"", "image/png", 422),
    (b"\x89PNG\r\n\x1a\n" + b"0" * (5 * 1024 * 1024), "image/png", 413),
], ids=["svg", "html disfrazado de png", "pdf declarado como png", "vacío", "más de 5 MB"])
def test_archivo_diseno_validaciones(sesiones, evidencia, contenido, tipo, esperado):
    """CP-NEG-02 · Solo se aceptan imágenes y PDF reales de hasta 5 MB
    Datos: sobre una versión pendiente de ARCH-01: SVG, HTML con cabecera image/png, PDF declarado PNG, cuerpo vacío, PNG de 5 MB + 8 bytes.
    Esperado: 415 si el tipo o la firma no corresponden; 422 vacío; 413 sobre el límite."""
    v = sesiones("ventas")
    o = v.get("/api/ordenes", params={"q": "ARCH-01"}).json()[0]
    d = v.get(f"/api/ordenes/{o['id']}").json()["disenos"][0]
    r = _subir(v, d["id"], contenido, tipo)
    assert r.status_code == esperado, r.text
    evidencia["obtenido"] = f"{tipo}, {len(contenido)} bytes → HTTP {r.status_code}"


def test_archivo_diseno_permisos_y_version_revisada(sesiones, evidencia, bd_app):
    """CP-NEG-03 · El archivo aprobado no cambia
    Datos: operación intenta subir; diseño aprueba ARCH-01 y luego ventas intenta adjuntar otro archivo; la cuenta de la app intenta borrar el archivo.
    Esperado: 403 para operación; 409 tras la aprobación; la BD rechaza el DELETE (solo inserción)."""
    v, op, dz = sesiones("ventas"), sesiones("lmunoz"), sesiones("diseno")
    o = v.get("/api/ordenes", params={"q": "ARCH-01"}).json()[0]
    d = v.get(f"/api/ordenes/{o['id']}").json()["disenos"][0]
    r_op = _subir(op, d["id"])
    assert dz.post(f"/api/disenos/{d['id']}/revision", json={"decision": "aprobado"}).status_code == 200
    r_rev = _subir(v, d["id"])
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        bd_app.execute("DELETE FROM archivos_diseno WHERE diseno_id = %s", (d["id"],))
    assert (r_op.status_code, r_rev.status_code) == (403, 409)
    evidencia["obtenido"] = f"operación {r_op.status_code}; versión aprobada {r_rev.status_code} ({r_rev.json()['detail']}); DELETE directo rechazado"


# ---------------------------------------------------------------- 2. tomar trabajo

def test_operario_toma_trabajo_de_su_area(sesiones, evidencia):
    """CP-NEG-04 · El operario toma una etapa sin responsable de su área
    Datos: OT-2026-0102 "Imprimir papel de transferencia" (Sublimación, sin responsable). lmunoz (Bordado) intenta; aperez (Sublimación) la toma; aperez repite.
    Esperado: 409 para lmunoz (otra área); 200 para aperez y la etapa queda a su nombre; 409 al repetir (ya tiene responsable)."""
    a, l = sesiones("aperez"), sesiones("lmunoz")
    libre = next(e for e in a.get("/api/mi-trabajo").json()["sin_asignar_area"] if e["codigo"] == "OT-2026-0102")
    r_otra = l.post(f"/api/etapas/{libre['id']}/tomar")
    r_ok = a.post(f"/api/etapas/{libre['id']}/tomar")
    r_rep = a.post(f"/api/etapas/{libre['id']}/tomar")
    mias = [e["id"] for e in a.get("/api/mi-trabajo").json()["asignadas"]]
    assert (r_otra.status_code, r_ok.status_code, r_rep.status_code) == (409, 200, 409) and libre["id"] in mias
    evidencia["obtenido"] = f"otra área {r_otra.status_code}; aperez {r_ok.status_code} (aparece en su lista); repetir {r_rep.status_code}"


def test_solo_operacion_toma_trabajo(sesiones, evidencia):
    """CP-NEG-05 · Tomar trabajo es una acción del operario
    Datos: ventas y diseño intentan POST /api/etapas/{id}/tomar.
    Esperado: 403 en ambos."""
    o = sesiones("coordinacion").get("/api/ordenes", params={"q": "OT-2026-0104"}).json()[0]
    codigos = [sesiones(u).post(f"/api/etapas/{o['etapa_actual_id']}/tomar").status_code for u in ("ventas", "diseno")]
    assert codigos == [403, 403]
    evidencia["obtenido"] = f"ventas {codigos[0]}; diseño {codigos[1]}"


# ---------------------------------------------------------------- 3. notas

def test_notas_de_la_orden(sesiones, evidencia, bd_app):
    """CP-NEG-06 · Notas entre áreas en la orden
    Datos: lmunoz (operación) publica una nota en OT-2026-0101; nota vacía; la app intenta editar una nota en la BD.
    Esperado: 201 y la nota aparece primero con autor y perfil; 422 vacía; UPDATE rechazado (solo inserción)."""
    s = sesiones("lmunoz")
    o = s.get("/api/ordenes", params={"q": "OT-2026-0101"}).json()[0]
    r = s.post(f"/api/ordenes/{o['id']}/notas", json={"texto": "Quedan 10 poleras talla XL por bordar"})
    vacia = s.post(f"/api/ordenes/{o['id']}/notas", json={"texto": "   "})
    n = s.get(f"/api/ordenes/{o['id']}").json()["notas"][0]
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        bd_app.execute("UPDATE notas_orden SET texto = 'x'")
    assert r.status_code == 201 and vacia.status_code == 422
    assert n["texto"].startswith("Quedan 10") and n["autor"] == "Luis Muñoz" and n["rol_autor"] == "operacion"
    evidencia["obtenido"] = f"{r.status_code}; vacía {vacia.status_code}; primera nota de {n['autor']} ({n['rol_autor']}); UPDATE rechazado"


# ---------------------------------------------------------------- 4. prioridad

def test_prioridad_urgente_primero(sesiones, evidencia):
    """CP-NEG-07 · Lo urgente pasa primero
    Datos: coordinación crea URG-01 urgente con compromiso lejano; luego la cambia a normal.
    Esperado: aparece antes que las órdenes normales en el tablero; el filtro prioridad=urgente la incluye; tras el cambio deja de estar."""
    c = sesiones("coordinacion")
    o = _orden(c, "URG-01", prioridad="urgente")
    lista = [x["codigo"] for x in c.get("/api/ordenes").json()]
    primera_normal = next(i for i, x in enumerate(c.get("/api/ordenes").json()) if x["prioridad"] == "normal")
    urg = [x["codigo"] for x in c.get("/api/ordenes", params={"prioridad": "urgente"}).json()]
    c.patch(f"/api/ordenes/{o['id']}", json={"prioridad": "normal"})
    despues = [x["codigo"] for x in c.get("/api/ordenes", params={"prioridad": "urgente"}).json()]
    assert lista.index("URG-01") < primera_normal and "URG-01" in urg and "URG-01" not in despues
    evidencia["obtenido"] = f"posición {lista.index('URG-01')} (primera normal en {primera_normal}); urgentes antes: {urg}; después: {despues}"


# ---------------------------------------------------------------- 5. entrega y anulación

def test_entrega_de_orden_terminada(sesiones, evidencia):
    """CP-NEG-08 · Registrar la entrega de una orden lista
    Datos: ventas entrega OT-2026-0105 (todas las etapas completas) y OT-2026-0104 (incompleta).
    Esperado: 0105 → 200, estado "entregada", sale del tablero y aparece al filtrar estado=entregada; 0104 → 409."""
    v = sesiones("ventas")
    o5 = v.get("/api/ordenes", params={"q": "OT-2026-0105"}).json()[0]
    o4 = v.get("/api/ordenes", params={"q": "OT-2026-0104"}).json()[0]
    r5 = v.post(f"/api/ordenes/{o5['id']}/cierre", json={"cierre": "entregada"})
    r4 = v.post(f"/api/ordenes/{o4['id']}/cierre", json={"cierre": "entregada"})
    en_tablero = [x["codigo"] for x in v.get("/api/ordenes").json()]
    # q=OT-2026-01 deja fuera el historial de demostración (OT-2026-00xx), ya entregado.
    entregadas = [x["codigo"] for x in v.get("/api/ordenes", params={"estado": "entregada", "q": "OT-2026-01"}).json()]
    assert r5.status_code == 200 and r5.json()["estado"] == "entregada" and r4.status_code == 409
    assert "OT-2026-0105" not in en_tablero and entregadas == ["OT-2026-0105"]
    evidencia["obtenido"] = f"0105 {r5.status_code} → {r5.json()['estado']}; 0104 {r4.status_code}: {r4.json()['detail']}; filtro entregada = {entregadas}"


def test_anulacion_con_motivo_y_bloqueo(sesiones, evidencia):
    """CP-NEG-09 · Anular exige motivo y congela la orden
    Datos: ANU-01 en curso: ventas intenta anular; coordinación sin motivo; con motivo; luego se intenta avanzar la etapa, editar y producir.
    Esperado: 403 ventas; 422 sin motivo; 200 anulada; las tres acciones posteriores 409; desaparece de "Mi trabajo"."""
    c, v = sesiones("coordinacion"), sesiones("ventas")
    o = _orden(c, "ANU-01")
    eid = o["etapas"][0]["id"]
    assert c.post(f"/api/etapas/{eid}/transicion", json={"estado": "en_proceso"}).status_code == 200
    r_v = v.post(f"/api/ordenes/{o['id']}/cierre", json={"cierre": "anulada", "motivo": "x"})
    r_sin = c.post(f"/api/ordenes/{o['id']}/cierre", json={"cierre": "anulada"})
    r_ok = c.post(f"/api/ordenes/{o['id']}/cierre", json={"cierre": "anulada", "motivo": "El cliente canceló el pedido"})
    despues = (c.post(f"/api/etapas/{eid}/transicion", json={"estado": "completada"}).status_code,
               c.patch(f"/api/ordenes/{o['id']}", json={"descripcion": "Cambio"}).status_code,
               c.post(f"/api/etapas/{eid}/produccion", json={"buenas": 1}).status_code)
    assert (r_v.status_code, r_sin.status_code, r_ok.status_code) == (403, 422, 200)
    assert r_ok.json()["estado"] == "anulada" and despues == (409, 409, 409)
    evidencia["obtenido"] = f"ventas {r_v.status_code}; sin motivo {r_sin.status_code}; anulada {r_ok.status_code}; avanzar/editar/producir → {despues}"


def test_orden_cerrada_no_se_reabre(bd_app, evidencia):
    """CP-NEG-10 · La BD impide reabrir o cambiar el cierre directamente
    Datos: con la cuenta de la app: UPDATE cierre = NULL en OT-2026-0105 y UPDATE de la descripción de ANU-01.
    Esperado: el primero sin privilegio (columna no concedida); el segundo rechazado por el trigger de orden cerrada."""
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        bd_app.execute("UPDATE ordenes_trabajo SET cierre = NULL WHERE codigo = 'OT-2026-0105'")
    with pytest.raises(psycopg.errors.CheckViolation):
        bd_app.execute("UPDATE ordenes_trabajo SET descripcion = 'x' WHERE codigo = 'ANU-01'")
    evidencia["obtenido"] = "cierre: permission denied; descripción: 'La orden está anulada y ya no se modifica'"


# ---------------------------------------------------------------- 6. productos y ruta

def test_editar_productos_antes_de_producir(sesiones, evidencia):
    """CP-NEG-11 · Los productos se corrigen hasta que la producción comienza
    Datos: EDI-01: ventas cambia la cantidad a 12 y agrega un producto; se inicia la primera etapa; vuelve a editar y a quitar.
    Esperado: 200 y 201 antes de iniciar (total 17 unidades); 409 en ambos después."""
    v, c = sesiones("ventas"), sesiones("coordinacion")
    o = _orden(c, "EDI-01")
    lid = o["lineas"][0]["id"]
    r1 = v.patch(f"/api/lineas/{lid}", json={"cantidad": 12})
    r2 = v.post(f"/api/ordenes/{o['id']}/lineas", json={"producto": "Gorro", "cantidad": 5})
    total = v.get(f"/api/ordenes/{o['id']}").json()["cantidad_total"]
    c.post(f"/api/etapas/{o['etapas'][0]['id']}/transicion", json={"estado": "en_proceso"})
    r3 = v.patch(f"/api/lineas/{lid}", json={"cantidad": 99})
    r4 = v.delete(f"/api/lineas/{r2.json()['id']}")
    assert (r1.status_code, r2.status_code, total, r3.status_code, r4.status_code) == (200, 201, 17, 409, 409)
    evidencia["obtenido"] = f"antes: {r1.status_code}, {r2.status_code} (total {total}); después: {r3.status_code}, {r4.status_code}"


def test_reordenar_etapas_pendientes(sesiones, evidencia):
    """CP-NEG-12 · Coordinación reordena la ruta
    Datos: RUT-01 con Paso 1 (CON), Paso 2 (TER), Paso 3 (DES): baja Paso 1; sube el primero; inicia la etapa actual y la intenta bajar.
    Esperado: orden Paso 2, Paso 1, Paso 3; 409 en el extremo; 409 al mover una etapa iniciada."""
    c = sesiones("coordinacion")
    o = _orden(c, "RUT-01", etapas=("CON", "TER", "DES"))
    p1, p2 = o["etapas"][0]["id"], o["etapas"][1]["id"]
    r = c.post(f"/api/etapas/{p1}/mover", json={"direccion": "bajar"})
    orden = [e["actividad"] for e in c.get(f"/api/ordenes/{o['id']}").json()["etapas"]]
    extremo = c.post(f"/api/etapas/{p2}/mover", json={"direccion": "subir"})
    c.post(f"/api/etapas/{p2}/transicion", json={"estado": "en_proceso"})
    iniciada = c.post(f"/api/etapas/{p2}/mover", json={"direccion": "bajar"})
    assert r.status_code == 200 and orden == ["Paso 2", "Paso 1", "Paso 3"]
    assert (extremo.status_code, iniciada.status_code) == (409, 409)
    evidencia["obtenido"] = f"{r.status_code} → {orden}; extremo {extremo.status_code}; iniciada {iniciada.status_code}"


# ---------------------------------------------------------------- 7. materiales

def test_materiales_bloquean_inicio(sesiones, evidencia):
    """CP-NEG-13 · No se inicia sin los materiales
    Datos: MAT-01 con material general "Gabardina negra" (falta) y uno para el Paso 2 "Etiquetas" (falta). Se inicia Paso 1; se marca la gabardina; se reintenta; se completa y se inicia Paso 2.
    Esperado: 409 "Faltan materiales: Gabardina negra"; 200 tras marcarla; Paso 2 → 409 "Faltan materiales: Etiquetas"."""
    c = sesiones("coordinacion")
    o = _orden(c, "MAT-01", materiales=[{"descripcion": "Gabardina negra", "cantidad": "15 m"}])
    p1, p2 = o["etapas"][0]["id"], o["etapas"][1]["id"]
    c.post(f"/api/ordenes/{o['id']}/materiales", json={"descripcion": "Etiquetas", "etapa_id": p2})
    r1 = c.post(f"/api/etapas/{p1}/transicion", json={"estado": "en_proceso"})
    mid = next(m["id"] for m in c.get(f"/api/ordenes/{o['id']}").json()["materiales"] if m["descripcion"] == "Gabardina negra")
    assert c.patch(f"/api/materiales/{mid}", json={"disponible": True}).status_code == 200
    r2 = c.post(f"/api/etapas/{p1}/transicion", json={"estado": "en_proceso"})
    c.post(f"/api/etapas/{p1}/transicion", json={"estado": "completada"})
    r3 = c.post(f"/api/etapas/{p2}/transicion", json={"estado": "en_proceso"})
    assert (r1.status_code, r2.status_code, r3.status_code) == (409, 200, 409)
    assert "Gabardina negra" in r1.json()["detail"] and "Etiquetas" in r3.json()["detail"]
    evidencia["obtenido"] = f"{r1.status_code}: {r1.json()['detail']}; tras marcar {r2.status_code}; Paso 2 {r3.status_code}: {r3.json()['detail']}"


def test_material_de_otra_orden(sesiones, evidencia):
    """CP-NEG-14 · Un material no puede apuntar a una etapa de otra orden
    Datos: material de MAT-01 asociado a una etapa de RUT-01; operación intenta agregar material.
    Esperado: 409 (regla de la BD); 403 para operación."""
    c = sesiones("coordinacion")
    mat = c.get("/api/ordenes", params={"q": "MAT-01"}).json()[0]
    rut = c.get(f"/api/ordenes/{c.get('/api/ordenes', params={'q': 'RUT-01'}).json()[0]['id']}").json()
    r = c.post(f"/api/ordenes/{mat['id']}/materiales", json={"descripcion": "Hilo", "etapa_id": rut["etapas"][2]["id"]})
    r_op = sesiones("lmunoz").post(f"/api/ordenes/{mat['id']}/materiales", json={"descripcion": "Hilo"})
    assert (r.status_code, r_op.status_code) == (409, 403)
    evidencia["obtenido"] = f"etapa ajena {r.status_code}: {r.json()['detail']}; operación {r_op.status_code}"


# ---------------------------------------------------------------- 8. tipos de detención

def test_detencion_con_categoria(sesiones, evidencia):
    """CP-NEG-15 · La detención se clasifica y el tablero muestra cuál y desde cuándo
    Datos: DET-01 en proceso: se detiene con categoría "maquina"; luego otra orden con categoría inválida y otra sin categoría.
    Esperado: el tablero muestra categoria_detencion=maquina, motivo y detenida_desde; 422 inválida; sin categoría se guarda "otro"."""
    c = sesiones("coordinacion")
    o = _orden(c, "DET-01")
    eid = o["etapas"][0]["id"]
    c.post(f"/api/etapas/{eid}/transicion", json={"estado": "en_proceso"})
    r = c.post(f"/api/etapas/{eid}/transicion", json={"estado": "pausada", "motivo": "Se cortó la correa", "categoria": "maquina"})
    fila = c.get("/api/ordenes", params={"q": "DET-01"}).json()[0]
    c.post(f"/api/etapas/{eid}/transicion", json={"estado": "en_proceso"})
    invalida = c.post(f"/api/etapas/{eid}/transicion", json={"estado": "pausada", "motivo": "x", "categoria": "lluvia"})
    sin = c.post(f"/api/etapas/{eid}/transicion", json={"estado": "pausada", "motivo": "Revisar"})
    hist = c.get(f"/api/ordenes/{o['id']}").json()["historial"][0]
    assert r.status_code == 200 and fila["categoria_detencion"] == "maquina" and fila["detenida_desde"]
    assert invalida.status_code == 422 and sin.status_code == 200 and hist["categoria"] == "otro"
    evidencia["obtenido"] = (f"tablero: {fila['categoria_detencion']} / '{fila['motivo_detencion']}' desde {fila['detenida_desde'][:19]}; "
                             f"inválida {invalida.status_code}; sin categoría → {hist['categoria']}")


def test_limite_cuerpo_solo_se_amplia_para_archivos(sesiones, evidencia):
    """CP-NEG-16 · El límite de 5 MB aplica solo a la subida de archivos
    Datos: nota con cuerpo de 100 KB (otras rutas siguen limitadas a 64 KB).
    Esperado: 413."""
    s = sesiones("coordinacion")
    o = s.get("/api/ordenes", params={"q": "OT-2026-0101"}).json()[0]
    r = s.post(f"/api/ordenes/{o['id']}/notas", content=b'{"texto": "' + b"a" * 100_000 + b'"}',
               headers={"Content-Type": "application/json"})
    assert r.status_code == 413
    evidencia["obtenido"] = f"100 KB en /notas → HTTP {r.status_code}"

"""Validación de entradas (casos de borde) e integridad en la base de datos."""

import psycopg
import pytest

BASE = {"descripcion": "Prueba de borde", "lineas": [{"producto": "Polera", "cantidad": 1}]}

BORDES = [
    # (id, cambios sobre la orden base, código esperado)
    ("cantidad cero", {"codigo": "BORDE-01", "lineas": [{"producto": "Polera", "cantidad": 0}]}, 422),
    ("cantidad negativa", {"codigo": "BORDE-02", "lineas": [{"producto": "Polera", "cantidad": -5}]}, 422),
    ("cantidad máxima 100000", {"codigo": "BORDE-03", "lineas": [{"producto": "Polera", "cantidad": 100000}]}, 201),
    ("cantidad 100001", {"codigo": "BORDE-04", "lineas": [{"producto": "Polera", "cantidad": 100001}]}, 422),
    ("sin productos", {"codigo": "BORDE-05", "lineas": []}, 422),
    ("descripción 500 caracteres", {"codigo": "BORDE-06", "descripcion": "x" * 500}, 201),
    ("descripción 501 caracteres", {"codigo": "BORDE-07", "descripcion": "x" * 501}, 422),
    ("descripción solo espacios", {"codigo": "BORDE-08", "descripcion": "    "}, 422),
    ("código con espacios internos", {"codigo": "OT 2026"}, 422),
    ("código con comillas", {"codigo": "OT'--"}, 422),
    ("campo no previsto (precio)", {"codigo": "BORDE-09", "precio": 15000}, 422),
    ("especificaciones con 21 datos", {"codigo": "BORDE-10", "lineas": [{"producto": "P", "cantidad": 1,
                                       "especificaciones": {f"k{i}": "v" for i in range(21)}}]}, 422),
    ("fecha año 1900", {"codigo": "BORDE-11", "fecha_compromiso": "1900-01-01"}, 422),
    ("fecha inválida 2026-02-30", {"codigo": "BORDE-12", "fecha_compromiso": "2026-02-30"}, 422),
    ("tipo de trabajo inexistente", {"codigo": "BORDE-13", "tipo_trabajo_id": 9999}, 422),
    ("cantidad como texto", {"codigo": "BORDE-14", "lineas": [{"producto": "P", "cantidad": "diez"}]}, 422),
]


@pytest.mark.parametrize("nombre,cambios,esperado", BORDES, ids=[b[0] for b in BORDES])
def test_bordes_orden(sesiones, evidencia, nombre, cambios, esperado):
    """CP-BOR-01 · Validación de valores límite al registrar una orden
    Datos: cada fila de la tabla BORDES (valores límite, tipos incorrectos y campos no permitidos).
    Esperado: 201 en el límite válido; 422 con el campo indicado fuera de él."""
    r = sesiones("ventas").post("/api/ordenes", json={**BASE, **cambios})
    assert r.status_code == esperado, r.text
    detalle = ", ".join(c["campo"] for c in r.json().get("campos", [])) if r.status_code == 422 else r.json()["codigo"]
    evidencia["obtenido"] = f"{nombre}: HTTP {r.status_code} ({detalle})"


def test_codigo_duplicado_sin_distinguir_mayusculas(sesiones, evidencia):
    """CP-BOR-02 · Código de orden único sin importar mayúsculas ni espacios
    Datos: "ot-2026-0101 " (ya existe OT-2026-0101).
    Esperado: HTTP 409 "Ya existe un registro..."."""
    r = sesiones("ventas").post("/api/ordenes", json={**BASE, "codigo": " ot-2026-0101 "})
    assert r.status_code == 409
    evidencia["obtenido"] = f"HTTP {r.status_code}: {r.json()['detail']}"


def test_identificador_duplicado(sesiones, evidencia):
    """CP-BOR-03 · Identificador de usuario único sin distinguir mayúsculas
    Datos: admin crea "LMUNOZ" (ya existe "lmunoz").
    Esperado: HTTP 409."""
    r = sesiones("admin").post("/api/admin/usuarios", json={"identificador": "LMUNOZ", "nombre": "Duplicado",
                                                            "rol": "operacion", "password": "Duplicado-1234"})
    assert r.status_code == 409
    evidencia["obtenido"] = f"HTTP {r.status_code}: {r.json()['detail']}"


def test_ids_inexistentes(sesiones, evidencia):
    """CP-BOR-04 · Recursos inexistentes
    Datos: GET orden 999999; transición de etapa 999999; revisión de diseño 999999.
    Esperado: HTTP 404 en los tres."""
    c = sesiones("coordinacion")
    d = sesiones("diseno")
    codigos = [c.get("/api/ordenes/999999").status_code,
               c.post("/api/etapas/999999/transicion", json={"estado": "en_proceso"}).status_code,
               d.post("/api/disenos/999999/revision", json={"decision": "aprobado"}).status_code]
    assert codigos == [404, 404, 404]
    evidencia["obtenido"] = f"códigos: {codigos}"


def test_estado_solo_por_funcion(bd_app, evidencia):
    """CP-BD-01 · La cuenta de la aplicación no puede cambiar estados directamente
    Datos: con la cuenta kotoduo_app: UPDATE etapas_orden SET estado='completada'.
    Esperado: error de privilegios (42501); el estado solo cambia con cambiar_estado_etapa()."""
    with pytest.raises(psycopg.errors.InsufficientPrivilege) as e:
        bd_app.execute("UPDATE etapas_orden SET estado = 'completada' WHERE id = 1")
    evidencia["obtenido"] = f"{type(e.value).__name__}: {e.value.diag.message_primary}"


def test_historial_inalterable(bd_app, bd, evidencia):
    """CP-BD-02 · El historial y la auditoría son de solo inserción
    Datos: (a) kotoduo_app intenta UPDATE/DELETE en historial_etapas; (b) el propietario intenta DELETE en historial y auditoria.
    Esperado: (a) sin privilegios; (b) el trigger lo impide incluso al propietario."""
    obtenido = []
    for sql in ("UPDATE historial_etapas SET motivo = 'x'", "DELETE FROM historial_etapas"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            bd_app.execute(sql)
        obtenido.append("app: privilegio denegado")
    for tabla in ("historial_etapas", "auditoria"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege) as e:
            bd.execute(f"DELETE FROM {tabla}")
        obtenido.append(f"propietario: {e.value.diag.message_primary}")
    evidencia["obtenido"] = "; ".join(obtenido)


def test_disenos_solo_por_funcion(bd_app, evidencia):
    """CP-BD-03 · Los diseños no se insertan ni aprueban por fuera de las funciones
    Datos: kotoduo_app intenta INSERT en disenos y UPDATE estado='aprobado'.
    Esperado: privilegio denegado en ambos."""
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        bd_app.execute("INSERT INTO disenos (orden_id, version, descripcion, registrado_por) VALUES (1, 99, 'x', 1)")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        bd_app.execute("UPDATE disenos SET estado = 'aprobado'")
    evidencia["obtenido"] = "INSERT y UPDATE rechazados por privilegios"


def test_etapa_iniciada_protegida(sesiones, evidencia):
    """CP-BD-04 · Una etapa iniciada no se elimina ni cambia de área
    Datos: coordinacion intenta DELETE y cambiar área de la etapa en proceso de OT-2026-0101.
    Esperado: HTTP 409 en ambos (trigger proteger_etapa_iniciada); reasignar responsable sí se permite (200)."""
    c = sesiones("coordinacion")
    o = c.get("/api/ordenes", params={"q": "OT-2026-0101"}).json()[0]
    eid = o["etapa_actual_id"]
    areas = {a["codigo"]: a["id"] for a in c.get("/api/areas").json()}
    r1 = c.delete(f"/api/etapas/{eid}")
    r2 = c.patch(f"/api/etapas/{eid}", json={"area_id": areas["TER"]})
    r3 = c.patch(f"/api/etapas/{eid}", json={"responsable_id": o["responsable_actual_id"]})
    assert (r1.status_code, r2.status_code, r3.status_code) == (409, 409, 200)
    evidencia["obtenido"] = f"eliminar → {r1.status_code}; cambiar área → {r2.status_code} ({r2.json()['detail']}); reasignar → {r3.status_code}"


def test_restricciones_check_en_bd(bd, evidencia):
    """CP-BD-05 · La BD rechaza datos inválidos aunque se salte la API
    Datos: inserciones directas con cantidad 0, especificaciones como arreglo, rol inexistente y rechazo de diseño sin observaciones.
    Esperado: CheckViolation en los cuatro casos."""
    casos = {
        "cantidad 0": "INSERT INTO lineas_orden (orden_id, producto, cantidad) VALUES (1, 'x', 0)",
        "especificaciones arreglo": "INSERT INTO lineas_orden (orden_id, producto, cantidad, especificaciones) VALUES (1, 'x', 1, '[]')",
        "rol inexistente": "INSERT INTO roles (codigo, nombre) VALUES ('gerencia', 'Gerencia')",
        "rechazo sin observaciones": "UPDATE disenos SET estado = 'rechazado', observaciones = NULL, revisado_por = 1, revisado_en = now() WHERE id = 1",
    }
    obtenido = []
    for nombre, sql in casos.items():
        with pytest.raises(psycopg.errors.CheckViolation):
            bd.execute(sql)
        obtenido.append(f"{nombre}: CheckViolation")
    evidencia["obtenido"] = "; ".join(obtenido)


def test_normalizacion_e_indices(bd, evidencia):
    """CP-BD-06 · Toda clave foránea tiene índice y las tablas tienen clave primaria
    Datos: consulta al catálogo de PostgreSQL sobre el esquema kotoduo.
    Esperado: 0 claves foráneas sin índice que comience por esa columna; 0 tablas sin PK."""
    sin_indice = bd.execute("""
        SELECT c.conrelid::regclass::text AS tabla, a.attname AS columna
        FROM pg_constraint c
        JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
        WHERE c.contype = 'f' AND c.connamespace = 'kotoduo'::regnamespace
          AND NOT EXISTS (SELECT 1 FROM pg_index i WHERE i.indrelid = c.conrelid AND i.indkey[0] = c.conkey[1])
    """).fetchall()
    sin_pk = bd.execute("""
        SELECT t.relname FROM pg_class t
        WHERE t.relnamespace = 'kotoduo'::regnamespace AND t.relkind = 'r'
          AND NOT EXISTS (SELECT 1 FROM pg_constraint c WHERE c.conrelid = t.oid AND c.contype = 'p')
    """).fetchall()
    fk = bd.execute("SELECT count(*) AS n FROM pg_constraint WHERE contype = 'f' AND connamespace = 'kotoduo'::regnamespace").fetchone()["n"]
    assert sin_indice == [] and sin_pk == [], (sin_indice, sin_pk)
    evidencia["obtenido"] = f"{fk} claves foráneas, todas indexadas; tablas sin PK: 0"

"""Autorización por perfil y protección CSRF (matriz de permisos)."""

from fastapi.testclient import TestClient
import pytest

ORDEN_MINIMA = {"descripcion": "Prueba de permisos", "lineas": [{"producto": "Polera", "cantidad": 1}]}

MATRIZ = [
    # (perfil, método, ruta, cuerpo, código esperado)
    ("operacion", "post", "/api/ordenes", {**ORDEN_MINIMA, "codigo": "AUZ-OP"}, 403),
    ("diseno", "post", "/api/ordenes", {**ORDEN_MINIMA, "codigo": "AUZ-DI"}, 403),
    ("ventas", "post", "/api/ordenes", {**ORDEN_MINIMA, "codigo": "AUZ-VE"}, 201),
    ("ventas", "get", "/api/admin/usuarios", None, 403),
    ("coordinacion", "get", "/api/admin/usuarios", None, 403),
    ("operacion", "get", "/api/personas", None, 403),
    ("ventas", "post", "/api/ordenes/1/etapas", {"actividad": "X", "area_id": 1}, 403),
    ("operacion", "get", "/api/mi-trabajo", None, 200),
    ("ventas", "get", "/api/mi-trabajo", None, 403),
]
USUARIO = {"operacion": "rjara", "diseno": "diseno", "ventas": "ventas", "coordinacion": "coordinacion"}


@pytest.mark.parametrize("perfil,metodo,ruta,cuerpo,esperado", MATRIZ,
                         ids=[f"{m[0]}-{m[1]}-{m[2]}" for m in MATRIZ])
def test_matriz_permisos(sesiones, evidencia, perfil, metodo, ruta, cuerpo, esperado):
    """CP-AUZ-01 · Matriz de permisos por perfil
    Datos: cada combinación perfil / operación de la tabla MATRIZ.
    Esperado: 403 cuando el perfil no tiene la atribución; 200/201 cuando sí."""
    s = sesiones(USUARIO[perfil])
    r = getattr(s, metodo)(ruta, json=cuerpo) if cuerpo is not None else getattr(s, metodo)(ruta)
    assert r.status_code == esperado, r.text
    evidencia["obtenido"] = f"{perfil} {metodo.upper()} {ruta} → HTTP {r.status_code}"


def test_sin_sesion(app, evidencia):
    """CP-AUZ-02 · Toda la API exige sesión
    Datos: GET /api/ordenes, /api/mi-trabajo y /api/admin/usuarios sin cookie.
    Esperado: HTTP 401 en las tres."""
    c = TestClient(app)
    codigos = [c.get(u).status_code for u in ("/api/ordenes", "/api/mi-trabajo", "/api/admin/usuarios")]
    assert codigos == [401, 401, 401]
    evidencia["obtenido"] = f"códigos: {codigos}"


def test_csrf_obligatorio(sesiones, evidencia):
    """CP-AUZ-03 · Operaciones de escritura sin token CSRF o con token falso
    Datos: sesión válida de "ventas"; POST /api/ordenes sin cabecera X-CSRF-Token y con un valor inventado.
    Esperado: HTTP 403 en ambos casos y la orden no se crea."""
    s = sesiones("ventas")
    cuerpo = {**ORDEN_MINIMA, "codigo": "CSRF-01"}
    r1 = s.http.post("/api/ordenes", json=cuerpo)
    r2 = s.http.post("/api/ordenes", json=cuerpo, headers={"X-CSRF-Token": "x" * 43})
    existe = s.get("/api/ordenes", params={"q": "CSRF-01"}).json()
    assert r1.status_code == r2.status_code == 403 and existe == []
    evidencia["obtenido"] = f"sin token → {r1.status_code}; token falso → {r2.status_code}; órdenes creadas: {len(existe)}"


def test_operario_no_asignado(sesiones, evidencia):
    """CP-AUZ-04 · Un operario no puede mover etapas asignadas a otra persona
    Datos: "rjara" intenta completar la etapa "Bordar prendas" de OT-2026-0101 (asignada a "lmunoz").
    Esperado: HTTP 403 "Etapa no asignada al usuario" (validado dentro de la BD)."""
    coord = sesiones("coordinacion")
    orden = coord.get("/api/ordenes", params={"q": "OT-2026-0101"}).json()[0]
    r = sesiones("rjara").post(f"/api/etapas/{orden['etapa_actual_id']}/transicion", json={"estado": "completada"})
    assert r.status_code == 403
    evidencia["obtenido"] = f"HTTP {r.status_code}: {r.json()['detail']}"


def test_ventas_no_aprueba_diseno(sesiones, evidencia):
    """CP-AUZ-05 · Solo diseño aprueba diseños
    Datos: "ventas" intenta aprobar la versión pendiente de OT-2026-0102.
    Esperado: HTTP 403; la versión sigue pendiente."""
    pend = [d for d in sesiones("diseno").get("/api/disenos/pendientes").json() if d["codigo"] == "OT-2026-0102"][0]
    r = sesiones("ventas").post(f"/api/disenos/{pend['diseno_id']}/revision", json={"decision": "aprobado"})
    sigue = sesiones("diseno").get(f"/api/ordenes/{pend['orden_id']}").json()["estado_diseno"]
    assert r.status_code == 403 and sigue == "pendiente"
    evidencia["obtenido"] = f"HTTP {r.status_code}; estado del diseño después: {sigue}"


def test_admin_no_se_bloquea_a_si_mismo(sesiones, evidencia):
    """CP-AUZ-06 · El administrador no puede desactivar su propia cuenta
    Datos: "admin" envía PATCH activo=false sobre sí mismo.
    Esperado: HTTP 409 (evita quedar sin administración)."""
    admin = sesiones("admin")
    r = admin.patch(f"/api/admin/usuarios/{admin.perfil['id']}", json={"activo": False})
    assert r.status_code == 409
    evidencia["obtenido"] = f"HTTP {r.status_code}: {r.json()['detail']}"

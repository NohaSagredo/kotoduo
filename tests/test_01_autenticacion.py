"""Autenticación y sesiones (caso de uso CU-01 Ingresar / CU-10 Administrar cuentas)."""

from fastapi.testclient import TestClient

from .conftest import PASSWORD_DEMO, Sesion


def _login(app, usuario, password):
    c = TestClient(app)
    return c, c.post("/api/sesion", json={"identificador": usuario, "password": password})


def test_ingreso_valido(app, evidencia):
    """CP-AUT-01 · Ingreso con credenciales válidas
    Datos: usuario "coordinacion", contraseña de demostración.
    Esperado: HTTP 200, perfil de coordinación, cookie HttpOnly + SameSite=Strict y token CSRF."""
    _, r = _login(app, "coordinacion", PASSWORD_DEMO)
    cookie = r.headers["set-cookie"]
    assert r.status_code == 200
    assert r.json()["rol"] == "coordinacion" and len(r.json()["csrf"]) >= 32
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie.replace("Strict", "strict")
    evidencia["obtenido"] = f"HTTP {r.status_code}; rol={r.json()['rol']}; cookie: {cookie.split(';', 1)[1].strip()}"


def test_mensaje_unico_para_fallos(app, evidencia):
    """CP-AUT-02 · Contraseña incorrecta y usuario inexistente no se distinguen
    Datos: "ventas" con contraseña errónea; "noexiste" con cualquier contraseña.
    Esperado: ambos HTTP 401 con el mismo mensaje (no se revela qué cuentas existen)."""
    _, r1 = _login(app, "ventas", "incorrecta-123")
    _, r2 = _login(app, "noexiste", "incorrecta-123")
    assert r1.status_code == r2.status_code == 401
    assert r1.json() == r2.json()
    evidencia["obtenido"] = f"HTTP {r1.status_code}/{r2.status_code}; mensaje='{r1.json()['detail']}' en ambos"


def test_bloqueo_por_intentos(app, sesiones, evidencia):
    """CP-AUT-03 · Bloqueo temporal tras 5 intentos fallidos (fuerza bruta)
    Datos: cuenta nueva "bloqueo.prueba"; 5 contraseñas erróneas y luego la correcta.
    Esperado: intentos 1-5 → 401; intento 6 con la contraseña correcta → 429."""
    admin = sesiones("admin")
    r = admin.post("/api/admin/usuarios", json={"identificador": "bloqueo.prueba", "nombre": "Prueba bloqueo",
                                                "rol": "operacion", "password": "Correcta-12345"})
    assert r.status_code == 201, r.text
    codigos = [_login(app, "bloqueo.prueba", f"mala-{i}")[1].status_code for i in range(5)]
    _, final = _login(app, "bloqueo.prueba", "Correcta-12345")
    assert codigos == [401] * 5
    assert final.status_code == 429
    evidencia["obtenido"] = f"Intentos fallidos: {codigos}; intento correcto posterior: HTTP {final.status_code} ('{final.json()['detail']}')"


def test_hash_argon2id_y_token_no_guardado(app, bd, evidencia):
    """CP-AUT-04 · Contraseñas y tokens no se guardan en claro
    Datos: sesión nueva de "diseno"; consulta directa a usuarios y sesiones.
    Esperado: password_hash con prefijo $argon2id$; la tabla sesiones no contiene el token de la cookie."""
    c, r = _login(app, "diseno", PASSWORD_DEMO)
    token = c.cookies.get("kotoduo_sesion")
    h = bd.execute("SELECT password_hash FROM usuarios WHERE identificador = 'diseno'").fetchone()["password_hash"]
    guardado = bd.execute("SELECT count(*) AS n FROM sesiones WHERE encode(token_hash, 'escape') LIKE %s",
                          ("%" + token + "%",)).fetchone()["n"]
    assert h.startswith("$argon2id$")
    assert guardado == 0
    evidencia["obtenido"] = f"hash='{h[:30]}…'; coincidencias del token en claro en sesiones: {guardado}"


def test_cierre_sesion_invalida_token(app, evidencia):
    """CP-AUT-05 · Cerrar sesión invalida el token en el servidor
    Datos: ingreso de "ventas", DELETE /api/sesion y reutilización de la cookie anterior.
    Esperado: 204 al cerrar; la cookie copiada recibe 401."""
    s = Sesion(app, "ventas")
    token = s.http.cookies.get("kotoduo_sesion")
    r = s.delete("/api/sesion")
    otro = TestClient(app)
    otro.cookies.set("kotoduo_sesion", token)
    r2 = otro.get("/api/ordenes")
    assert r.status_code == 204 and r2.status_code == 401
    evidencia["obtenido"] = f"cierre HTTP {r.status_code}; reutilizar token → HTTP {r2.status_code}"


def test_cuenta_desactivada(app, sesiones, evidencia):
    """CP-AUT-06 · Una cuenta desactivada pierde el acceso de inmediato
    Datos: admin crea "temporal.prueba", esta ingresa; admin la desactiva.
    Esperado: la sesión abierta recibe 401 y un nuevo ingreso recibe 401."""
    admin = sesiones("admin")
    nuevo = admin.post("/api/admin/usuarios", json={"identificador": "temporal.prueba", "nombre": "Temporal",
                                                    "rol": "ventas", "password": "Temporal-12345"}).json()
    s = Sesion(app, "temporal.prueba", "Temporal-12345")
    assert s.get("/api/ordenes").status_code == 200
    admin.patch(f"/api/admin/usuarios/{nuevo['id']}", json={"activo": False})
    r1 = s.get("/api/ordenes")
    _, r2 = _login(app, "temporal.prueba", "Temporal-12345")
    assert r1.status_code == 401 and r2.status_code == 401
    evidencia["obtenido"] = f"sesión abierta → HTTP {r1.status_code}; nuevo ingreso → HTTP {r2.status_code}"


def test_cambio_password_cierra_otras_sesiones(app, sesiones, evidencia):
    """CP-AUT-07 · Cambiar la contraseña cierra las demás sesiones
    Datos: cuenta "cambio.prueba" con dos sesiones; cambio de contraseña desde la primera.
    Esperado: 204; la segunda sesión recibe 401; ingreso con la contraseña nueva → 200."""
    sesiones("admin").post("/api/admin/usuarios", json={"identificador": "cambio.prueba", "nombre": "Cambio",
                                                        "rol": "ventas", "password": "Inicial-12345"})
    a, b = Sesion(app, "cambio.prueba", "Inicial-12345"), Sesion(app, "cambio.prueba", "Inicial-12345")
    r = a.post("/api/sesion/password", json={"actual": "Inicial-12345", "nueva": "Nueva-clave-678"})
    rb = b.get("/api/ordenes")
    _, rn = _login(app, "cambio.prueba", "Nueva-clave-678")
    assert r.status_code == 204 and rb.status_code == 401 and rn.status_code == 200
    evidencia["obtenido"] = f"cambio HTTP {r.status_code}; otra sesión → {rb.status_code}; nueva clave → {rn.status_code}"


def test_password_corta_rechazada(sesiones, evidencia):
    """CP-AUT-08 · Política mínima de contraseñas
    Datos: admin intenta crear una cuenta con contraseña "corta123" (8 caracteres).
    Esperado: HTTP 422 indicando el campo password."""
    r = sesiones("admin").post("/api/admin/usuarios", json={"identificador": "corta.prueba", "nombre": "Corta",
                                                            "rol": "ventas", "password": "corta123"})
    assert r.status_code == 422 and r.json()["campos"][0]["campo"] == "password"
    evidencia["obtenido"] = f"HTTP {r.status_code}; campo={r.json()['campos'][0]['campo']}"

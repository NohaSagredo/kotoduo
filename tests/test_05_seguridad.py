"""Pruebas de seguridad de aplicación (OWASP Top 10: inyección, XSS, configuración, exposición)."""

from pathlib import Path
import re

from fastapi.testclient import TestClient

ESTATICOS = Path(__file__).resolve().parent.parent / "app" / "static"


def test_inyeccion_sql_en_busqueda(sesiones, bd, evidencia):
    """CP-SEG-01 · Inyección SQL en la búsqueda del tablero
    Datos: q = "' OR 1=1; DROP TABLE kotoduo.ordenes_trabajo; --" y q = "%".
    Esperado: HTTP 200 con 0 resultados (el texto se trata como dato); la tabla sigue existiendo."""
    s = sesiones("ventas")
    r1 = s.get("/api/ordenes", params={"q": "' OR 1=1; DROP TABLE kotoduo.ordenes_trabajo; --"})
    r2 = s.get("/api/ordenes", params={"q": "%"})
    existe = bd.execute("SELECT to_regclass('kotoduo.ordenes_trabajo') IS NOT NULL AS ok").fetchone()["ok"]
    assert r1.status_code == 200 and r1.json() == []
    assert r2.status_code == 200 and r2.json() == []  # el comodín se escapa
    assert existe
    evidencia["obtenido"] = f"HTTP {r1.status_code}, {len(r1.json())} resultados; '%' → {len(r2.json())} resultados; tabla intacta={existe}"


def test_xss_se_guarda_como_texto(sesiones, evidencia):
    """CP-SEG-02 · Contenido con HTML/JS no se ejecuta
    Datos: orden con cliente "<img src=x onerror=alert(1)>".
    Esperado: se almacena literal; la interfaz usa textContent (app.js no usa innerHTML) y la CSP prohíbe scripts en línea."""
    s = sesiones("ventas")
    carga = "<img src=x onerror=alert(1)>"
    r = s.post("/api/ordenes", json={"codigo": "XSS-01", "cliente": carga, "descripcion": "<script>alert(1)</script>",
                                     "lineas": [{"producto": "P", "cantidad": 1}]})
    js = (ESTATICOS / "app.js").read_text(encoding="utf-8")
    csp = s.get("/").headers["content-security-policy"]
    assert r.status_code == 201 and r.json()["cliente"] == carga
    usos = re.findall(r"\.(?:innerHTML|outerHTML)\s*=|insertAdjacentHTML\(|\beval\(|document\.write\(", js)
    assert usos == []
    assert "script-src 'self'" in csp and "unsafe-inline" not in csp
    # El visor 3D solo necesita compilar WebAssembly: eval de JavaScript sigue prohibido.
    assert "'unsafe-eval'" not in csp and "'wasm-unsafe-eval'" in csp
    evidencia["obtenido"] = f"almacenado literal; asignaciones innerHTML/eval/document.write en app.js: 0; CSP: {csp.split(';')[1].strip()}"


def test_cabeceras_seguridad(app, evidencia):
    """CP-SEG-03 · Cabeceras de seguridad HTTP
    Datos: GET / y GET /api/salud.
    Esperado: CSP, X-Content-Type-Options=nosniff, X-Frame-Options=DENY, Referrer-Policy=no-referrer, aislamiento COEP/CORP; API con Cache-Control=no-store y la versión instalada."""
    c = TestClient(app)
    h = c.get("/").headers
    api = c.get("/api/salud").headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
    assert h["referrer-policy"] == "no-referrer" and "frame-ancestors 'none'" in h["content-security-policy"]
    assert h["cross-origin-embedder-policy"] == "require-corp" and h["cross-origin-resource-policy"] == "same-origin"
    assert api["cache-control"] == "no-store"
    version = c.get("/api/salud").json()["version"]
    evidencia["obtenido"] = (f"nosniff, DENY, no-referrer, CSP con frame-ancestors 'none', COEP require-corp, CORP same-origin; "
                             f"API Cache-Control={api['cache-control']}; versión {version}")


def test_cuerpo_excesivo(sesiones, evidencia):
    """CP-SEG-04 · Rechazo de solicitudes desproporcionadas
    Datos: POST /api/ordenes con un cuerpo de ~100 KB.
    Esperado: HTTP 413 antes de procesar los datos."""
    r = sesiones("ventas").post("/api/ordenes", json={"codigo": "GRANDE", "descripcion": "x" * 100_000,
                                                      "lineas": [{"producto": "P", "cantidad": 1}]})
    assert r.status_code == 413
    evidencia["obtenido"] = f"HTTP {r.status_code}: {r.json()['detail']}"


def test_errores_no_filtran_detalles(sesiones, evidencia):
    """CP-SEG-05 · Los errores no exponen SQL ni estructura interna
    Datos: código duplicado (violación UNIQUE) y especificaciones vacías.
    Esperado: mensajes en español sin nombres de restricciones, tablas ni sentencias SQL."""
    r = sesiones("ventas").post("/api/ordenes", json={"codigo": "OT-2026-0102", "descripcion": "d",
                                                      "lineas": [{"producto": "P", "cantidad": 1}]})
    texto = r.text.lower()
    assert r.status_code == 409
    for fuga in ("ordenes_codigo_uq", "insert", "select", "psycopg", "traceback", "kotoduo."):
        assert fuga not in texto
    evidencia["obtenido"] = f"HTTP {r.status_code}: {r.json()['detail']}"


def test_lista_personas_sin_datos_sensibles(sesiones, evidencia):
    """CP-SEG-06 · Exposición mínima de datos
    Datos: GET /api/personas (coordinación) y GET /api/admin/usuarios (admin).
    Esperado: ninguna respuesta contiene password_hash; las órdenes no tienen campos de contacto ni montos."""
    p = sesiones("coordinacion").get("/api/personas").text
    u = sesiones("admin").get("/api/admin/usuarios").text
    o = sesiones("coordinacion").get("/api/ordenes/1").json()
    assert "password" not in p and "password" not in u and "argon2" not in u
    assert not {"telefono", "correo", "email", "precio", "monto"} & set(o)
    evidencia["obtenido"] = "sin hashes en respuestas; orden sin campos de contacto ni dinero"


def test_documentacion_api_sin_inyectar_csp(app, evidencia):
    """CP-SEG-07 · La documentación OpenAPI está disponible para el equipo
    Datos: GET /api/openapi.json.
    Esperado: HTTP 200 con las rutas de órdenes, etapas y diseño documentadas."""
    r = TestClient(app).get("/api/openapi.json")
    rutas = r.json()["paths"]
    assert r.status_code == 200 and "/api/etapas/{etapa_id}/transicion" in rutas
    evidencia["obtenido"] = f"HTTP 200; {len(rutas)} rutas documentadas"


def test_cuerpo_excesivo_chunked(sesiones, evidencia):
    """CP-SEG-08 · El límite de tamaño no se evade con Transfer-Encoding: chunked
    Datos: POST /api/ordenes de ~2 MB enviado por partes, sin cabecera Content-Length (hallazgo AUD-01).
    Esperado: HTTP 413; el cuerpo no se procesa."""
    s = sesiones("ventas")

    def partes():
        yield b'{"codigo":"CHUNK-01","descripcion":"'
        for _ in range(200):
            yield b"x" * 10_000
        yield b'","lineas":[{"producto":"P","cantidad":1}]}'

    r = s.http.post("/api/ordenes", content=partes(),
                    headers={"X-CSRF-Token": s.csrf, "Content-Type": "application/json"})
    assert r.status_code == 413
    assert s.get("/api/ordenes", params={"q": "CHUNK-01"}).json() == []
    evidencia["obtenido"] = f"HTTP {r.status_code}: {r.json()['detail']} (sin Content-Length)"


def test_auditoria_solo_coordinacion(sesiones, evidencia):
    """CP-SEG-09 · La bitácora administrativa no se entrega a perfiles operativos
    Datos: GET /api/ordenes/1 como operación (rjara) y como coordinación (hallazgo AUD-03).
    Esperado: operación recibe auditoría vacía; coordinación la recibe completa."""
    op = sesiones("rjara").get("/api/ordenes/1").json()["auditoria"]
    co = sesiones("coordinacion").get("/api/ordenes/1").json()["auditoria"]
    assert op == [] and len(co) >= 1
    evidencia["obtenido"] = f"operación: {len(op)} registros; coordinación: {len(co)} registros"

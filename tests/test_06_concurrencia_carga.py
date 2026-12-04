"""Concurrencia y estrés contra un servidor uvicorn real (HTTP sobre la red local)."""

from concurrent.futures import ThreadPoolExecutor
import socket
import statistics
import threading
import time

import httpx2 as httpx
import psycopg
from psycopg.types.json import Jsonb
import pytest
import uvicorn

from .conftest import PASSWORD_DEMO


@pytest.fixture(scope="module")
def servidor_http(uris, demo_cargada):
    from app.config import Config
    from app.main import crear_app
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    app = crear_app(Config(database_url=uris["app"], cookie_secure=False, login_max_fallos_ip=10_000))
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=puerto, log_level="warning", ws="none"))
    hilo = threading.Thread(target=srv.run, daemon=True)
    hilo.start()
    base = f"http://127.0.0.1:{puerto}"
    for _ in range(100):
        try:
            if httpx.get(base + "/api/salud").status_code == 200:
                break
        except httpx.TransportError:
            time.sleep(0.05)
    yield base
    srv.should_exit = True
    hilo.join(5)


def _cliente(base, usuario):
    c = httpx.Client(base_url=base, timeout=20)
    r = c.post("/api/sesion", json={"identificador": usuario, "password": PASSWORD_DEMO})
    r.raise_for_status()
    c.headers["X-CSRF-Token"] = r.json()["csrf"]
    return c


def _p95(valores):
    return statistics.quantiles(valores, n=20)[18]


def test_doble_inicio_simultaneo(servidor_http, uris, evidencia):
    """CP-CON-01 · Dos personas inician la misma etapa al mismo tiempo
    Datos: orden CONC-01 sin diseño requerido; 10 solicitudes simultáneas de "iniciar" sobre su primera etapa.
    Esperado: exactamente 1 respuesta 200 y 9 respuestas 409; un solo evento en el historial."""
    coord = _cliente(servidor_http, "coordinacion")
    areas = {a["codigo"]: a["id"] for a in coord.get("/api/areas").json()}
    o = coord.post("/api/ordenes", json={"codigo": "CONC-01", "descripcion": "Concurrencia", "requiere_diseno": False,
                                         "lineas": [{"producto": "P", "cantidad": 1}]}).json()
    eid = coord.post(f"/api/ordenes/{o['id']}/etapas", json={"actividad": "Cortar", "area_id": areas["CON"]}).json()["id"]
    clientes = [_cliente(servidor_http, "coordinacion") for _ in range(10)]
    barrera = threading.Barrier(10)

    def iniciar(c):
        barrera.wait()
        return c.post(f"/api/etapas/{eid}/transicion", json={"estado": "en_proceso"}).status_code

    with ThreadPoolExecutor(10) as ex:
        codigos = sorted(ex.map(iniciar, clientes))
    with psycopg.connect(uris["propietario"]) as c:
        eventos = c.execute("SELECT count(*) FROM kotoduo.historial_etapas WHERE etapa_id = %s", (eid,)).fetchone()[0]
    assert codigos.count(200) == 1 and codigos.count(409) == 9 and eventos == 1, codigos
    evidencia["obtenido"] = f"200 x{codigos.count(200)}, 409 x{codigos.count(409)}; eventos en historial: {eventos}"


def test_estres_lectura_tablero(servidor_http, evidencia):
    """CP-CAR-01 · Estrés de lectura: 20 usuarios consultando el tablero
    Datos: 20 hilos concurrentes, 400 solicitudes en total a GET /api/ordenes y /api/mi-trabajo.
    Esperado: 100 % de respuestas 200; percentil 95 de latencia < 1 s."""
    clientes = [_cliente(servidor_http, u) for u in ("coordinacion", "lmunoz") * 10]

    def tarea(i):
        c = clientes[i % len(clientes)]
        url = "/api/mi-trabajo" if i % 2 else "/api/ordenes"
        t = time.perf_counter()
        r = c.get(url)
        return r.status_code, time.perf_counter() - t

    inicio = time.perf_counter()
    with ThreadPoolExecutor(20) as ex:
        res = list(ex.map(tarea, range(400)))
    total = time.perf_counter() - inicio
    lat = [t for _, t in res]
    ok = sum(1 for c, _ in res if c == 200)
    assert ok == 400 and _p95(lat) < 1.0
    evidencia["obtenido"] = (f"{ok}/400 respuestas 200; p50={statistics.median(lat)*1000:.0f} ms; "
                             f"p95={_p95(lat)*1000:.0f} ms; {400/total:.0f} solicitudes/s")


def test_estres_escritura(servidor_http, evidencia):
    """CP-CAR-02 · Estrés de escritura: 100 órdenes registradas en paralelo
    Datos: 10 hilos de "ventas" creando CARGA-000 a CARGA-099.
    Esperado: 100 respuestas 201, sin códigos duplicados ni errores 5xx; p95 < 2 s."""
    clientes = [_cliente(servidor_http, "ventas") for _ in range(10)]

    def crear(i):
        t = time.perf_counter()
        r = clientes[i % 10].post("/api/ordenes", json={"codigo": f"CARGA-{i:03d}", "descripcion": "Carga",
                                                       "lineas": [{"producto": "P", "cantidad": i + 1}]})
        return r.status_code, time.perf_counter() - t

    with ThreadPoolExecutor(10) as ex:
        res = list(ex.map(crear, range(100)))
    codigos = [c for c, _ in res]
    lat = [t for _, t in res]
    assert codigos.count(201) == 100 and _p95(lat) < 2.0
    evidencia["obtenido"] = f"201 x{codigos.count(201)}; p95={_p95(lat)*1000:.0f} ms"


def test_volumen_5000_ordenes(servidor_http, uris, evidencia):
    """CP-CAR-03 · Rendimiento con volumen: 5.000 órdenes y 20.000 etapas
    Datos: carga masiva directa en la BD; luego búsqueda, filtro por estado y detalle vía API.
    Esperado: cada consulta responde 200 en menos de 1,5 s."""
    with psycopg.connect(uris["propietario"]) as c:
        c.execute("SET search_path = kotoduo")
        creador = c.execute("SELECT id FROM usuarios WHERE identificador = 'ventas'").fetchone()[0]
        area = c.execute("SELECT id FROM areas WHERE codigo = 'BOR'").fetchone()[0]
        c.execute("""INSERT INTO ordenes_trabajo (codigo, descripcion, creada_por, requiere_diseno, fecha_compromiso)
                     SELECT 'VOL-' || g, 'Volumen ' || g, %s, false, current_date + (g %% 60)
                     FROM generate_series(1, 5000) g""", (creador,))
        c.execute("""INSERT INTO lineas_orden (orden_id, producto, cantidad, especificaciones)
                     SELECT id, 'Producto', 10, %s FROM ordenes_trabajo WHERE codigo LIKE 'VOL-%%'""",
                  (Jsonb({"talla": "M"}),))
        c.execute("""INSERT INTO etapas_orden (orden_id, posicion, actividad, area_id)
                     SELECT o.id, p * 10, 'Etapa ' || p, %s FROM ordenes_trabajo o, generate_series(1, 4) p
                     WHERE o.codigo LIKE 'VOL-%%'""", (area,))
        c.execute("ANALYZE")
    cli = _cliente(servidor_http, "coordinacion")
    tiempos = {}
    for nombre, url, params in (("búsqueda", "/api/ordenes", {"q": "VOL-4999"}),
                                ("filtro estado", "/api/ordenes", {"estado": "pendiente", "limite": 500}),
                                ("indicadores", "/api/ordenes/resumen", None),
                                ("detalle", "/api/ordenes/1", None)):
        t = time.perf_counter()
        r = cli.get(url, params=params)
        tiempos[nombre] = time.perf_counter() - t
        assert r.status_code == 200
    assert max(tiempos.values()) < 1.5, tiempos
    evidencia["obtenido"] = "; ".join(f"{k}: {v*1000:.0f} ms" for k, v in tiempos.items())

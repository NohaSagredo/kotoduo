"""Entorno de pruebas: PostgreSQL 16 temporal, migraciones reales y la API usando la
cuenta de mínimo privilegio kotoduo_app (igual que en producción)."""

from __future__ import annotations

from pathlib import Path
import os
import tempfile

from fastapi.testclient import TestClient
import pgserver
import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
import pytest

RAIZ = Path(__file__).resolve().parent.parent
MIGRACIONES = sorted((RAIZ / "database" / "migrations").glob("*.sql"))
PASSWORD_DEMO = "demo"


def aplicar_migraciones(uri_propietario: str) -> None:
    with psycopg.connect(uri_propietario, autocommit=True) as c:
        for archivo in MIGRACIONES:
            c.execute(archivo.read_text(encoding="utf-8"))
        c.execute("ALTER ROLE kotoduo_app WITH LOGIN")


@pytest.fixture(scope="session")
def servidor():
    directorio = tempfile.mkdtemp(prefix="kotoduo-pg-")
    srv = pgserver.get_server(directorio, cleanup_mode="delete")
    yield srv
    srv.cleanup()


@pytest.fixture(scope="session")
def uris(servidor):
    base = servidor.get_uri()
    with psycopg.connect(base, autocommit=True) as c:
        c.execute("DROP DATABASE IF EXISTS kotoduo_test")
        c.execute("CREATE DATABASE kotoduo_test")
    propietario = make_conninfo(base, dbname="kotoduo_test")
    aplicar_migraciones(propietario)
    app = make_conninfo(propietario, user="kotoduo_app")
    return {"propietario": propietario, "app": app}


@pytest.fixture(scope="session")
def demo_cargada(uris):
    os.environ["DATABASE_URL"] = uris["app"]
    os.environ["KOTODUO_DEMO_PASSWORD"] = PASSWORD_DEMO
    from app import cli
    cli.demo()
    # Historial sintético de semanas anteriores (lo usa la vista de indicadores).
    with psycopg.connect(uris["propietario"], autocommit=True) as c:
        c.execute((RAIZ / "database" / "demo" / "historico.sql").read_text(encoding="utf-8"))
    return True


@pytest.fixture(scope="session")
def app(uris, demo_cargada):
    from app.config import Config
    from app.main import crear_app
    cfg = Config(database_url=uris["app"], cookie_secure=False, login_max_fallos=5, login_max_fallos_ip=1000,
                 whatsapp_proveedor="simulado", whatsapp_app_secret="secreto-de-prueba",
                 whatsapp_verify_token="token-de-verificacion", despachador=False)
    aplicacion = crear_app(cfg)
    # Abre el ciclo de vida (pool de conexiones) una sola vez para toda la sesión de pruebas.
    with TestClient(aplicacion):
        yield aplicacion


class Sesion:
    """Cliente HTTP autenticado que envía el token CSRF automáticamente."""

    def __init__(self, app, identificador: str, password: str = PASSWORD_DEMO):
        # Sin "with": el ciclo de vida (pool) lo abre una sola vez el cliente base de la sesión.
        self.http = TestClient(app)
        r = self.http.post("/api/sesion", json={"identificador": identificador, "password": password})
        assert r.status_code == 200, r.text
        self.perfil = r.json()
        self.csrf = self.perfil["csrf"]

    def _h(self, h=None):
        return {"X-CSRF-Token": self.csrf, **(h or {})}

    def get(self, url, **kw):
        return self.http.get(url, **kw)

    def post(self, url, **kw):
        return self.http.post(url, headers=self._h(kw.pop("headers", None)), **kw)

    def patch(self, url, **kw):
        return self.http.patch(url, headers=self._h(kw.pop("headers", None)), **kw)

    def delete(self, url, **kw):
        return self.http.delete(url, headers=self._h(kw.pop("headers", None)), **kw)

    def cerrar(self):
        self.http.close()


@pytest.fixture(scope="session")
def sesiones(app):
    abiertas = {}

    def obtener(identificador: str) -> Sesion:
        if identificador not in abiertas:
            abiertas[identificador] = Sesion(app, identificador)
        return abiertas[identificador]

    yield obtener
    for s in abiertas.values():
        s.cerrar()


@pytest.fixture
def bd(uris):
    """Conexión del propietario para verificar efectos directamente en la BD."""
    with psycopg.connect(uris["propietario"], row_factory=dict_row, autocommit=True,
                         options="-c search_path=kotoduo") as c:
        yield c


@pytest.fixture
def bd_app(uris):
    """Conexión con la cuenta de la aplicación, para probar sus privilegios."""
    with psycopg.connect(uris["app"], row_factory=dict_row, autocommit=True,
                         options="-c search_path=kotoduo") as c:
        yield c


# ---------------------------------------------------------------- registro de evidencia
# Cada prueba documenta en su docstring:  "CP-XXX-NN · Título" / "Datos: ..." / "Esperado: ..."
# y anota lo observado en evidencia["obtenido"]. Al terminar se escribe
# evidencia/resultados.json, que scripts/generar_registro.py convierte en docs/REGISTRO_PRUEBAS.md.
import datetime as _dt
import json as _json
import platform as _platform
import time as _time

_RESULTADOS: list[dict] = []


@pytest.fixture
def evidencia(request):
    datos: dict = {}
    request.node._evidencia = datos
    return datos


def _parsear_doc(doc: str) -> dict:
    lineas = [l.strip() for l in (doc or "").strip().splitlines() if l.strip()]
    info = {"id": "", "titulo": "", "datos": "", "esperado": ""}
    if lineas:
        cabecera = lineas[0]
        if "·" in cabecera:
            info["id"], info["titulo"] = [x.strip() for x in cabecera.split("·", 1)]
        else:
            info["titulo"] = cabecera
    actual = None
    for l in lineas[1:]:
        for clave in ("Datos", "Esperado"):
            if l.startswith(clave + ":"):
                actual = clave.lower()
                info[actual] = l.split(":", 1)[1].strip()
                break
        else:
            if actual:
                info[actual] += " " + l
    return info


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    resultado = yield
    rep = resultado.get_result()
    if rep.when == "call" or (rep.when == "setup" and rep.failed):
        info = _parsear_doc(item.function.__doc__)
        ev = getattr(item, "_evidencia", {})
        _RESULTADOS.append({
            **info,
            "prueba": item.nodeid,
            "resultado": "APROBADA" if rep.passed else ("FALLIDA" if rep.failed else "OMITIDA"),
            "obtenido": ev.get("obtenido", ""),
            "duracion_s": round(rep.duration, 3),
            "error": str(rep.longrepr).splitlines()[-1][:300] if rep.failed else "",
        })


def pytest_sessionfinish(session, exitstatus):
    if not _RESULTADOS:
        return
    destino = RAIZ / "evidencia"
    destino.mkdir(exist_ok=True)
    (destino / "resultados.json").write_text(_json.dumps({
        "ejecutado_en": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "entorno": {"python": _platform.python_version(), "sistema": _platform.platform(),
                    "postgresql": "16 (pgserver, temporal)"},
        "casos": _RESULTADOS,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

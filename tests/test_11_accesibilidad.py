"""Versión 1.3: accesibilidad WCAG 2.2 AA. La revisión completa con navegador (axe-core, teclado,
320 px) está en scripts/prueba_e2e.py (CP-ACC-01 a 03); aquí, lo que se verifica sin navegador."""

from html.parser import HTMLParser
from pathlib import Path

from fastapi.testclient import TestClient

ESTATICOS = Path(__file__).resolve().parent.parent / "app" / "static"


class _Estructura(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lang, self.en_body, self.primero, self.vivos = None, False, None, {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "body":
            self.en_body = True
        elif self.en_body and self.primero is None:
            self.primero = (tag, a.get("class"), a.get("href"))
        if a.get("role") in ("status", "alert") and a.get("id"):
            self.vivos[a["id"]] = a["role"]


def test_pagina_base_accesible(app, evidencia):
    """CP-ACC-04 · La página base trae idioma, salto al contenido y zonas de anuncio
    Datos: GET / (index.html que sirve la API) y app.js.
    Esperado: lang="es"; el primer elemento del cuerpo es «Saltar al contenido» hacia #vista; avisos en role="status" y errores en role="alert"; la declaración de accesibilidad es una ruta pública."""
    r = TestClient(app).get("/")
    e = _Estructura()
    e.feed(r.text)
    js = (ESTATICOS / "app.js").read_text(encoding="utf-8")
    assert r.status_code == 200 and e.lang == "es"
    assert e.primero == ("a", "saltar", "#vista"), e.primero
    assert e.vivos.get("toast") == "status" and e.vivos.get("anuncio-error") == "alert", e.vivos
    assert "'#/accesibilidad'" in js and "[/^#\\/accesibilidad$/, vistaAccesibilidad]" in js
    evidencia["obtenido"] = (f"lang={e.lang}; primer elemento: enlace «Saltar al contenido» → #vista; "
                             f"zonas de anuncio {e.vivos}; #/accesibilidad pública")

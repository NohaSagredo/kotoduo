"""Driver del taller para Playwright: el único módulo que sabe cómo se entra a Kotoduo y dónde aparecen sus
avisos y diálogos. Lo usan la prueba de extremo a extremo, las capturas de docs/ y los scripts de la ES4
(manual de vistas, ensayo de la demo y auditoría visual), así que un cambio en el ingreso se arregla aquí.

    import taller
    with sync_playwright() as p:
        nav = taller.lanzar(p)
        pg = taller.pagina(nav, movil=True)
        taller.entrar(pg, "lmunoz")
        expect(taller.aviso(pg)).to_have_text("Etapa iniciada")

Configuración por entorno: KOTODUO_DEMO_PASSWORD (clave de la demostración), NAVEGADOR (chromium, firefox
o webkit) y CHROMIUM (ruta del Chromium local). La URL es el primer argumento del script si empieza con http.

Los scripts de la ES4 viven fuera del repositorio y lo importan así:
    sys.path.insert(0, str(Path(os.environ.get("KOTODUO_REPO", <carpeta Eva 3/kotoduo>)) / "scripts"))
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

URL = next((a.rstrip("/") for a in sys.argv[1:2] if a.startswith("http")), "http://127.0.0.1:8000")
PW = os.environ.get("KOTODUO_DEMO_PASSWORD", "demo")
NAVEGADOR = os.environ.get("NAVEGADOR", "chromium")
CHROMIUM = os.environ.get("CHROMIUM", str(Path.home() / ".local/bin/chromium"))
ESCRITORIO = {"width": 1366, "height": 900}
TELEFONO = {"width": 390, "height": 844}


def lanzar(p, navegador: str = NAVEGADOR):
    """Abre el navegador sin ventana. En Chromium, WebGL por software (SwiftShader) para que el visor 3D
    funcione también sin GPU; usa el Chromium local si existe y, si no, el que instala Playwright."""
    if navegador == "chromium":
        return p.chromium.launch(executable_path=CHROMIUM if Path(CHROMIUM).exists() else None, headless=True,
                                 args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    return getattr(p, navegador).launch(headless=True)


def pagina(nav, movil: bool = False, *, ventana: dict | None = None, errores: list | None = None, **opciones):
    """Pestaña nueva en un contexto propio (cookies y almacenamiento aparte), en español de Chile y hora de
    Temuco. `errores` recibe los errores de JavaScript de la página; `opciones` va tal cual a new_context
    (color_scheme, reduced_motion, device_scale_factor, record_video_dir…)."""
    ajustes = {"viewport": ventana or (TELEFONO if movil else ESCRITORIO), "has_touch": movil, "locale": "es-CL",
               "timezone_id": "America/Santiago", "accept_downloads": True}
    if movil and nav.browser_type.name != "firefox":   # Firefox no emula dispositivos móviles
        ajustes["is_mobile"] = True
    ajustes.update(opciones)
    pg = nav.new_context(**ajustes).new_page()
    if errores is not None:
        pg.on("pageerror", lambda e: errores.append(str(e)))
    return pg


def abrir_ingreso(pg) -> None:
    """Despliega la tarjeta de ingreso con «Iniciar sesión» y espera a que termine la animación. Si la
    tarjeta ya llegó abierta (un QR sin sesión o un destino pendiente), no hace nada."""
    boton = pg.locator("button.abrir-ingreso")
    boton.wait_for(state="attached")   # con la tarjeta abierta el botón queda oculto
    if boton.get_attribute("aria-expanded") != "true":
        boton.click()
    pg.locator(".ingreso.abierto #usuario").wait_for()


def entrar(pg, usuario: str, *, ruta: str = "#/acceso", clave: str = PW) -> None:
    """Entra como `usuario` desde un documento nuevo y sin sesión previa, y espera la barra de la app.
    `ruta` es la pantalla de llegada (p. ej. la orden de un QR): la app vuelve a ella tras ingresar."""
    pg.context.clear_cookies()
    # Documento nuevo: nada de la sesión anterior queda en memoria. Firefox interrumpe about:blank en
    # pestañas recién abiertas o tras emulate_media, así que pasa por /api/salud; WebKit no puede pasar
    # por ahí, porque su visor de JSON usa estilos en línea y la CSP de la API los rechaza.
    pg.goto(f"{URL}/api/salud" if pg.context.browser.browser_type.name == "firefox" else "about:blank")
    pg.goto(f"{URL}/{ruta}")
    abrir_ingreso(pg)
    pg.fill("#usuario", usuario)
    pg.fill("#clave", clave)
    pg.click("#acceso-tarjeta button[type=submit]")
    pg.locator("#barra:not([hidden])").wait_for()


def aviso(pg):
    """El aviso breve de la app («Etapa iniciada», «Orden registrada»…)."""
    return pg.locator("#toast")


def dialogo(pg):
    """El diálogo abierto (confirmar, detener una etapa, registrar producción…)."""
    return pg.locator("#dialogo")


def siguiente(pg) -> None:
    """Avanza un paso en el formulario de nueva orden («Siguiente», «Revisar» u «Omitir y revisar»)."""
    pg.locator(".form-acciones .siguiente").click()


def llenar_orden(pg, codigo: str, cliente: str, descripcion: str, producto: str, cantidad: str,
                 tipo: str | None = None, dato: str | None = None) -> None:
    """Recorre los cinco pasos de «Nueva orden» y deja la orden en «Revisar» lista para registrar."""
    pg.wait_for_selector("#n-codigo")
    pg.fill("#n-codigo", codigo)
    pg.fill("#n-cliente", cliente)
    pg.fill("#n-desc", descripcion)
    siguiente(pg)
    pg.locator(".linea-form input").nth(0).fill(producto)
    pg.locator(".linea-form input[type=number]").fill(cantidad)
    if dato:
        pg.locator(".linea-form .kv").nth(0).locator("input").nth(1).fill(dato)
    siguiente(pg)
    if tipo:
        pg.select_option("#n-tipo", label=tipo)
    siguiente(pg)
    siguiente(pg)

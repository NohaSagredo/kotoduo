# /// script
# dependencies = ["playwright==1.52.0"]
# ///
"""Recorre la app con un navegador real y guarda capturas en docs/capturas/.
Requiere el servidor en marcha (scripts/servidor_local.py) y Chromium.
    uv run --script scripts/capturas.py [URL]
"""
import os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
PW = os.environ.get("KOTODUO_DEMO_PASSWORD", "demo")
OUT = Path(__file__).resolve().parent.parent / "docs" / "capturas"
OUT.mkdir(parents=True, exist_ok=True)
CHROMIUM = os.environ.get("CHROMIUM", str(Path.home() / ".local/bin/chromium"))
errores = []

def abrir_ingreso(pg):
    """1.6: la tarjeta de ingreso se despliega con «Iniciar sesión» (tras un QR ya llega abierta)."""
    boton = pg.locator("button.abrir-ingreso")
    boton.wait_for(state="attached")   # con la tarjeta abierta el botón queda oculto
    if boton.get_attribute("aria-expanded") != "true":
        boton.click()
    pg.wait_for_selector(".ingreso.abierto #usuario")


def ingresar(page, usuario):
    page.goto(URL + "/#/acceso")
    abrir_ingreso(page)
    page.fill("#usuario", usuario); page.fill("#clave", PW); page.click("button[type=submit]")
    page.wait_for_selector("#barra:not([hidden])"); page.wait_for_timeout(400)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROMIUM, headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    def nueva(movil=False, tema="light"):
        ctx = b.new_context(viewport={"width": 390, "height": 844} if movil else {"width": 1366, "height": 900},
                            device_scale_factor=2, is_mobile=movil, has_touch=movil, locale="es-CL",
                            color_scheme=tema, timezone_id="America/Santiago",
                            # Sin transiciones: la captura de página completa cambia el alto de la ventana y
                            # dejaría a medio camino la barra de filtros «fija» u otras animaciones.
                            reduced_motion="reduce")
        pg = ctx.new_page()
        pg.on("console", lambda m: m.type in ("error", "warning") and errores.append(f"{m.type}: {m.text} [{m.location.get('url', '')}]"))
        pg.on("pageerror", lambda e: errores.append(f"pageerror: {e}"))
        return ctx, pg

    ctx, pg = nueva(True); pg.goto(URL); pg.wait_for_selector("button.abrir-ingreso"); pg.wait_for_timeout(2500); pg.screenshot(path=OUT / "01_acceso_movil.png")
    abrir_ingreso(pg); pg.wait_for_timeout(600); pg.screenshot(path=OUT / "01b_acceso_movil_tarjeta.png"); ctx.close()

    ctx, pg = nueva(True); ingresar(pg, "lmunoz"); pg.screenshot(path=OUT / "02_operario_mi_trabajo_movil.png")
    pg.get_by_role("button", name="Registrar producción").first.click(); pg.wait_for_timeout(200)
    pg.screenshot(path=OUT / "10_registrar_produccion_movil.png"); ctx.close()
    ctx, pg = nueva(True); ingresar(pg, "dlagos"); pg.screenshot(path=OUT / "03_operario_detenida_movil.png"); ctx.close()

    ctx, pg = nueva(); ingresar(pg, "coordinacion"); pg.screenshot(path=OUT / "04_coordinacion_tablero.png", full_page=True)
    pg.goto(URL + "/#/orden/1"); pg.wait_for_selector(".ruta"); pg.wait_for_timeout(300); pg.screenshot(path=OUT / "05_detalle_orden.png", full_page=True); ctx.close()

    ctx, pg = nueva(); ingresar(pg, "diseno"); pg.screenshot(path=OUT / "06_diseno_bandeja.png", full_page=True); ctx.close()
    ctx, pg = nueva(); ingresar(pg, "ventas"); pg.goto(URL + "/#/nueva"); pg.wait_for_selector("#n-codigo")
    pg.select_option("#n-tipo", label="Bordado industrial"); pg.wait_for_timeout(200); pg.screenshot(path=OUT / "07_ventas_nueva_orden.png", full_page=True); ctx.close()
    # Sin animaciones: la captura de página completa no espera a que entren las listas largas.
    ctx, pg = nueva(); pg.emulate_media(reduced_motion="reduce"); ingresar(pg, "admin"); pg.goto(URL + "/#/admin"); pg.wait_for_selector(".tabla"); pg.wait_for_timeout(800); pg.mouse.wheel(0, 4000); pg.wait_for_timeout(1500); pg.evaluate("scrollTo(0, 0)"); pg.mouse.move(0, 0); pg.wait_for_timeout(500); pg.screenshot(path=OUT / "08_admin.png", full_page=True); ctx.close()
    ctx, pg = nueva(True); ingresar(pg, "coordinacion"); pg.wait_for_selector(".tabla tbody tr")
    pg.evaluate("scrollTo(0, document.querySelector('.tabla tbody tr').getBoundingClientRect().top + scrollY - 300)"); pg.wait_for_timeout(1200)
    pg.screenshot(path=OUT / "09_tablero_movil.png"); ctx.close()
    ctx, pg = nueva(); ingresar(pg, "coordinacion"); pg.get_by_role("button", name="Por área").click(); pg.wait_for_timeout(400)
    pg.screenshot(path=OUT / "11_tablero_por_area.png", full_page=True); ctx.close()
    ctx, pg = nueva(); ingresar(pg, "lmunoz"); pg.wait_for_timeout(300)
    pg.screenshot(path=OUT / "12_operario_mi_trabajo_escritorio.png", clip={"x": 0, "y": 0, "width": 1366, "height": 600}); ctx.close()

    # Vista 3D (sin giro automático, para que la captura salga de frente).
    ctx = b.new_context(viewport={"width": 1366, "height": 900}, device_scale_factor=2, locale="es-CL", reduced_motion="reduce")
    pg = ctx.new_page(); ingresar(pg, "coordinacion"); pg.goto(URL + "/#/orden/1"); pg.wait_for_selector(".ruta")
    pg.get_by_role("button", name="Ver en 3D").first.click(); pg.wait_for_selector("model-viewer.listo", timeout=60000); pg.wait_for_timeout(1500)
    pg.screenshot(path=OUT / "13_vista_3d.png"); ctx.close()

    ctx, pg = nueva(); ingresar(pg, "coordinacion"); pg.goto(URL + "/#/indicadores"); pg.wait_for_selector(".graficos"); pg.mouse.move(0, 0); pg.wait_for_timeout(1500)
    pg.screenshot(path=OUT / "14_indicadores.png", full_page=True); ctx.close()
    ctx, pg = nueva(True); pg.goto(URL + "/#/privacidad"); pg.wait_for_selector(".privacidad"); pg.wait_for_timeout(800)
    pg.screenshot(path=OUT / "15_privacidad_movil.png"); ctx.close()
    ctx, pg = nueva(True); ingresar(pg, "coordinacion"); pg.goto(URL + "/#/indicadores"); pg.wait_for_selector(".graficos"); pg.wait_for_timeout(1500)
    pg.evaluate("scrollTo(0, document.querySelector('.cifras').getBoundingClientRect().top + scrollY - 84)"); pg.wait_for_timeout(1200)
    pg.screenshot(path=OUT / "16_indicadores_movil.png"); ctx.close()

    # Hoja de trabajo imprimible con QR.
    ctx, pg = nueva(); ingresar(pg, "coordinacion"); pg.goto(URL + "/#/orden/1/imprimir"); pg.wait_for_selector(".hoja")
    pg.wait_for_function("document.querySelector('.hoja-qr img').naturalWidth > 0"); pg.wait_for_timeout(500)
    pg.screenshot(path=OUT / "17_hoja_trabajo.png", full_page=True); ctx.close()
    # Avisos de la campana.
    ctx, pg = nueva(); ingresar(pg, "coordinacion"); pg.wait_for_selector("#btn-avisos .insignia", timeout=15000)
    pg.locator("#btn-avisos").click(); pg.wait_for_selector("#dialogo .lista-avisos li"); pg.wait_for_timeout(600)
    pg.screenshot(path=OUT / "18_avisos.png"); ctx.close()
    # Importación desde la planilla: revisión previa con la plantilla descargable.
    ctx, pg = nueva(); ingresar(pg, "ventas"); plantilla = pg.request.get(URL + "/api/ordenes/plantilla.csv").body()
    pg.goto(URL + "/#/nueva"); pg.get_by_role("button", name="Importar planilla").click()
    pg.set_input_files("#imp-archivo", files=[{"name": "ordenes.csv", "mimeType": "text/csv", "buffer": plantilla}])
    pg.wait_for_selector("#dialogo .resultado-importacion tbody tr"); pg.wait_for_timeout(500)
    pg.screenshot(path=OUT / "19_importar_planilla.png"); ctx.close()
    # Tipos de trabajo y rutas modelo (Administración).
    ctx, pg = nueva(); ingresar(pg, "admin"); pg.goto(URL + "/#/admin"); pg.wait_for_selector(".lista-tipos")
    tarjeta = pg.locator(".card:has(> .lista-tipos), .card:has(.lista-tipos)").last
    tarjeta.scroll_into_view_if_needed(); pg.mouse.move(0, 0); pg.wait_for_timeout(800)
    tarjeta.screenshot(path=OUT / "20_tipos_trabajo.png"); ctx.close()
    # Modo oscuro (1.5): el ingreso en computador y el tablero, con el reloj del taller en la barra.
    ctx, pg = nueva(tema="dark"); pg.goto(URL); pg.wait_for_selector("button.abrir-ingreso"); pg.wait_for_timeout(1500)
    pg.screenshot(path=OUT / "21_acceso_escritorio_oscuro.png")
    abrir_ingreso(pg); pg.wait_for_timeout(600); pg.screenshot(path=OUT / "21b_acceso_escritorio_oscuro_tarjeta.png"); ctx.close()
    ctx, pg = nueva(tema="dark"); ingresar(pg, "coordinacion"); pg.mouse.move(0, 0); pg.wait_for_timeout(600)
    pg.screenshot(path=OUT / "22_tablero_oscuro.png"); ctx.close()

    b.close()

print("\n".join(errores) or "Sin errores de consola")
print("Capturas en", OUT)

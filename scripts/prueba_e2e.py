# /// script
# dependencies = ["playwright==1.52.0"]
# ///
"""Prueba de extremo a extremo con navegador real sobre la base de demostración recién creada.

    uv run python scripts/servidor_local.py --reiniciar     # en otra terminal
    uv run --script scripts/prueba_e2e.py                   # Chromium
    NAVEGADOR=firefox uv run --script scripts/prueba_e2e.py # Firefox o WebKit (motor de Safari)

Cada navegador necesita la base recién creada (los pasos crean y cambian datos). Escribe
evidencia/e2e.json (Chromium) o evidencia/e2e-<navegador>.json con el resultado de cada paso.
"""
import datetime
from importlib.metadata import version
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import TimeoutError as PWTimeout, expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import taller  # noqa: E402  (driver compartido: ingreso, avisos y diálogos)

URL, PW, NAVEGADOR = taller.URL, taller.PW, taller.NAVEGADOR
NOMBRES = {"chromium": "Chromium", "firefox": "Firefox", "webkit": "WebKit (motor de Safari)"}
RAIZ = Path(__file__).resolve().parent.parent
pasos, errores_js, paginas = [], [], []
FALLAS = RAIZ / "evidencia" / "e2e-fallas"
# axe-core 4.14.1 (Deque Systems, licencia MPL-2.0, archivo sin modificar): revisión automática WCAG.
AXE = (RAIZ / "scripts" / "vendor" / "axe.min.js").read_text(encoding="utf-8")
WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
# Pantallas revisadas por perfil (None = sin sesión). La orden 1 existe en la base de demostración.
VISTAS_ACC = {
    None: ["#/acceso", "#/privacidad", "#/accesibilidad"],
    "lmunoz": ["#/mi-trabajo", "#/tablero", "#/orden/1"],
    "diseno": ["#/diseno"],
    "ventas": ["#/tablero", "#/nueva"],
    "coordinacion": ["#/tablero", "#/indicadores", "#/orden/1", "#/orden/1/imprimir"],
    "admin": ["#/admin", "#/whatsapp-simulador"],
}


# WebKit de Playwright en Linux a veces pierde la pestaña de un caso al cerrarse las del caso anterior, o
# la deja sin responder (pasa igual con la 1.7.0; no ocurre en Chromium ni en Firefox). Solo en ese caso
# —el error de pestaña perdida, o una pestaña que ni siquiera deja tomar una captura— se repite el caso,
# hasta dos veces, y la evidencia anota cuántos intentos tomó.
PESTANA_PERDIDA = "Target page, context or browser has been closed"


def cerrar_pestanas():
    # Ningún caso usa las pestañas de otro: se cierran al terminar. Abiertas, cada una seguía consultando
    # avisos y animando, y WebKit se hacía cada vez más lento hasta agotar el equipo del CI.
    abiertas = paginas[:]
    paginas.clear()
    for pg in abiertas:
        try:
            pg.context.close()
        except Exception:  # noqa: BLE001  (ya cerrada por el propio caso)
            pass


def paso(id_, descripcion, esperado, fn):
    t = time.perf_counter()
    for intento in (1, 2, 3):
        try:
            obtenido = fn()
            resultado = "APROBADA"
        except Exception as e:  # noqa: BLE001
            obtenido, resultado = (str(e) or repr(e)).splitlines()[0], "FALLIDA"
            perdida = PESTANA_PERDIDA in obtenido
            # Captura de la última pantalla abierta, para diagnosticar sin repetir la prueba.
            if paginas and not perdida:
                FALLAS.mkdir(parents=True, exist_ok=True)
                try:
                    paginas[-1].screenshot(path=FALLAS / f"{NAVEGADOR}-{id_}.png", full_page=True, timeout=15_000)
                except Exception:  # noqa: BLE001  (la pestaña no responde)
                    perdida = True
        cerrar_pestanas()
        if resultado == "APROBADA" or not perdida or intento == 3:
            break
        print(f"   ↻ {id_}: el navegador perdió la pestaña o no responde; se repite el caso")
    pasos.append({"id": id_, "descripcion": descripcion, "esperado": esperado, "obtenido": obtenido,
                  "resultado": resultado, "duracion_s": round(time.perf_counter() - t, 2), "intentos": intento})
    print("✔" if resultado == "APROBADA" else "✘", id_, descripcion, "→", obtenido + (f" ({intento} intentos)" if intento > 1 else ""))


with sync_playwright() as p:
    nav = taller.lanzar(p)

    def pagina(movil=True):
        pg = taller.pagina(nav, movil, errores=errores_js)
        paginas.append(pg)
        pg.on("crash", lambda: print("   ⚠ la pestaña se cayó:", pg.url))
        # Un bloqueo de la política de seguridad (CSP) también cuenta como error de la interfaz.
        pg.on("console", lambda m: m.type == "error" and "Content Security Policy" in m.text
              and errores_js.append(f"{m.text} [{pg.url.removeprefix(URL)}; origen: "
                                    f"{m.location.get('url', '').removeprefix(URL)}:{m.location.get('lineNumber')}]"))
        return pg

    def e2e01():
        pg = pagina()
        pg.goto(URL + "/#/acceso")
        taller.abrir_ingreso(pg)
        pg.fill("#usuario", "lmunoz")
        pg.fill("#clave", "incorrecta")
        pg.click("button[type=submit]")
        expect(pg.locator(".error-campo")).to_have_text("Usuario o contraseña incorrectos")
        return "mensaje genérico visible; permanece en la pantalla de acceso"

    def e2e02():
        pg = pagina()
        taller.entrar(pg, "lmunoz")
        pg.locator("article.trabajo", has_text="OT-2026-0101").get_by_role("button", name="Completar etapa").click()
        taller.dialogo(pg).get_by_role("button", name="Completar").click()
        expect(taller.aviso(pg)).to_contain_text("Sigue: Revisar calidad y cortar hilos")
        expect(pg.locator("h1")).to_have_text("No tienes trabajos para hacer ahora")
        return "aviso: " + taller.aviso(pg).inner_text()

    def e2e03():
        pg = pagina()
        taller.entrar(pg, "dlagos")
        pg.locator("article.trabajo", has_text="Imprimir en gran formato").get_by_role("button", name="Reanudar etapa").click()
        expect(taller.aviso(pg)).to_have_text("Etapa reanudada")
        pg.locator("article.trabajo", has_text="Imprimir en gran formato").get_by_role("button", name="Reportar problema").click()
        taller.dialogo(pg).get_by_role("button", name="Detener").click()
        expect(taller.dialogo(pg).locator(".error-campo")).to_have_text("Describe el impedimento.")
        pg.select_option("#dlg-cat", "insumos")
        pg.fill("#dlg-texto", "Lona dañada, se espera reposición")
        taller.dialogo(pg).get_by_role("button", name="Detener").click()
        expect(taller.aviso(pg)).to_contain_text("Etapa detenida")
        expect(pg.locator("article.trabajo .aviso", has_text="Falta de insumos: Lona dañada")).to_be_visible()
        return "reanudó; detener sin motivo bloqueado; con tipo y motivo queda visible en la tarjeta"

    def e2e04():
        pg = pagina()
        taller.entrar(pg, "aperez")
        tarjeta = pg.locator("article.trabajo.actual", has_text="OT-2026-0102")
        expect(tarjeta.get_by_role("button", name="Iniciar etapa")).to_be_disabled()
        expect(tarjeta).to_contain_text("aún no está aprobado")
        return "botón Iniciar deshabilitado con aviso de diseño no aprobado"

    def e2e05():
        pg = pagina(False)
        taller.entrar(pg, "diseno")
        pg.locator("article.pieza-diseno", has_text="OT-2026-0102").get_by_role("button", name="Aprobar").click()
        expect(taller.aviso(pg)).to_contain_text("aprobado")
        # Falta el papel de sublimación: coordinación lo marca disponible antes de iniciar.
        pc = pagina(False)
        taller.entrar(pc, "coordinacion")
        pc.fill("#f-q", "OT-2026-0102"); pc.wait_for_timeout(600)
        pc.locator(".tabla tbody tr").first.click()
        pc.get_by_role("tab", name="Materiales y productos").click()
        pc.get_by_role("checkbox", name="Papel de sublimación disponible").check()
        expect(taller.aviso(pc)).to_contain_text("Papel de sublimación: disponible")
        pg2 = pagina()
        taller.entrar(pg2, "aperez")
        pg2.locator("article.trabajo.actual", has_text="OT-2026-0102").get_by_role("button", name="Iniciar etapa").click()
        expect(taller.aviso(pg2)).to_have_text("Etapa iniciada")
        return "diseño aprobado; material marcado disponible; el operario de sublimación inició la etapa"

    def e2e06():
        pg = pagina(False)
        taller.entrar(pg, "ventas")
        pg.goto(URL + "/#/nueva")
        taller.llenar_orden(pg, "ot-2026-0200", "Liceo Pablo Neruda", "Buzos escolares bordados",
                            "Buzo escolar", "45", tipo="Bordado industrial", dato="S a XL")
        expect(pg.locator(".revision")).to_contain_text("Buzo escolar")
        pg.get_by_role("button", name="Registrar orden").click()
        expect(pg.locator("h1")).to_have_text("OT-2026-0200")
        expect(pg.locator(".ruta li")).to_have_count(4)
        return "OT-2026-0200 creada (código normalizado) con 4 etapas; se abrió su detalle"

    def e2e07():
        pg = pagina(False)
        taller.entrar(pg, "coordinacion")
        pg.select_option("#f-estado", "pausada")
        expect(pg.locator(".tabla tbody tr")).to_have_count(1)
        pg.locator(".tabla tbody tr").first.click()
        pg.get_by_role("tab", name="Historial").click()
        historial = pg.locator(".card", has=pg.get_by_role("heading", name="Historial de avance"))
        expect(historial).to_contain_text("Lona dañada")
        return "filtro 'Detenida' → 1 orden; su historial muestra el motivo y el actor"

    def e2e08():
        pg = pagina()
        taller.entrar(pg, "lmunoz")
        pg.goto(URL + "/#/admin")
        expect(pg.locator("#vista")).to_contain_text("Solo administración")
        return "operación no accede a Administración"

    def e2e10():
        pg = pagina()
        taller.entrar(pg, "lmunoz")
        tarjeta = pg.locator("article.trabajo.actual", has_text="OT-2026-0101")
        expect(tarjeta.locator(".produccion")).to_contain_text("35 de 60")
        tarjeta.get_by_role("button", name="Registrar producción").click()
        pg.get_by_role("button", name="Sumar 10", exact=True).click()
        taller.dialogo(pg).get_by_role("button", name="Sumar 1", exact=True).nth(1).click()   # 1 de merma
        taller.dialogo(pg).get_by_role("button", name="Registrar").click()
        expect(taller.dialogo(pg).locator(".error-campo")).to_have_text("Explica la causa de la merma.")
        pg.fill("#pr-nota", "Hilo cortado")
        taller.dialogo(pg).get_by_role("button", name="Registrar").click()
        expect(taller.aviso(pg)).to_contain_text("45 de 60 buenas · 3 merma")
        expect(pg.locator("article.trabajo.actual", has_text="OT-2026-0101").locator(".produccion")).to_contain_text("45 de 60")
        return "35→45 de 60 buenas; merma sin explicación bloqueada; con explicación registrada (3 merma)"

    def e2e09():
        pg = pagina(False)
        taller.entrar(pg, "coordinacion")
        resultado = []
        for nombre in ("En proceso", "Detenidas", "Por iniciar", "Diseño por resolver", "Atrasadas", "Urgentes", "Listas para entregar"):
            tarjeta = pg.locator("button.kpi", has_text=nombre)
            n = int(tarjeta.locator("b").get_attribute("data-contar"))  # valor final; el texto anima desde 0
            tarjeta.click()
            expect(pg.locator("button.kpi.activo", has_text=nombre)).to_be_visible()
            filas = pg.locator(".tabla tbody tr")
            expect(filas).to_have_count(n) if n else expect(pg.locator(".vacio")).to_be_visible()
            resultado.append(f"{nombre} {n}={filas.count()}")
            tarjeta.click()  # quitar el filtro
        return "; ".join(resultado)

    def e2e11():
        pg = pagina()
        taller.entrar(pg, "aperez")
        libre = pg.locator("article.trabajo", has_text="Imprimir papel de transferencia")
        libre.get_by_role("button", name="Tomar este trabajo").click()
        expect(taller.aviso(pg)).to_contain_text("quedó a tu nombre")
        tarjeta = pg.locator("article.trabajo.actual", has_text="OT-2026-0102")
        expect(tarjeta).to_contain_text("Imprimir papel de transferencia")
        return "la operaria tomó la etapa sin responsable de su área; pasó a su lista de trabajo actual"

    def esperar_imagen(pg, img, segundos=15):
        # Sondeo desde Python: no evalúa texto como código, así no choca con la CSP de la app.
        # Cada consulta espera poco: si la vista se repinta, el siguiente intento toma el nodo nuevo.
        for _ in range(segundos * 10):
            try:
                if img.evaluate("i => i.complete && i.naturalWidth > 0", timeout=1000):
                    return
            except PWTimeout:
                pass
            pg.wait_for_timeout(100)
        raise AssertionError("la imagen no terminó de cargar")

    def e2e13():
        pg = pagina()
        taller.entrar(pg, "lmunoz")
        img = pg.locator("article.trabajo.actual", has_text="OT-2026-0101").locator(".miniatura img")
        expect(img).to_be_visible()
        esperar_imagen(pg, img)
        ancho = img.evaluate("i => i.naturalWidth")
        pg.locator(".miniatura").first.click()
        expect(taller.dialogo(pg).locator("img.imagen-grande")).to_be_visible()
        return f"miniatura del diseño aprobado cargada ({ancho} px de ancho); al tocarla se abre en grande"

    def e2e14():
        pg = pagina()
        taller.entrar(pg, "lmunoz")
        pg.locator("article.trabajo.actual", has_text="OT-2026-0101").get_by_role("button", name="Ver en 3D").click()
        pg.wait_for_selector("#dialogo model-viewer.listo, #dialogo img.imagen-grande", timeout=60000)
        if taller.dialogo(pg).locator("img.imagen-grande").count():
            # Equipo sin WebGL (p. ej. un servidor sin GPU): la app debe caer a la imagen y avisarlo.
            expect(taller.dialogo(pg).locator(".aviso")).to_contain_text("no puede mostrar 3D")
            esperar_imagen(pg, taller.dialogo(pg).locator("img.imagen-grande"))
            return "navegador sin WebGL: en vez del 3D se muestra la imagen del diseño con el aviso correspondiente"
        arte = taller.dialogo(pg).locator(".opcion-arte[aria-pressed=true]").inner_text()
        textura = pg.evaluate("""() => { const m = document.querySelector('#dialogo model-viewer').model.materials;
            return !!m.find(x => x.name === 'estampado').pbrMetallicRoughness.baseColorTexture.texture; }""")
        assert textura, "el estampado no recibió la textura del arte"
        pg.get_by_role("button", name="Tela Blanco").click()
        color = pg.evaluate("""() => document.querySelector('#dialogo model-viewer').model.materials
            .find(x => x.name === 'tela').pbrMetallicRoughness.baseColorFactor.slice(0, 3).map(v => v.toFixed(2)).join(' ')""")
        assert all(float(v) > 0.8 for v in color.split()), f"la tela no cambió a blanco ({color})"
        return f"polera 3D cargada con el arte '{arte}' aplicado; tela cambiada a blanco (RGB lineal {color})"

    def e2e12():
        pg = pagina(False)
        taller.entrar(pg, "coordinacion")
        pg.locator("button.kpi", has_text="Listas para entregar").click()
        pg.locator(".tabla tbody tr", has_text="OT-2026-0105").click()
        pg.get_by_role("button", name="Registrar entrega").click()
        taller.dialogo(pg).get_by_role("button", name="Registrar entrega").click()
        expect(taller.aviso(pg)).to_contain_text("OT-2026-0105 entregada")
        expect(pg.locator(".siguiente.entregada")).to_contain_text("Entregada el")
        return "orden lista → entregada; queda el registro de fecha y autor; sale del tablero"

    def e2e15():
        pg = pagina(False)
        taller.entrar(pg, "coordinacion")
        pg.locator("#nav a", has_text="Indicadores").click()
        expect(pg.locator(".cifra")).to_have_count(4)
        expect(pg.locator(".grafico")).to_have_count(4)
        cumplimiento = pg.locator(".cifra", has_text="Entregas a tiempo").locator("b").inner_text()
        filas = pg.locator(".grafico").first.locator(".fila-grafico")
        filas.first.hover()
        expect(pg.locator(".tip-grafico.visible")).to_contain_text("espera")
        tabla = pg.locator(".grafico").first.locator(".datos-grafico")
        tabla.locator("summary").click()
        n_filas, n_tabla = filas.count(), tabla.locator("tbody tr").count()
        assert n_filas == n_tabla and n_filas >= 5, f"{n_filas} barras vs {n_tabla} filas en la tabla"
        hallazgo = pg.locator(".hallazgo b").inner_text()
        pg.get_by_role("button", name="12 meses").click()
        expect(pg.get_by_role("button", name="12 meses")).to_have_attribute("aria-pressed", "true")
        return f"4 cifras y 4 gráficos; cumplimiento {cumplimiento.replace(chr(10), ' ')}; {n_filas} áreas = {n_tabla} filas de la tabla; detalle al pasar el mouse; hallazgo: {hallazgo}"

    def e2e16():
        pg = pagina()
        pg.goto(URL + "/#/acceso")
        taller.abrir_ingreso(pg)   # el enlace está en la tarjeta
        pg.get_by_role("link", name="Aviso de privacidad").click()
        expect(pg.locator(".privacidad h1")).to_have_text("Aviso de privacidad")
        secciones = pg.locator(".privacidad h2").count()
        assert pg.locator("#barra").is_hidden(), "la barra no debería mostrarse sin sesión"
        adm = pagina(False)
        taller.entrar(adm, "admin")
        adm.goto(URL + "/#/admin")
        with adm.expect_download() as descarga:
            adm.locator(".tabla tbody tr", has_text="lmunoz").get_by_role("link", name="Sus datos").click()
        ruta = descarga.value.path()
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
        assert datos["cuenta"]["identificador"] == "lmunoz" and "password_hash" not in json.dumps(datos)
        return (f"aviso visible sin sesión ({secciones} secciones); admin descarga {descarga.value.suggested_filename} "
                f"con {len(datos['cambios_de_etapa'])} cambios de etapa y sin hash de contraseña")

    def id_orden(pg, codigo):
        return pg.request.get(f"{URL}/api/ordenes?q={codigo}").json()[0]["id"]

    def e2e17():
        pc = pagina(False)
        taller.entrar(pc, "coordinacion")
        oid = id_orden(pc, "OT-2026-0101")
        pg = pagina()
        pg.goto(f"{URL}/#/orden/{oid}")   # lo que abre el teléfono al escanear el QR
        pg.wait_for_selector("#usuario")    # la tarjeta llega abierta: hay un destino pendiente
        expect(pg.locator("button.abrir-ingreso")).to_have_attribute("aria-expanded", "true")
        pg.fill("#usuario", "lmunoz")
        pg.fill("#clave", PW)
        pg.click("button[type=submit]")
        expect(pg.locator("h1")).to_have_text("OT-2026-0101")
        return f"sin sesión → pantalla de acceso con la tarjeta ya abierta → tras ingresar abre directamente la orden #{oid}"

    def e2e18():
        pg = pagina(False)
        taller.entrar(pg, "coordinacion")
        pg.goto(f"{URL}/#/orden/{id_orden(pg, 'OT-2026-0101')}")
        pg.get_by_role("link", name="Hoja de trabajo").click()
        expect(pg.locator(".hoja h1")).to_contain_text("OT-2026-0101")
        esperar_imagen(pg, pg.locator(".hoja-qr img"))
        etapas = pg.locator(".hoja-tabla.ruta tbody tr").count()
        pg.emulate_media(media="print")
        expect(pg.locator("#barra")).to_be_hidden()
        expect(pg.get_by_role("button", name="Imprimir")).to_be_hidden()
        expect(pg.locator(".hoja-qr img")).to_be_visible()
        return f"hoja con QR cargado y {etapas} etapas con columnas para anotar; al imprimir se ocultan menú y botones"

    def e2e19():
        pg = pagina(False)
        taller.entrar(pg, "coordinacion")
        insignia = pg.locator("#btn-avisos .insignia")
        expect(insignia).to_be_visible(timeout=10000)
        n = insignia.inner_text()
        pg.locator("#btn-avisos").click()
        detenidas = taller.dialogo(pg).locator(".lista-avisos li.aviso-detenida")
        expect(detenidas.first).to_contain_text("Detenida")
        texto = detenidas.first.inner_text().replace("\n", " · ")
        taller.dialogo(pg).get_by_role("button", name="Cerrar").click()
        expect(insignia).to_have_count(0)
        return f"campana con insignia {n}; incluye «{texto}»; al abrirlos la insignia desaparece"

    def e2e31():
        """Formulario progresivo: cada paso se valida, Enter avanza, Atrás conserva y el borrador se recupera."""
        pg = pagina(True)
        taller.entrar(pg, "ventas")
        pg.goto(URL + "/#/nueva"); pg.wait_for_selector("#n-codigo")
        expect(pg.locator(".progreso-texto")).to_have_text("Paso 1 de 5 · Trabajo")
        taller.siguiente(pg)
        expect(pg.locator(".seccion-form[data-paso='1'] .error-campo")).to_contain_text("código")
        expect(pg.locator("#n-codigo")).to_be_focused()
        pg.fill("#n-codigo", "ot-2026-0201"); pg.fill("#n-desc", "Gorros bordados")
        pg.locator("#n-codigo").press("Enter")                           # Enter avanza en vez de enviar
        expect(pg.locator(".seccion-form[data-paso='2'] h2")).to_be_focused()
        pg.locator(".linea-form input").nth(0).fill("Gorro")
        pg.get_by_role("button", name="Atrás").click()
        expect(pg.locator("#n-desc")).to_have_value("Gorros bordados")   # Atrás conserva lo escrito
        pg.wait_for_timeout(600)
        pg.reload(); pg.wait_for_selector("#n-codigo")
        pg.get_by_role("button", name="Continuar").click()               # el borrador se recupera
        expect(pg.locator(".linea-form input").nth(0)).to_have_value("Gorro")
        expect(pg.locator(".progreso-texto")).to_have_text("Paso 1 de 5 · Trabajo")  # vuelve donde quedó
        anchos = []
        for _ in range(4):
            taller.siguiente(pg)
            anchos.append(pg.evaluate("""() => {
              const d = document.documentElement.scrollWidth - document.documentElement.clientWidth;
              if (d <= 0) return d;
              const fuera = [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > document.documentElement.clientWidth + 0.5)
                .slice(0, 4).map(e => e.tagName.toLowerCase() + '.' + [...e.classList].join('.') + '→' + Math.round(e.getBoundingClientRect().right));
              return d + ' (' + fuera.join(', ') + ')';
            }"""))
        expect(pg.locator(".revision")).to_contain_text("Gorro")
        pg.get_by_role("button", name="Registrar orden").click()
        expect(pg.locator("h1")).to_have_text("OT-2026-0201")
        assert all(a == 0 for a in anchos), f"desborde horizontal en algún paso: {anchos}"
        quedan = pg.evaluate("Object.keys(localStorage).filter(k => k.startsWith('kotoduo-borrador-orden-')).length")
        assert quedan == 0, "el borrador quedó guardado después de registrar"
        return "paso 1 sin código: error y foco en el campo; Enter avanzó; Atrás conservó; borrador recuperado tras recargar; registrada sin desbordes; borrador borrado"

    def e2e32():
        """Incidencia por WhatsApp (simulador): aviso con quién, producto y hora; el botón pide el comentario."""
        pc = pagina(False)
        taller.entrar(pc, "coordinacion")
        pc.locator("#btn-avisos").click()
        pc.fill("#wsp-telefono", "+56 9 1111 0001"); pc.check("#wsp-acepto")
        pc.get_by_role("button", name="Recibir avisos por WhatsApp").click()
        expect(pc.locator(".ajustes-whatsapp")).to_contain_text("+56911110001")
        pc.keyboard.press("Escape")
        po = pagina(True)
        taller.entrar(po, "dlagos")
        tarjeta = po.locator("article.trabajo", has_text="Imprimir en gran formato")
        tarjeta.get_by_role("button", name="Reanudar etapa").click()
        expect(taller.aviso(po)).to_have_text("Etapa reanudada")
        tarjeta.get_by_role("button", name="Reportar problema").click()
        po.select_option("#dlg-cat", "maquina"); po.fill("#dlg-texto", "El plotter no toma la lona")
        taller.dialogo(po).get_by_role("button", name="Detener").click()
        expect(taller.aviso(po)).to_contain_text("Etapa detenida")
        pa = pagina(False)
        taller.entrar(pa, "admin")
        chat = pa.locator(".chat", has_text="+56911110001")
        pa.goto(URL + "/#/whatsapp-simulador"); pa.wait_for_selector("#vista h1")
        for _ in range(30):                                              # el despachador envía cada 5 s
            if chat.count() and "El plotter no toma la lona" in chat.inner_text():
                break
            pa.wait_for_timeout(1000)
            # «Actualizar» vuelve a pedir las conversaciones (Firefox no redibuja con goto al mismo hash).
            pa.locator("#vista").get_by_role("button", name="Actualizar").click(); pa.wait_for_selector("#vista h1")
        mensaje = chat.locator(".globo.de-kotoduo").last
        expect(mensaje).to_contain_text("Reportó: Diego Lagos, a las")
        expect(mensaje).to_contain_text("Producto:")
        texto = mensaje.locator("p").inner_text()
        mensaje.get_by_role("button", name="Marcar resuelta").click()
        expect(chat.locator(".globo.de-kotoduo").last).to_contain_text("Escribe en un mensaje cómo se resolvió")
        chat.locator("input").fill("Se cambió el rodillo de arrastre")
        chat.get_by_role("button", name="Enviar").click()
        expect(pa.locator(".chat", has_text="+56911110001").locator(".globo.de-kotoduo").last).to_contain_text("quedó resuelta")
        po.reload()
        tarjeta = po.locator("article.trabajo", has_text="Imprimir en gran formato")
        expect(tarjeta.locator(".resolucion")).to_contain_text("Se cambió el rodillo de arrastre")
        tarjeta.locator("a.enlace-notas", has_text="incidencia").click()
        expect(po.locator("#tab-incidencias")).to_have_attribute("aria-selected", "true")
        expect(po.locator("#panel-incidencias")).to_contain_text("El plotter no toma la lona")
        expect(po.locator("#panel-incidencias")).to_contain_text("Resuelta por")
        pc.reload(); pc.locator("#btn-avisos").click()
        expect(taller.dialogo(pc).locator(".lista-avisos li.aviso-detenida", has_text="plotter")).to_have_count(0)
        taller.dialogo(pc).get_by_role("button", name="Cerrar").click()
        return f"aviso «{texto[:90]}…»; el botón pidió el comentario; la respuesta la resolvió; dlagos ve el comentario; fuera de la campana"

    def e2e20():
        pg = pagina(False)
        taller.entrar(pg, "ventas")
        plantilla = pg.request.get(URL + "/api/ordenes/plantilla.csv").body()
        pg.goto(URL + "/#/nueva")
        pg.get_by_role("button", name="Importar planilla").click()
        pg.set_input_files("#imp-archivo", files=[{"name": "ordenes.csv", "mimeType": "text/csv", "buffer": plantilla}])
        expect(taller.dialogo(pg).locator(".resultado-importacion")).to_contain_text("2 órdenes listas para importar")
        filas = taller.dialogo(pg).locator(".resultado-importacion tbody tr").count()
        taller.dialogo(pg).get_by_role("button", name="Importar 2 órdenes").click()
        expect(taller.aviso(pg)).to_contain_text("2 órdenes importadas")
        pg.wait_for_url("**/#/tablero")
        pg.wait_for_selector(".tabla tbody tr")
        pg.fill("#f-q", "OT-2026-050"); pg.wait_for_timeout(600)
        expect(pg.locator("#vista .tabla tbody tr")).to_have_count(2)
        return f"revisión previa con {filas} órdenes y 0 errores; importadas y visibles en el tablero"

    def e2e21():
        pg = pagina(False)
        taller.entrar(pg, "admin")
        pg.goto(URL + "/#/admin")
        pg.get_by_role("button", name="Nuevo tipo").click()
        d = taller.dialogo(pg)
        pg.fill("#tt-codigo", "SERIGRAFIA")
        pg.fill("#tt-nombre", "Serigrafía textil")
        d.locator(".editor-ruta li").nth(0).get_by_role("textbox", name="Actividad").fill("Revelar y estampar")
        d.get_by_role("button", name="Agregar etapa").click()
        segunda = d.locator(".editor-ruta li").nth(1)
        segunda.get_by_role("textbox", name="Actividad").fill("Revisar y doblar")
        segunda.get_by_role("combobox", name="Área").select_option(label="Terminaciones")
        segunda.get_by_role("combobox", name="Empieza").select_option("paralelo")
        d.get_by_role("button", name="Guardar").click()
        expect(taller.aviso(pg)).to_contain_text("Tipo de trabajo creado")
        tipo = pg.locator(".lista-tipos > li", has_text="Serigrafía textil")
        expect(tipo).to_contain_text("Terminaciones · en paralelo")
        return "admin creó «Serigrafía textil» con 2 etapas, la segunda en paralelo; aparece en la lista de tipos"

    def e2e22():
        pg = pagina(False)
        taller.entrar(pg, "coordinacion")
        pg.goto(f"{URL}/#/orden/{id_orden(pg, 'OT-2026-0501')}")
        expect(pg.locator(".ruta li.actual")).to_have_count(1)
        pg.get_by_role("button", name="Editar ruta").click()
        segunda = pg.locator(".ruta li").nth(1)
        actividad = segunda.locator("b").first.inner_text()
        segunda.get_by_role("button", name=f'Editar "{actividad}"').click()
        pg.select_option("#et-forma", "paralelo")
        taller.dialogo(pg).get_by_role("button", name="Guardar").click()
        pg.get_by_role("button", name="Listo").click()
        expect(pg.locator(".ruta li.actual")).to_have_count(2)
        expect(pg.locator(".ruta li").nth(1)).to_contain_text("En paralelo con la anterior")
        return f"«{actividad}» pasa a ir en paralelo: 2 etapas disponibles para iniciar a la vez"

    def e2e23():
        pg = pagina(False)
        taller.entrar(pg, "coordinacion")
        pg.locator("#nav a", has_text="Indicadores").click()
        with pg.expect_download() as descarga:
            pg.get_by_role("link", name="Descargar planilla").click()
        contenido = Path(descarga.value.path()).read_bytes()
        texto = contenido.decode("utf-8-sig")
        fila = next(l for l in texto.splitlines() if l.startswith("Resumen;Entregas a tiempo;%;"))
        assert contenido.startswith(b"\xef\xbb\xbf"), "falta la marca UTF-8 que Excel necesita"
        return f"{descarga.value.suggested_filename}: {len(texto.splitlines())} filas; «{fila}»"

    def e2e24():
        pg = pagina()
        taller.entrar(pg, "lmunoz")
        alcance = pg.evaluate("navigator.serviceWorker.ready.then(r => r.scope)")
        pg.reload(); pg.wait_for_selector("article.trabajo")   # la segunda carga queda en la caché del worker
        pg.context.set_offline(True)
        pg.evaluate("window.dispatchEvent(new Event('offline'))")
        expect(pg.locator("#sin-red")).to_be_visible()
        recarga = NAVEGADOR != "webkit"   # el WebKit de Playwright no permite recargar con la red cortada
        if recarga:
            pg.reload()
            pg.wait_for_selector("#vista")
            expect(pg.locator("#sin-red")).to_be_visible()
        pg.context.set_offline(False)
        pg.evaluate("window.dispatchEvent(new Event('online'))")
        expect(pg.locator("#sin-red")).to_be_hidden()
        abre = "la app abre igual y avisa" if recarga else "avisa (recarga sin red no disponible en WebKit de Playwright)"
        return f"service worker activo (alcance {alcance}); sin red {abre}; al volver la red el aviso se quita"

    def e2e25():
        pg = pagina(False)
        taller.entrar(pg, "diseno")
        pg.goto(f"{URL}/#/diseno"); pg.wait_for_selector(".piezas")
        pg.locator(".encabezado").get_by_role("button", name="Subir diseño").click()
        opcion = pg.locator("#dz-orden option", has_text="OT-2026-0106")
        pg.select_option("#dz-orden", value=opcion.get_attribute("value"))
        pg.set_input_files("#dz-archivo", str(RAIZ / "app" / "demo" / "letrero_cafe.png"))
        expect(taller.dialogo(pg).locator(".zona-archivo.con-archivo")).to_contain_text("letrero_cafe.png")
        esperar_imagen(pg, taller.dialogo(pg).locator(".zona-previa img"))
        pg.fill("#dz-desc", "Pendón roller 85 × 200 cm, versión 1")
        taller.dialogo(pg).get_by_role("button", name="Subir").click()
        expect(taller.aviso(pg)).to_contain_text("Diseño subido", timeout=30000)   # WebKit en GitHub tarda en subir el archivo
        tarjeta = pg.locator("article.pieza-diseno", has_text="OT-2026-0106")
        expect(tarjeta).to_contain_text("Por revisar")
        esperar_imagen(pg, tarjeta.locator(".lienzo img"))
        expect(tarjeta.get_by_role("button", name="Agregar imagen")).to_be_visible()
        return "desde el encabezado de la mesa: orden elegida, imagen con vista previa; la versión queda por revisar con su imagen"

    def e2e26():
        pg = pagina(False)
        taller.entrar(pg, "ventas")
        pg.fill("#f-q", "OT-2026-0101"); pg.wait_for_timeout(600)
        pg.locator(".tabla tbody tr").first.click()
        pg.get_by_role("tab", name="Materiales y productos").click()
        bloque = pg.locator(".b-materiales")
        expect(bloque).to_contain_text("los materiales los ajusta coordinación")
        expect(bloque.get_by_role("checkbox")).to_have_count(0)
        expect(bloque.get_by_role("button", name="Agregar material")).to_have_count(0)
        expect(bloque.locator("button[aria-label^='Quitar']")).to_have_count(0)
        n = bloque.locator("ul.materiales li").count()
        return f"orden en producción: ventas ve {n} materiales sin casillas, sin agregar ni quitar, y el aviso de que los ajusta coordinación"

    def contexto_acc(movil, ancho=None, tema="light"):
        # bypass_csp solo en la prueba: axe se inyecta como script; la CSP de la app no cambia.
        tam = {"width": ancho or (390 if movil else 1366), "height": 844 if movil else 900}
        ctx = nav.new_context(bypass_csp=True, reduced_motion="reduce", locale="es-CL", viewport=tam, color_scheme=tema,
                              is_mobile=movil and NAVEGADOR != "firefox", has_touch=movil)
        pg = ctx.new_page()
        # Firefox (Playwright 1.52) no aplica el color_scheme del contexto, y emulate_media solo surte efecto
        # después de cargar un documento: se abre /api/salud y se emula ahí, antes de ir a la app.
        if tema != "light":
            pg.goto(URL + "/api/salud"); pg.emulate_media(color_scheme=tema)
        paginas.append(pg)
        pg.on("pageerror", lambda e: errores_js.append(str(e)))
        return pg

    def abrir(pg, ruta):
        pg.goto(URL + "/" + ruta)
        pg.wait_for_selector("#vista > :not(.esqueleto)")
        pg.wait_for_timeout(1200)   # imágenes y gráficos

    def acc01():
        revisadas, problemas = 0, []
        for movil in (False, True):
            for usuario, rutas in VISTAS_ACC.items():
                pg = contexto_acc(movil)
                if usuario:
                    taller.entrar(pg, usuario)
                for ruta in rutas:
                    abrir(pg, ruta)
                    pg.add_script_tag(content=AXE)
                    for estado in (("", "tarjeta abierta") if ruta == "#/acceso" else ("",)):
                        if estado:
                            taller.abrir_ingreso(pg)
                        r = pg.evaluate("t => axe.run(document, {runOnly: {type: 'tag', values: t}})", WCAG)
                        revisadas += 1
                        problemas += [f"{'teléfono' if movil else 'escritorio'} {ruta} {estado}: {v['id']} ({v['impact']}, {len(v['nodes'])})"
                                      for v in r["violations"]]
                pg.context.close()
        assert not problemas, "; ".join(problemas[:6])
        return f"{revisadas} pantallas (6 perfiles, escritorio y teléfono) sin incumplimientos WCAG 2.2 A/AA según axe-core 4.14.1"

    def acc02():
        pg = contexto_acc(False)
        abrir(pg, "#/acceso")
        pg.evaluate("document.activeElement.blur()")
        pg.keyboard.press("Tab")
        expect(pg.locator(".saltar")).to_be_focused()
        pg.keyboard.press("Enter")                                  # saltar al contenido: el titular
        pg.keyboard.press("Tab")
        expect(pg.locator("button.abrir-ingreso")).to_be_focused()  # lo siguiente es «Iniciar sesión»
        pg.keyboard.press("Enter")
        expect(pg.locator("#usuario")).to_be_focused()              # la tarjeta se abre con el foco en Usuario
        pg.keyboard.press("Escape")
        expect(pg.locator("button.abrir-ingreso")).to_be_focused()  # Esc la cierra y devuelve el foco
        expect(pg.locator(".ingreso-capa")).to_be_hidden(timeout=15000)   # el cierre anima ~1,5 s; WebKit en GitHub va lento
        pg.keyboard.press("Enter")
        expect(pg.locator("#usuario")).to_be_focused()
        pg.keyboard.type("coordinacion"); pg.keyboard.press("Tab"); pg.keyboard.type(PW); pg.keyboard.press("Enter")
        expect(pg.locator("#vista h1")).to_be_focused()            # 2.4.3: el foco llega al título de la vista
        expect(pg).to_have_title("Tablero de producción · Kotoduo")   # 2.4.2
        pg.locator(".saltar").focus(); pg.keyboard.press("Enter")
        expect(pg.locator("#vista h1")).to_be_focused()            # 2.4.1
        pg.locator(".tabla tbody a.codigo").first.focus(); pg.keyboard.press("Enter")
        pg.wait_for_url("**/#/orden/*")
        expect(pg.locator("#vista h1")).to_be_focused()
        titulo = pg.title()
        tab = pg.locator("[role=tab][aria-selected=true]")
        tab.focus(); pg.keyboard.press("End")
        expect(pg.locator("[role=tab]").last).to_be_focused()
        expect(pg.locator("[role=tab]").last).to_have_attribute("aria-selected", "true")
        pg.locator("#btn-cuenta").focus(); pg.keyboard.press("Enter")
        expect(taller.dialogo(pg)).to_have_attribute("open", "")
        pg.keyboard.press("Escape")
        expect(pg.locator("#btn-cuenta")).to_be_focused()           # el foco vuelve a quien abrió el diálogo
        return (f"saltar al contenido es el primer Tab; «Iniciar sesión» con Enter abre la tarjeta y Esc la cierra; ingreso con teclado; foco al título y pestaña «{titulo}»; "
                "orden abierta con Enter; pestañas con Fin; diálogo cerrado con Esc devuelve el foco")

    def acc03():
        pg = contexto_acc(True, ancho=320)
        taller.entrar(pg, "coordinacion")
        datos = []
        for ruta in ("#/tablero", "#/orden/1", "#/indicadores", "#/nueva"):
            abrir(pg, ruta)
            m = pg.evaluate("""() => {
              const chicos = [...document.querySelectorAll('#vista a[href], #vista button, #vista input, #vista select, #barra a, #barra button')]
                .filter(e => { const r = e.getBoundingClientRect(); return r.width && r.height && !e.closest('p')
                  && (r.height < 23.5 || r.width < 23.5) && !(e.type === 'checkbox' && r.width >= 20); })
                .map(e => e.tagName.toLowerCase() + '.' + [...e.classList].join('.'));
              return { desborde: document.documentElement.scrollWidth - document.documentElement.clientWidth, chicos };
            }""")
            assert m["desborde"] <= 0, f"{ruta}: desborde horizontal de {m['desborde']} px a 320 px"
            assert not m["chicos"], f"{ruta}: controles bajo 24 px: {m['chicos'][:4]}"
            datos.append(ruta)
        pg.context.close()
        # 2.2.2: la animación del ingreso se puede pausar y la elección se recuerda.
        pg = nav.new_context(locale="es-CL").new_page(); paginas.append(pg)
        abrir(pg, "#/acceso")
        boton = pg.get_by_role("button", name="Pausar animación")
        boton.click()
        expect(pg.get_by_role("button", name="Reanudar animación")).to_have_attribute("aria-pressed", "true")
        estado = pg.evaluate("getComputedStyle(document.querySelector('.cinta-pista')).animationPlayState")
        # La K de fondo está trazada y su chispa también queda en pausa; la ruta de proceso no avanza.
        k = pg.evaluate("""() => { const p = document.querySelector('.marca-k .letra'), c = document.querySelector('.marca-k .chispa');
            return { largo: p ? p.getTotalLength() : 0, ancho: document.querySelector('.marca-k').getBoundingClientRect().width,
                     chispa: getComputedStyle(c).animationPlayState }; }""")
        assert k["largo"] > 100 and k["ancho"] > 300 and k["chispa"] == "paused", f"K del ingreso: {k}"
        antes = pg.locator(".rp-estado p").inner_text()
        pg.wait_for_timeout(1500)
        assert pg.locator(".rp-estado p").inner_text() == antes, "la ruta de proceso siguió avanzando en pausa"
        pg.reload(); pg.wait_for_selector("button.abrir-ingreso")
        recordado = pg.evaluate("document.documentElement.classList.contains('quieto')")
        assert estado == "paused" and recordado, (estado, recordado)
        pg.context.close()
        return (f"a 320 px sin desplazamiento horizontal ni controles bajo 24 px en {len(datos)} pantallas; "
                "animación del ingreso pausada y la elección recordada al volver")

    def e2e27():
        # El sistema está en modo claro; la persona elige el oscuro y su elección manda.
        ctx = nav.new_context(locale="es-CL", color_scheme="light", viewport={"width": 1366, "height": 900})
        pg = ctx.new_page(); paginas.append(pg)
        pg.on("pageerror", lambda e: errores_js.append(str(e)))
        pg.goto(URL + "/#/acceso"); pg.wait_for_selector("button.abrir-ingreso")
        tema = lambda: pg.evaluate("document.documentElement.dataset.tema")
        assert tema() == "claro", f"sin elección debería seguir al sistema (claro), está en {tema()}"
        boton = pg.locator(".ingreso").get_by_role("button", name="Modo oscuro")
        expect(boton).to_have_attribute("aria-pressed", "false")
        boton.click()
        expect(boton).to_have_attribute("aria-pressed", "true")
        assert tema() == "oscuro"
        pg.reload(); pg.wait_for_selector("button.abrir-ingreso")
        pg.emulate_media(color_scheme="dark"); pg.emulate_media(color_scheme="light")
        assert tema() == "oscuro", "la elección guardada debe mandar sobre el sistema"
        fondo = pg.evaluate("getComputedStyle(document.querySelector('.ingreso-fondo')).backgroundColor")
        taller.entrar(pg, "coordinacion")
        expect(pg.locator("#reloj-barra").get_by_role("button", name="Modo oscuro")).to_have_attribute("aria-pressed", "true")
        superficie = pg.evaluate("getComputedStyle(document.body).backgroundColor")
        pg.locator("#btn-cuenta").click()
        taller.dialogo(pg).get_by_role("button", name="Como el sistema").click()
        assert tema() == "claro" and pg.evaluate("localStorage.getItem('kotoduo-tema')") is None
        expect(pg.locator("#reloj-barra").get_by_role("button", name="Modo oscuro")).to_have_attribute("aria-pressed", "false")
        pg.keyboard.press("Escape")
        ctx.close()
        return (f"sistema claro → botón «Modo oscuro» → oscuro también tras recargar y aunque el sistema cambie (fondo {fondo}); "
                f"la app con sesión lo respeta (fondo {superficie}); «Como el sistema» en Mi cuenta vuelve a claro")

    def e2e28():
        from zoneinfo import ZoneInfo
        def horas():
            ahora = datetime.datetime.now(ZoneInfo("America/Santiago"))
            return {(ahora - datetime.timedelta(minutes=m)).strftime("%H:%M") for m in (0, 1)}
        vistos = []
        for movil in (False, True):
            ctx = nav.new_context(locale="es-CL", timezone_id="America/Santiago", is_mobile=movil and NAVEGADOR != "firefox", has_touch=movil,
                                  viewport={"width": 390, "height": 844} if movil else {"width": 1366, "height": 900})
            pg = ctx.new_page(); paginas.append(pg)
            pg.on("pageerror", lambda e: errores_js.append(str(e)))
            pg.goto(URL + "/#/acceso"); pg.wait_for_selector("button.abrir-ingreso")
            hora = pg.locator(".en-linea time").inner_text()
            assert hora in horas(), f"ingreso: {hora} no es la hora de Temuco {horas()}"
            assert pg.locator("#reloj-publico").is_hidden()
            pg.goto(URL + "/#/privacidad"); pg.wait_for_selector(".privacidad")
            expect(pg.locator("#reloj-publico time")).to_be_visible()
            expect(pg.locator("#reloj-publico").get_by_role("button", name="Modo oscuro")).to_be_visible()
            taller.entrar(pg, "coordinacion")
            expect(pg.locator("#reloj-barra time")).to_be_visible()
            assert pg.locator("#reloj-publico").is_hidden()
            hora = pg.locator("#reloj-barra .reloj-hora").inner_text()
            assert hora in horas(), f"barra: {hora} no es la hora de Temuco {horas()}"
            pg.goto(URL + "/#/orden/1"); pg.wait_for_selector(".ruta")
            expect(pg.locator("#reloj-barra time")).to_be_visible()
            pg.emulate_media(media="print")
            expect(pg.locator("#reloj-barra")).to_be_hidden()
            vistos.append(f"{'teléfono' if movil else 'escritorio'} {hora}")
            ctx.close()
        return "hora de Temuco en el ingreso, la privacidad sin sesión, la barra del tablero y la orden; oculta al imprimir (" + ", ".join(vistos) + ")"

    def e2e30():
        # Volver a tener red llama a render(): antes redibujaba el ingreso, cerraba la tarjeta y borraba lo escrito.
        pg = pagina()
        pg.goto(URL + "/#/acceso")
        taller.abrir_ingreso(pg)
        pg.fill("#usuario", "lmunoz")
        # Firefox no emite offline/online al cortar la red emulada: se emiten a mano, como en CP-E2E-24.
        pg.context.set_offline(True)
        pg.evaluate("window.dispatchEvent(new Event('offline'))")
        pg.wait_for_timeout(300)
        pg.context.set_offline(False)
        pg.evaluate("window.dispatchEvent(new Event('online'))")
        expect(taller.aviso(pg)).to_contain_text("Conexión recuperada")
        pg.wait_for_timeout(1000)
        expect(pg.locator(".ingreso.abierto")).to_have_count(1)
        expect(pg.locator("#usuario")).to_have_value("lmunoz")
        return "sin red y de vuelta: la tarjeta sigue abierta y «Usuario» conserva «lmunoz»"

    def e2e29():
        vistos = []
        for movil in (False, True):
            ctx = nav.new_context(locale="es-CL", is_mobile=movil and NAVEGADOR != "firefox", has_touch=movil,
                                  viewport={"width": 390, "height": 844} if movil else {"width": 1366, "height": 900})
            pg = ctx.new_page(); paginas.append(pg)
            pg.on("pageerror", lambda e: errores_js.append(str(e)))
            pg.goto(URL + "/#/acceso")
            expect(pg.get_by_role("button", name="Iniciar sesión")).to_have_attribute("aria-expanded", "false")
            boton = pg.locator("button.abrir-ingreso")   # con la tarjeta abierta queda inerte: fuera del árbol accesible
            expect(pg.locator(".ingreso h1")).to_contain_text("Cada trabajo")
            expect(pg.locator("#acceso-tarjeta")).to_be_hidden()
            expect(pg).to_have_title("Ingreso al taller · Kotoduo")
            boton.click()
            # A medio camino la K está sola en el centro de la pantalla (antes de abrirse en la tarjeta).
            # Se congela la línea de tiempo del despliegue en 1,05 s (la K ya llegó y el rombo aún no se abre).
            k = pg.evaluate("""() => { const an = document.getAnimations().filter(a => !(a instanceof CSSAnimation) && !(a instanceof CSSTransition));
                an.forEach(a => { a.pause(); a.currentTime = 1050; });
                const r = document.querySelector('.marca-k .rombo').getBoundingClientRect();
                const d = [r.left + r.width / 2 - document.documentElement.clientWidth / 2, r.top + r.height / 2 - innerHeight / 2];
                an.forEach(a => a.play()); return d; }""")
            pg.wait_for_selector(".ingreso.abierto")
            expect(pg.locator("#usuario")).to_be_focused()
            dialogo = pg.get_by_role("dialog", name="Ingreso al taller")
            expect(dialogo).to_be_visible()
            t = pg.evaluate("""() => { const r = document.getElementById('acceso-tarjeta').getBoundingClientRect();
                return [r.left + r.width / 2 - document.documentElement.clientWidth / 2, r.top + r.height / 2 - innerHeight / 2]; }""")
            assert pg.evaluate("document.querySelector('.ingreso-cuerpo').inert"), "el escenario debería quedar inerte con la tarjeta abierta"
            assert max(map(abs, k)) <= 2, f"la K no llegó al centro: desvío {k}"
            assert max(map(abs, t)) <= 2, f"la tarjeta no quedó centrada: desvío {t}"
            expect(boton).to_have_attribute("aria-expanded", "true")
            pg.keyboard.press("Escape")
            expect(pg.locator(".ingreso-capa")).to_be_hidden(timeout=15000)
            expect(boton).to_be_focused()
            expect(boton).to_have_attribute("aria-expanded", "false")
            vistos.append(f"{'teléfono' if movil else 'escritorio'}: K al centro (desvío {max(map(abs, k)):.0f} px) y tarjeta centrada ({max(map(abs, t)):.0f} px)")
            ctx.close()
        return ("«Iniciar sesión» despliega el diálogo «Ingreso al taller» con el foco en Usuario y el escenario inerte; "
                "Esc lo cierra y devuelve el foco; " + "; ".join(vistos))

    def acc05():
        revisadas, problemas = 0, []
        rutas = {None: ["#/acceso", "#/privacidad"], "coordinacion": ["#/tablero", "#/indicadores", "#/orden/1"], "lmunoz": ["#/mi-trabajo"]}
        for movil in (False, True):
            for usuario, lista in rutas.items():
                pg = contexto_acc(movil, tema="dark")
                if usuario:
                    taller.entrar(pg, usuario)
                for ruta in lista:
                    abrir(pg, ruta)
                    assert pg.evaluate("document.documentElement.dataset.tema") == "oscuro", f"{ruta}: la página no tomó el modo oscuro"
                    pg.add_script_tag(content=AXE)
                    for estado in (("", "tarjeta abierta") if ruta == "#/acceso" else ("",)):
                        if estado:
                            taller.abrir_ingreso(pg)
                        r = pg.evaluate("t => axe.run(document, {runOnly: {type: 'tag', values: t}})", WCAG)
                        revisadas += 1
                        problemas += [f"{'teléfono' if movil else 'escritorio'} {ruta} {estado}: {v['id']} ({v['impact']}, {len(v['nodes'])})"
                                      for v in r["violations"]]
                pg.context.close()
        assert not problemas, "; ".join(problemas[:6])
        return f"{revisadas} pantallas en modo oscuro (escritorio y teléfono) sin incumplimientos WCAG 2.2 A/AA según axe-core 4.14.1"

    paso("CP-E2E-01", "Ingreso con contraseña incorrecta", "Mensaje genérico, sin ingresar", e2e01)
    paso("CP-E2E-10", "Operario registra unidades buenas y merma", "Avance actualizado; merma exige explicación", e2e10)
    paso("CP-E2E-13", "Operario ve la imagen del diseño en su tarjeta", "Miniatura cargada y ampliable", e2e13)
    paso("CP-E2E-14", "Operario ve el diseño aplicado al producto en 3D", "Modelo cargado, arte aplicado y color de tela cambiable", e2e14)
    paso("CP-E2E-02", "Operario completa su etapa desde el teléfono", "Aviso con la siguiente actividad", e2e02)
    paso("CP-E2E-03", "Operario reanuda y detiene con motivo", "Motivo obligatorio y visible", e2e03)
    paso("CP-E2E-11", "Operaria toma trabajo sin responsable de su área", "La etapa pasa a su nombre", e2e11)
    paso("CP-E2E-04", "Etapa bloqueada por diseño pendiente", "Botón Iniciar deshabilitado", e2e04)
    paso("CP-E2E-05", "Diseño aprueba, se recibe el material y producción se desbloquea", "El operario puede iniciar", e2e05)
    paso("CP-E2E-06", "Ventas registra una orden con el formulario", "Orden con ruta de 4 etapas", e2e06)
    paso("CP-E2E-31", "Nueva orden paso a paso, con borrador", "Cada paso se valida; Enter avanza; el borrador se recupera", e2e31)
    paso("CP-E2E-07", "Coordinación filtra detenidas y ve el historial", "1 orden; motivo en historial", e2e07)
    paso("CP-E2E-08", "Navegación a sección no permitida", "Mensaje de permiso", e2e08)
    paso("CP-E2E-09", "Cada indicador del tablero filtra lo que cuenta", "N.º del indicador = filas mostradas", e2e09)
    paso("CP-E2E-12", "Coordinación registra la entrega de una orden lista", "Orden entregada con fecha y autor", e2e12)
    paso("CP-E2E-15", "Coordinación revisa los indicadores del taller", "Cifras, 4 gráficos con detalle y tabla equivalente", e2e15)
    paso("CP-E2E-16", "Aviso de privacidad y exportación de datos personales", "Aviso público; archivo JSON sin contraseña", e2e16)
    paso("CP-E2E-17", "El QR de la hoja lleva a la orden, aun sin sesión abierta", "Tras ingresar se abre la orden escaneada", e2e17)
    paso("CP-E2E-18", "Hoja de trabajo imprimible con código QR", "QR cargado; al imprimir solo queda la hoja", e2e18)
    paso("CP-E2E-19", "Avisos de coordinación", "Campana con insignia; detenciones con su causa", e2e19)
    paso("CP-E2E-32", "Incidencia avisada por WhatsApp y resuelta con un comentario", "Aviso con quién, producto y hora; el botón pide el comentario y la respuesta la resuelve", e2e32)
    paso("CP-E2E-20", "Ventas importa órdenes desde la planilla", "Revisión previa sin errores; órdenes en el tablero", e2e20)
    paso("CP-E2E-21", "Administración crea un tipo de trabajo con etapa en paralelo", "Tipo creado con su ruta modelo", e2e21)
    paso("CP-E2E-22", "Coordinación pone una etapa en paralelo", "Dos etapas disponibles a la vez", e2e22)
    paso("CP-E2E-23", "Coordinación descarga los indicadores para Excel", "CSV con BOM y las cifras de la vista", e2e23)
    paso("CP-E2E-24", "La app abre sin conexión y lo avisa", "Service worker activo; aviso de sin conexión", e2e24)
    paso("CP-E2E-25", "Diseño sube una versión con su imagen desde la mesa", "Orden elegida; versión por revisar con su imagen", e2e25)
    paso("CP-E2E-27", "La persona elige el modo oscuro y su elección manda sobre el sistema", "Se recuerda al recargar; «Como el sistema» lo devuelve", e2e27)
    paso("CP-E2E-28", "Reloj del taller visible en todas las pantallas", "Hora de Temuco en ingreso, páginas públicas y barra; oculto al imprimir", e2e28)
    paso("CP-E2E-29", "«Iniciar sesión» despliega la tarjeta de ingreso", "La K va al centro y se abre en la tarjeta centrada; foco en Usuario; Esc la cierra", e2e29)
    paso("CP-E2E-30", "Lo escrito en el ingreso se mantiene al volver la conexión", "La tarjeta sigue abierta con lo escrito", e2e30)
    paso("CP-E2E-26", "Ventas consulta los materiales de una orden en producción", "Solo lectura; aviso de que los ajusta coordinación", e2e26)
    paso("CP-ACC-01", "Revisión automática WCAG 2.2 AA de cada pantalla y perfil", "axe-core sin incumplimientos A/AA en escritorio y teléfono", acc01)
    paso("CP-ACC-05", "Revisión WCAG 2.2 AA en modo oscuro", "axe-core sin incumplimientos A/AA en las pantallas clave", acc05)
    paso("CP-ACC-02", "Recorrido completo solo con teclado", "Saltar al contenido, foco al título, Enter abre, Esc devuelve el foco", acc02)
    paso("CP-ACC-03", "Pantalla de 320 px, tamaño de los controles y pausa de la animación", "Sin desborde; controles ≥ 24 px; animación detenible", acc03)
    nav.close()

(RAIZ / "evidencia").mkdir(exist_ok=True)
(RAIZ / "evidencia" / ("e2e.json" if NAVEGADOR == "chromium" else f"e2e-{NAVEGADOR}.json")).write_text(json.dumps({
    "ejecutado_en": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    "navegador": f"{NOMBRES[NAVEGADOR]} (Playwright {version('playwright')}); viewport móvil 390x844 y escritorio 1366x900",
    "errores_javascript": errores_js, "pasos": pasos}, ensure_ascii=False, indent=2), encoding="utf-8")
fallidas = sum(x["resultado"] != "APROBADA" for x in pasos)
print(f"\n{len(pasos) - fallidas}/{len(pasos)} pasos aprobados; errores JS: {len(errores_js)}")
sys.exit(1 if fallidas or errores_js else 0)

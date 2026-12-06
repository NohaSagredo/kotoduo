"""Versión 1.2: hoja de trabajo con QR, imágenes sin metadatos y copia para el taller, rutas en
paralelo y traspaso parcial, rutas modelo editables, importación desde planilla, avisos, descarga
de indicadores, bloqueo de acceso por equipo y app instalable."""

from io import BytesIO
import struct
import zlib

from fastapi.testclient import TestClient
from PIL import ExifTags, Image
import psycopg
import pytest
import segno

from app import VERSION

from .conftest import PASSWORD_DEMO


def _areas(s):
    return {a["codigo"]: a["id"] for a in s.get("/api/areas").json()}


def _orden(s, codigo, etapas, *, diseno=False):
    """etapas: [(código de área, forma)] con forma "" | "paralelo" | "traspaso"."""
    r = s.post("/api/ordenes", json={"codigo": codigo, "descripcion": "Prueba " + codigo, "requiere_diseno": diseno,
                                     "lineas": [{"producto": "Delantal", "cantidad": 10}]})
    assert r.status_code == 201, r.text
    oid, areas = r.json()["id"], _areas(s)
    for i, (area, forma) in enumerate(etapas):
        r = s.post(f"/api/ordenes/{oid}/etapas", json={"actividad": f"Paso {i + 1}", "area_id": areas[area],
                                                     "en_paralelo": forma == "paralelo",
                                                     "traspaso_parcial": forma == "traspaso"})
        assert r.status_code == 201, r.text
    return s.get(f"/api/ordenes/{oid}").json()


def _mover(s, etapa_id, estado, **extra):
    return s.post(f"/api/etapas/{etapa_id}/transicion", json={"estado": estado, **extra})


# ---------------------------------------------------------------- imágenes de diseño

def _jpeg_con_gps(ancho=2400, alto=1000) -> bytes:
    img = Image.new("RGB", (ancho, alto), (24, 72, 125))
    exif = Image.Exif()
    exif[ExifTags.Base.Make] = "Telefono de prueba"
    exif[ExifTags.Base.Orientation] = 6  # girada 90°: el teléfono la tomó en vertical
    exif[ExifTags.IFD.GPSInfo] = {ExifTags.GPS.GPSLatitudeRef: "S", ExifTags.GPS.GPSLatitude: (38.0, 44.0, 9.0)}
    salida = BytesIO()
    img.save(salida, "JPEG", exif=exif, quality=90)
    return salida.getvalue()


def test_imagen_sin_metadatos_y_copia_para_el_taller(sesiones, evidencia):
    """CP-MEJ-01 · Las imágenes se guardan sin metadatos y el taller recibe una copia reducida
    Datos: ventas sube a IMG-01 un JPEG de 2400×1000 con EXIF (marca del teléfono, ubicación GPS y orientación 90°); lo descargan ventas y lmunoz (operación).
    Esperado: sin EXIF ni GPS en lo guardado; orientación aplicada (1000×2400); ventas recibe el original y operación una copia de 1200 px de alto."""
    v, op = sesiones("ventas"), sesiones("lmunoz")
    o = _orden(sesiones("coordinacion"), "IMG-01", [("CON", "")], diseno=True)
    d = v.post(f"/api/ordenes/{o['id']}/disenos", json={"descripcion": "Foto del logo"}).json()
    original = _jpeg_con_gps()
    assert b"Exif" in original
    r = v.post(f"/api/disenos/{d['id']}/archivos", params={"nombre": "foto.jpg"}, content=original,
               headers={"Content-Type": "image/jpeg"})
    assert r.status_code == 201, r.text
    assert r.json()["copia_taller"] is True
    completo = v.get(f"/api/archivos/{r.json()['id']}").content
    taller = op.get(f"/api/archivos/{r.json()['id']}").content
    img_completo, img_taller = Image.open(BytesIO(completo)), Image.open(BytesIO(taller))
    assert b"Exif" not in completo and b"Exif" not in taller
    assert not img_completo.getexif() and not img_taller.getexif()
    assert img_completo.size == (1000, 2400) and img_taller.size == (500, 1200)
    evidencia["obtenido"] = (f"subida {len(original)} B con EXIF → guardada {len(completo)} B sin EXIF/GPS, "
                             f"{img_completo.size[0]}×{img_completo.size[1]}; operación recibe {img_taller.size[0]}×{img_taller.size[1]}")


def _png_gigante(ancho=9000, alto=9000) -> bytes:
    """Solo la cabecera de un PNG enorme: pocos bytes que al abrirse pedirían ~240 MB de memoria."""
    ihdr = struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0)
    trozo = lambda tipo, datos: struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))  # noqa: E731
    return b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", ihdr) + trozo(b"IDAT", zlib.compress(b"\x00" * 64)) + trozo(b"IEND", b"")


def test_imagen_bomba_de_descompresion_rechazada(sesiones, evidencia):
    """CP-MEJ-02 · Una imagen con demasiados píxeles se rechaza sin abrirla
    Datos: ventas sube a IMG-01 un PNG de 9000×9000 píxeles que pesa menos de 100 bytes.
    Esperado: 415 con el motivo; no se intenta decodificar."""
    v = sesiones("ventas")
    o = v.get("/api/ordenes", params={"q": "IMG-01"}).json()[0]
    d = v.get(f"/api/ordenes/{o['id']}").json()["disenos"][0]
    bomba = _png_gigante()
    r = v.post(f"/api/disenos/{d['id']}/archivos", params={"nombre": "bomba.png"}, content=bomba,
               headers={"Content-Type": "image/png"})
    assert r.status_code == 415 and "píxeles" in r.json()["detail"], r.text
    evidencia["obtenido"] = f"{len(bomba)} bytes, 81 megapíxeles → HTTP {r.status_code}: {r.json()['detail']}"


# ---------------------------------------------------------------- hoja de trabajo

def test_codigo_qr_de_la_hoja_de_trabajo(sesiones, evidencia):
    """CP-MEJ-03 · El QR de la hoja de trabajo lleva a la orden
    Datos: lmunoz (operación) pide el QR de OT-2026-0101; luego el de una orden inexistente.
    Esperado: 200 image/svg+xml con exactamente el código de la dirección http://testserver/#/orden/{id}; 404 para la inexistente."""
    op = sesiones("lmunoz")
    o = op.get("/api/ordenes", params={"q": "OT-2026-0101"}).json()[0]
    r = op.get(f"/api/ordenes/{o['id']}/qr.svg")
    esperado = BytesIO()
    segno.make(f"http://testserver/#/orden/{o['id']}", error="m").save(
        esperado, kind="svg", scale=6, border=2, dark="#111316", xmldecl=False, title=f"Orden {o['id']}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg+xml")
    assert r.content == esperado.getvalue()
    assert op.get("/api/ordenes/999999/qr.svg").status_code == 404
    evidencia["obtenido"] = f"200 {r.headers['content-type']}, {len(r.content)} B, contenido idéntico al QR de /#/orden/{o['id']}; inexistente 404"


# ---------------------------------------------------------------- etapas en paralelo y traspaso parcial

def test_etapas_en_paralelo(sesiones, evidencia):
    """CP-MEJ-04 · Dos etapas en paralelo avanzan a la vez y la siguiente espera a ambas
    Datos: PAR-01 con Confección → Terminaciones (en paralelo) → Despacho. Coordinación inicia Confección, luego Terminaciones y luego Despacho.
    Esperado: Terminaciones inicia sin esperar (200); Despacho 409 hasta completar ambas; después inicia (200)."""
    c = sesiones("coordinacion")
    o = _orden(c, "PAR-01", [("CON", ""), ("TER", "paralelo"), ("DES", "")])
    a, b, d = o["etapas"]
    assert _mover(c, a["id"], "en_proceso").status_code == 200
    det = c.get(f"/api/ordenes/{o['id']}").json()
    assert [e["disponible"] for e in det["etapas"]] == [True, True, False]
    r_par = _mover(c, b["id"], "en_proceso")
    r_espera = _mover(c, d["id"], "en_proceso")
    assert _mover(c, b["id"], "completada").status_code == 200
    r_espera2 = _mover(c, d["id"], "en_proceso")
    assert _mover(c, a["id"], "completada").status_code == 200
    r_ok = _mover(c, d["id"], "en_proceso")
    assert (r_par.status_code, r_espera.status_code, r_espera2.status_code, r_ok.status_code) == (200, 409, 409, 200)
    evidencia["obtenido"] = (f"paralela {r_par.status_code}; Despacho con ambas abiertas {r_espera.status_code} "
                             f"({r_espera.json()['detail']}), con una abierta {r_espera2.status_code}, con ambas completas {r_ok.status_code}")


def test_traspaso_parcial_de_unidades(sesiones, evidencia):
    """CP-MEJ-05 · Con traspaso parcial la etapa empieza con las primeras unidades y nunca produce más de lo recibido
    Datos: TRA-01 Confección → Terminaciones (traspaso parcial). Coordinación inicia Terminaciones antes de que Confección produzca; Confección registra 3 buenas; Terminaciones inicia, intenta registrar 4, registra 3 e intenta completar antes que Confección.
    Esperado: 409 sin unidades; 200 al iniciar con 3 recibidas; 409 al registrar 4; 201 con 3; 409 al completar antes que la anterior; 200 después."""
    c = sesiones("coordinacion")
    o = _orden(c, "TRA-01", [("CON", ""), ("TER", "traspaso")])
    a, b = o["etapas"]
    assert _mover(c, a["id"], "en_proceso").status_code == 200
    r_sin = _mover(c, b["id"], "en_proceso")
    assert c.post(f"/api/etapas/{a['id']}/produccion", json={"buenas": 3}).status_code == 201
    r_inicio = _mover(c, b["id"], "en_proceso")
    recibidas = next(e for e in c.get(f"/api/ordenes/{o['id']}").json()["etapas"] if e["id"] == b["id"])["recibidas"]
    r_exceso = c.post(f"/api/etapas/{b['id']}/produccion", json={"buenas": 4})
    r_ok = c.post(f"/api/etapas/{b['id']}/produccion", json={"buenas": 3})
    r_antes = _mover(c, b["id"], "completada")
    assert _mover(c, a["id"], "completada").status_code == 200
    r_fin = _mover(c, b["id"], "completada")
    assert (r_sin.status_code, r_inicio.status_code, r_exceso.status_code, r_ok.status_code, r_antes.status_code,
            r_fin.status_code) == (409, 200, 409, 201, 409, 200)
    assert recibidas == 3
    evidencia["obtenido"] = (f"sin unidades {r_sin.status_code} ({r_sin.json()['detail']}); inicio {r_inicio.status_code} con "
                             f"{recibidas} recibidas; 4 buenas {r_exceso.status_code} ({r_exceso.json()['detail']}); 3 buenas "
                             f"{r_ok.status_code}; completar antes {r_antes.status_code}; después {r_fin.status_code}")


def test_forma_de_avance_validada(sesiones, evidencia):
    """CP-MEJ-06 · Una etapa no puede ir en paralelo y con traspaso a la vez, ni cambiar su forma una vez iniciada
    Datos: en PAR-01, coordinación pide ambas formas para Despacho; luego cambia la forma de Confección (completada).
    Esperado: 422 por la combinación; 409 al tocar una etapa iniciada."""
    c = sesiones("coordinacion")
    o = c.get(f"/api/ordenes/{c.get('/api/ordenes', params={'q': 'PAR-01'}).json()[0]['id']}").json()
    ambas = c.patch(f"/api/etapas/{o['etapas'][2]['id']}", json={"en_paralelo": True, "traspaso_parcial": True})
    iniciada = c.patch(f"/api/etapas/{o['etapas'][0]['id']}", json={"traspaso_parcial": True})
    assert (ambas.status_code, iniciada.status_code) == (422, 409)
    evidencia["obtenido"] = f"ambas formas {ambas.status_code}; etapa completada {iniciada.status_code} ({iniciada.json()['detail']})"


# ---------------------------------------------------------------- rutas modelo editables

def test_rutas_modelo_desde_administracion(sesiones, evidencia):
    """CP-MEJ-07 · Administración crea y edita tipos de trabajo; las órdenes conservan la ruta que copiaron
    Datos: coordinación intenta crear SERIGRAFIA; admin la crea con Serigrafía (forzada en paralelo) → Terminaciones (en paralelo) → Despacho; ventas crea SER-01 con ese tipo; admin acorta la ruta y desactiva el tipo.
    Esperado: 403 para coordinación; 201; SER-01 copia 3 etapas con su forma (la primera nunca en paralelo); tras editar, SER-01 sigue con 3 etapas y el tipo ya no se ofrece."""
    admin, coord, v = sesiones("admin"), sesiones("coordinacion"), sesiones("ventas")
    areas = _areas(admin)
    cuerpo = {"codigo": "serigrafia", "nombre": "Serigrafía textil", "requiere_diseno": False, "etapas": [
        {"actividad": "Revelar y estampar", "area_id": areas["CON"], "en_paralelo": True},
        {"actividad": "Revisar y doblar", "area_id": areas["TER"], "en_paralelo": True},
        {"actividad": "Embalar", "area_id": areas["DES"]}]}
    r_coord = coord.post("/api/admin/tipos-trabajo", json=cuerpo)
    r = admin.post("/api/admin/tipos-trabajo", json=cuerpo)
    assert (r_coord.status_code, r.status_code) == (403, 201), r.text
    tipo = r.json()
    assert tipo["codigo"] == "SERIGRAFIA" and [e["en_paralelo"] for e in tipo["etapas"]] == [False, True, False]
    o = v.post("/api/ordenes", json={"codigo": "SER-01", "descripcion": "Poleras estampadas", "tipo_trabajo_id": tipo["id"],
                                     "lineas": [{"producto": "Polera", "cantidad": 30}]}).json()
    etapas = v.get(f"/api/ordenes/{o['id']}").json()["etapas"]
    assert [(e["actividad"], e["en_paralelo"]) for e in etapas] == [
        ("Revelar y estampar", False), ("Revisar y doblar", True), ("Embalar", False)]
    r_ed = admin.patch(f"/api/admin/tipos-trabajo/{tipo['id']}", json={"etapas": cuerpo["etapas"][:1], "activo": False})
    assert r_ed.status_code == 200 and len(r_ed.json()["etapas"]) == 1
    assert len(v.get(f"/api/ordenes/{o['id']}").json()["etapas"]) == 3
    assert all(t["id"] != tipo["id"] for t in v.get("/api/tipos-trabajo").json())
    evidencia["obtenido"] = (f"coordinación {r_coord.status_code}; admin {r.status_code}; SER-01 copió 3 etapas "
                             f"(paralelo: {[e['en_paralelo'] for e in etapas]}); tras editar el tipo, SER-01 conserva 3 y el tipo inactivo no se ofrece")


# ---------------------------------------------------------------- importación desde planilla

PLANILLA_EXCEL = (
    "N° Orden;Cliente;Descripción;Fecha entrega;Tipo de trabajo;Prioridad;Producto;Cantidad;Especificaciones\r\n"
    "IMP-0001;Club Ñielol;Camisetas de fútbol;15-01-2027;Sublimación textil;sí;Camiseta local;22;talla: S a XL\r\n"
    "IMP-0001;Club Ñielol;Camisetas de fútbol;15-01-2027;Sublimación textil;sí;Camiseta visita;22;\r\n"
    "IMP-0002;Café Central;Letrero nuevo;20/01/2027;LETRERO;;Letrero 2 x 1 m;1;\r\n"
    "IMP-0003;;Pendones;31-02-2027;;;Pendón;diez;\r\n"
).encode("cp1252")


def test_importar_planilla_revisa_y_luego_importa(sesiones, evidencia):
    """CP-MEJ-08 · La planilla del taller se revisa fila por fila y se importa todo o nada
    Datos: CSV de Excel (separador ";", codificación de Windows, fechas DD-MM-AAAA) con IMP-0001 (2 filas), IMP-0002 e IMP-0003 con fecha inválida y cantidad "diez". Ventas revisa, intenta importar, corrige y vuelve a importar; operación intenta importar.
    Esperado: revisión con 2 órdenes válidas y 2 errores en la fila 5, sin guardar nada; importar con errores 422; sin la fila 5 se importan 2 órdenes con su ruta modelo y productos; operación 403."""
    v, op = sesiones("ventas"), sesiones("lmunoz")
    csv_h = {"Content-Type": "text/csv"}
    rev = v.post("/api/ordenes/importar", params={"probar": "true"}, content=PLANILLA_EXCEL, headers=csv_h)
    assert rev.status_code == 200, rev.text
    rev = rev.json()
    assert [o["codigo"] for o in rev["ordenes"]] == ["IMP-0001", "IMP-0002"]
    assert rev["ordenes"][0] == {**rev["ordenes"][0], "productos": 2, "unidades": 44, "prioridad": "urgente"}
    assert {e["fila"] for e in rev["errores"]} == {5}
    assert not v.get("/api/ordenes", params={"q": "IMP-000"}).json()
    r_err = v.post("/api/ordenes/importar", params={"probar": "false"}, content=PLANILLA_EXCEL, headers=csv_h)
    corregida = PLANILLA_EXCEL.rsplit(b"\r\n", 2)[0] + b"\r\n"
    r_ok = v.post("/api/ordenes/importar", params={"probar": "false"}, content=corregida, headers=csv_h)
    r_op = op.post("/api/ordenes/importar", params={"probar": "true"}, content=corregida, headers=csv_h)
    assert (r_err.status_code, r_ok.status_code, r_op.status_code) == (422, 200, 403), r_ok.text
    o1 = v.get(f"/api/ordenes/{v.get('/api/ordenes', params={'q': 'IMP-0001'}).json()[0]['id']}").json()
    assert o1["cliente"] == "Club Ñielol" and o1["fecha_compromiso"] == "2027-01-15" and o1["prioridad"] == "urgente"
    assert len(o1["lineas"]) == 2 and o1["lineas"][0]["especificaciones"] == {"talla": "S a XL"} and len(o1["etapas"]) == 5
    repetida = v.post("/api/ordenes/importar", params={"probar": "true"}, content=corregida, headers=csv_h).json()
    assert {e["mensaje"] for e in repetida["errores"]} == {"ya existe una orden con ese código"}
    evidencia["obtenido"] = (f"revisión: {len(rev['ordenes'])} válidas, errores {[e['mensaje'] for e in rev['errores']]}; "
                             f"con errores {r_err.status_code}; corregida {r_ok.status_code} → {r_ok.json()['importadas']} órdenes "
                             f"(IMP-0001: 2 productos, 5 etapas, Ñ conservada); repetir → 'ya existe'; operación {r_op.status_code}")


def test_plantilla_de_importacion(sesiones, evidencia):
    """CP-MEJ-09 · La plantilla se descarga lista para Excel y se puede importar tal cual
    Datos: ventas descarga la plantilla y la revisa en modo prueba.
    Esperado: CSV con BOM y separador ";"; la revisión acepta sus 2 órdenes de ejemplo sin errores."""
    v = sesiones("ventas")
    r = v.get("/api/ordenes/plantilla.csv")
    assert r.status_code == 200 and r.content.startswith(b"\xef\xbb\xbf") and b";" in r.content
    rev = v.post("/api/ordenes/importar", params={"probar": "true"}, content=r.content,
                 headers={"Content-Type": "text/csv"}).json()
    assert len(rev["ordenes"]) == 2 and not rev["errores"], rev
    evidencia["obtenido"] = f"{len(r.content)} B con BOM; revisión: {len(rev['ordenes'])} órdenes, 0 errores"


# ---------------------------------------------------------------- avisos

def test_avisos_por_perfil(sesiones, evidencia):
    """CP-MEJ-10 · Cada perfil recibe sus avisos
    Datos: coordinación consulta sus avisos (la demostración tiene OT-2026-0103 detenida); crea AVI-01 con Confección → una etapa libre en el área de lmunoz y completa Confección; lmunoz consulta los suyos.
    Esperado: coordinación ve la detención de OT-2026-0103 con su causa; lmunoz ve que ya puede iniciar la etapa de AVI-01; diseño no ve detenciones."""
    c, l, dz = sesiones("coordinacion"), sesiones("lmunoz"), sesiones("diseno")
    avisos_c = c.get("/api/avisos").json()
    detenida = next(a for a in avisos_c if a["tipo"] == "detenida" and a["codigo"] == "OT-2026-0103")
    area_l = next(a["codigo"] for a in c.get("/api/areas").json() if a["id"] == l.perfil["area_id"])
    o = _orden(c, "AVI-01", [("CON", ""), (area_l, "")])
    assert _mover(c, o["etapas"][0]["id"], "en_proceso").status_code == 200
    assert not any(a["codigo"] == "AVI-01" for a in l.get("/api/avisos").json())
    assert _mover(c, o["etapas"][0]["id"], "completada").status_code == 200
    disponible = next(a for a in l.get("/api/avisos").json() if a["codigo"] == "AVI-01")
    assert disponible["tipo"] == "disponible" and disponible["actividad"] == "Paso 2"
    assert not any(a["tipo"] == "detenida" for a in dz.get("/api/avisos").json())
    evidencia["obtenido"] = (f"coordinación: detenida {detenida['codigo']} ({detenida['categoria']}: {detenida['detalle']}); "
                             f"lmunoz: {disponible['tipo']} «{disponible['actividad']}» de AVI-01 al completarse la anterior; diseño sin detenciones")


# ---------------------------------------------------------------- indicadores en planilla

def test_indicadores_en_planilla(sesiones, evidencia):
    """CP-MEJ-11 · Los indicadores se descargan como planilla para Excel
    Datos: coordinación descarga 90 días; pide un rango invertido; lmunoz (operación) intenta descargar.
    Esperado: CSV con BOM, ";" y coma decimal, con el mismo % de entregas a tiempo que la vista; 422 rango inválido; 403 operación."""
    c, op = sesiones("coordinacion"), sesiones("lmunoz")
    r = c.get("/api/indicadores.csv", params={"dias": 90})
    vista = c.get("/api/indicadores", params={"dias": 90}).json()["resumen"]["cumplimiento"]
    texto = r.content.decode("utf-8-sig")
    fila = next(l for l in texto.splitlines() if l.startswith("Resumen;Entregas a tiempo;%;"))
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv") and r.content.startswith(b"\xef\xbb\xbf")
    assert texto.splitlines()[0] == "Sección;Concepto;Medida;Valor" and fila.endswith(str(vista).replace(".", ","))
    invertido = c.get("/api/indicadores.csv", params={"desde": "2026-12-01", "hasta": "2026-11-01"})
    assert (invertido.status_code, op.get("/api/indicadores.csv").status_code) == (422, 403)
    evidencia["obtenido"] = f"200 text/csv, {len(texto.splitlines())} filas; «{fila}» = vista {vista} %; rango invertido 422; operación 403"


# ---------------------------------------------------------------- acceso: bloqueo por equipo y demora progresiva

def _cliente(app, ip):
    return TestClient(app, client=(ip, 50000))


def _ingresar(cliente, usuario, password):
    return cliente.post("/api/sesion", json={"identificador": usuario, "password": password})


def _cuenta(admin, usuario):
    r = admin.post("/api/admin/usuarios", json={"identificador": usuario, "nombre": "Prueba " + usuario,
                                                "rol": "ventas", "password": PASSWORD_DEMO * 3})
    assert r.status_code == 201, r.text
    return PASSWORD_DEMO * 3


def test_bloqueo_por_cuenta_y_equipo(app, sesiones, evidencia):
    """CP-MEJ-12 · Equivocarse a propósito con la cuenta de un compañero no le impide entrar
    Datos: cuenta equipo.prueba; 5 contraseñas erradas desde 10.20.0.1; luego la correcta desde 10.20.0.1 y desde el teléfono del dueño (10.20.0.2).
    Esperado: 429 desde el equipo que falló (con Retry-After); 200 desde el teléfono del dueño."""
    clave = _cuenta(sesiones("admin"), "equipo.prueba")
    intruso, dueno = _cliente(app, "10.20.0.1"), _cliente(app, "10.20.0.2")
    fallos = [_ingresar(intruso, "equipo.prueba", "incorrecta").status_code for _ in range(5)]
    r_intruso = _ingresar(intruso, "equipo.prueba", clave)
    r_dueno = _ingresar(dueno, "equipo.prueba", clave)
    assert fallos == [401] * 5 and r_intruso.status_code == 429 and "retry-after" in r_intruso.headers
    assert r_dueno.status_code == 200
    evidencia["obtenido"] = f"5 fallos {fallos[0]}; mismo equipo {r_intruso.status_code} (Retry-After {r_intruso.headers['retry-after']} s); dueño desde su teléfono {r_dueno.status_code}"


def test_demora_progresiva_ante_ataque_distribuido(app, sesiones, evidencia):
    """CP-MEJ-13 · Muchos fallos desde equipos distintos activan una demora creciente
    Datos: cuenta demora.prueba; 10 contraseñas erradas, cada una desde una IP distinta (10.30.0.1 a 10.30.0.10); luego la correcta desde 10.30.0.11.
    Esperado: 401 en los 10 intentos; 429 con Retry-After de 15 s o menos (demora, no bloqueo de 15 minutos)."""
    clave = _cuenta(sesiones("admin"), "demora.prueba")
    fallos = [_ingresar(_cliente(app, f"10.30.0.{i}"), "demora.prueba", "incorrecta").status_code for i in range(1, 11)]
    r = _ingresar(_cliente(app, "10.30.0.11"), "demora.prueba", clave)
    assert fallos == [401] * 10 and r.status_code == 429 and 0 < int(r.headers["retry-after"]) <= 15
    evidencia["obtenido"] = f"10 fallos desde 10 IP: {set(fallos)}; siguiente intento {r.status_code}, Retry-After {r.headers['retry-after']} s"


# ---------------------------------------------------------------- app instalable

def test_app_instalable(app, evidencia):
    """CP-MEJ-14 · La app se puede instalar: manifiesto completo y service worker con la versión
    Datos: GET /sw.js, /static/manifest.webmanifest y la página principal.
    Esperado: sw.js con la versión de la app, sin caché y con alcance "/"; manifiesto con íconos PNG 192/512 y enmascarable; la CSP permite el worker propio."""
    c = TestClient(app)
    sw = c.get("/sw.js")
    manifiesto = c.get("/static/manifest.webmanifest").json()
    csp = c.get("/").headers["content-security-policy"]
    tamanos = {(i["sizes"], i.get("purpose", "any")) for i in manifiesto["icons"]}
    assert sw.status_code == 200 and sw.headers["content-type"].startswith("text/javascript")
    assert f"'{VERSION}'" in sw.text and sw.headers["service-worker-allowed"] == "/" and sw.headers["cache-control"] == "no-cache"
    assert {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= tamanos
    assert "worker-src 'self'" in csp
    for i in manifiesto["icons"]:
        assert c.get(i["src"]).status_code == 200
    evidencia["obtenido"] = f"sw.js v{VERSION} (no-cache, alcance /); {len(manifiesto['icons'])} íconos disponibles; CSP con worker-src 'self'"


@pytest.mark.parametrize("ruta", ["/api/avisos", "/api/admin/tipos-trabajo", "/api/ordenes/plantilla.csv", "/api/indicadores.csv"])
def test_nuevas_rutas_exigen_sesion(app, ruta, evidencia):
    """CP-MEJ-15 · Las rutas nuevas exigen sesión
    Datos: GET sin cookie a cada ruta nueva de la versión 1.2.
    Esperado: 401."""
    r = TestClient(app).get(ruta)
    assert r.status_code == 401
    evidencia["obtenido"] = f"{ruta} sin sesión → {r.status_code}"


# ---------------------------------------------------------------- piloto

def test_comparar_piloto(sesiones, uris, tmp_path, evidencia):
    """CP-MEJ-16 · El informe del piloto compara la línea base con lo que mide el sistema
    Datos: línea base (82 % a tiempo, 6 consultas por día) y consultas anotadas (4 y 2); se comparan los últimos 30 días del historial de demostración.
    Esperado: tabla Markdown con las cifras del período, iguales a /api/indicadores, y el cambio contra la línea base con su juicio."""
    import subprocess
    import sys
    from datetime import date, timedelta
    from pathlib import Path

    hoy = date.today()
    desde = hoy - timedelta(days=29)
    (tmp_path / "base.csv").write_text("indicador;valor\ncumplimiento;82\nconsultas_dia;6\n", encoding="utf-8")
    (tmp_path / "consultas.csv").write_text(f"fecha;cantidad\n{hoy - timedelta(1)};4\n{hoy};2\n", encoding="utf-8")
    raiz = Path(__file__).resolve().parent.parent
    r = subprocess.run([sys.executable, str(raiz / "scripts" / "comparar_piloto.py"), "--periodo", f"Piloto:{desde}:{hoy}",
                        "--linea-base", str(tmp_path / "base.csv"), "--consultas", str(tmp_path / "consultas.csv")],
                       capture_output=True, text=True, env={**__import__("os").environ, "DATABASE_URL": uris["app"]}, check=False)
    assert r.returncode == 0, r.stderr
    filas = {l.split(" | ")[0].strip("| "): l for l in r.stdout.splitlines() if l.startswith("| ")}
    vista = sesiones("coordinacion").get("/api/indicadores", params={"desde": str(desde), "hasta": str(hoy)}).json()["resumen"]
    assert f"| {vista['cumplimiento']:g} % |".replace('.', ',') in filas["Entregas a tiempo"]
    assert "Consultas a la encargada por día" in filas and "| 6 | 3 |" in filas["Consultas a la encargada por día"]
    assert "✅ mejora" in filas["Consultas a la encargada por día"]
    assert "Entregas a tiempo" in filas and "| 82 % |" in filas["Entregas a tiempo"]
    evidencia["obtenido"] = "; ".join(filas[k].strip("| ").replace(" | ", " → ") for k in ("Entregas a tiempo", "Consultas a la encargada por día"))


# ---------------------------------------------------------------- permisos sobre materiales (1.2.2)

def _materiales(s, oid):
    return {m["descripcion"]: m for m in s.get(f"/api/ordenes/{oid}").json()["materiales"]}


def test_ventas_materiales_antes_de_producir(sesiones, evidencia):
    """CP-MEJ-17 · Ventas anota materiales al tomar el pedido, pero no los marca disponibles
    Datos: ventas crea MAT-V1 con "Poleras del cliente" (falta) y otra orden con un material disponible; agrega "Hilo dorado", intenta marcarlo disponible y lo quita.
    Esperado: 201; 403 al crear con material disponible; 201 al agregar; 403 al marcar; 204 al quitar; coordinación sí lo marca (200)."""
    v, c = sesiones("ventas"), sesiones("coordinacion")
    base = {"descripcion": "Prueba materiales", "requiere_diseno": False, "lineas": [{"producto": "Polera", "cantidad": 5}]}
    r_crear = v.post("/api/ordenes", json={**base, "codigo": "MAT-V1", "materiales": [{"descripcion": "Poleras del cliente"}]})
    r_disp = v.post("/api/ordenes", json={**base, "codigo": "MAT-V2", "materiales": [{"descripcion": "Tela", "disponible": True}]})
    oid = r_crear.json()["id"]
    r_agregar = v.post(f"/api/ordenes/{oid}/materiales", json={"descripcion": "Hilo dorado"})
    mid = _materiales(v, oid)["Hilo dorado"]["id"]
    r_marcar = v.patch(f"/api/materiales/{mid}", json={"disponible": True})
    r_quitar = v.delete(f"/api/materiales/{mid}")
    poleras = _materiales(c, oid)["Poleras del cliente"]
    r_coord = c.patch(f"/api/materiales/{poleras['id']}", json={"disponible": True})
    codigos = (r_crear.status_code, r_disp.status_code, r_agregar.status_code, r_marcar.status_code, r_quitar.status_code, r_coord.status_code)
    assert codigos == (201, 403, 201, 403, 204, 200), codigos
    assert not poleras["disponible"] and "Hilo dorado" not in _materiales(v, oid)
    assert v.get("/api/ordenes", params={"q": "MAT-V2"}).json() == []   # se rechazó completa
    evidencia["obtenido"] = (f"crear {r_crear.status_code}; con disponible {r_disp.status_code} ({r_disp.json()['detail']}); "
                             f"agregar {r_agregar.status_code}; marcar {r_marcar.status_code} ({r_marcar.json()['detail']}); "
                             f"quitar {r_quitar.status_code}; coordinación marca {r_coord.status_code}")


def test_materiales_con_produccion_iniciada(sesiones, evidencia):
    """CP-MEJ-18 · Con la producción iniciada, ventas ya no toca los materiales y nadie cambia los de una etapa que comenzó
    Datos: MAT-P1 con Paso 1 (CON) y Paso 2 (TER); material general "Gabardina" (disponible) y "Etiquetas" para el Paso 2; se inicia el Paso 1.
    Esperado: ventas 403 al agregar y al quitar; coordinación 409 al agregar o quitar en el Paso 1 (o general), 201/204 en el Paso 2."""
    v, c = sesiones("ventas"), sesiones("coordinacion")
    o = _orden(c, "MAT-P1", [("CON", ""), ("TER", "")])
    p1, p2 = o["etapas"][0]["id"], o["etapas"][1]["id"]
    assert c.post(f"/api/ordenes/{o['id']}/materiales", json={"descripcion": "Gabardina", "disponible": True}).status_code == 201
    assert c.post(f"/api/ordenes/{o['id']}/materiales", json={"descripcion": "Etiquetas", "etapa_id": p2}).status_code == 201
    assert _mover(c, p1, "en_proceso").status_code == 200
    mats = _materiales(c, o["id"])
    r = {
        "ventas agrega": v.post(f"/api/ordenes/{o['id']}/materiales", json={"descripcion": "Botones", "etapa_id": p2}),
        "ventas quita": v.delete(f"/api/materiales/{mats['Etiquetas']['id']}"),
        "coord agrega Paso 1": c.post(f"/api/ordenes/{o['id']}/materiales", json={"descripcion": "Hilo", "etapa_id": p1}),
        "coord agrega general": c.post(f"/api/ordenes/{o['id']}/materiales", json={"descripcion": "Hilo"}),
        "coord quita general": c.delete(f"/api/materiales/{mats['Gabardina']['id']}"),
        "coord agrega Paso 2": c.post(f"/api/ordenes/{o['id']}/materiales", json={"descripcion": "Botones", "etapa_id": p2}),
        "coord quita Paso 2": c.delete(f"/api/materiales/{mats['Etiquetas']['id']}"),
    }
    codigos = {k: x.status_code for k, x in r.items()}
    assert list(codigos.values()) == [403, 403, 409, 409, 409, 201, 204], codigos
    assert "coordinación" in r["ventas agrega"].json()["detail"] and "ya comenzó" in r["coord agrega Paso 1"].json()["detail"]
    evidencia["obtenido"] = "; ".join(f"{k} {v}" for k, v in codigos.items())


def test_materiales_solo_por_funciones(bd_app, evidencia):
    """CP-MEJ-19 · La cuenta de la aplicación no escribe materiales directo y la función valida el perfil
    Datos: con la cuenta kotoduo_app: INSERT, UPDATE y DELETE directos en materiales_orden; marcar_material con el id de ventas.
    Esperado: sin privilegio en los tres; la función rechaza a ventas aunque se la llame directo."""
    obtenido = []
    for sql in ("INSERT INTO materiales_orden (orden_id, descripcion, actualizado_por) SELECT id, 'x', creada_por FROM ordenes_trabajo LIMIT 1",
                "UPDATE materiales_orden SET disponible = true",
                "DELETE FROM materiales_orden"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            bd_app.execute(sql)
        obtenido.append(sql.split()[0])
    with pytest.raises(psycopg.errors.InsufficientPrivilege, match="Solo coordinación"):
        bd_app.execute("""SELECT marcar_material((SELECT min(id) FROM materiales_orden),
                                                 (SELECT id FROM usuarios WHERE identificador = 'ventas'), true)""")
    evidencia["obtenido"] = f"{', '.join(obtenido)} directos sin privilegio; marcar_material con ventas: rechazado por la función"


def test_acceso_rapido_solo_en_demostracion(app, evidencia):
    """CP-MEJ-20 · Las tarjetas de acceso rápido existen solo si se activan para una presentación
    Datos: GET /api/sesion/acceso-rapido con la configuración por defecto; luego con acceso_rapido activado, ingreso con la cuenta «ventas» y la contraseña entregada.
    Esperado: 404 por defecto; activado, las cuentas activas en el orden del recorrido (ventas primero) y el ingreso con esos datos responde 200."""
    from dataclasses import replace
    cliente = TestClient(app)
    r_off = cliente.get("/api/sesion/acceso-rapido")
    original = app.state.config
    app.state.config = replace(original, acceso_rapido=True)
    try:
        datos = cliente.get("/api/sesion/acceso-rapido").json()
    finally:
        app.state.config = original
    primera = datos["cuentas"][0]
    ventas = next(c for c in datos["cuentas"] if c["identificador"] == "ventas")  # otras pruebas crean cuentas con otra clave
    r_in = TestClient(app).post("/api/sesion", json={"identificador": ventas["identificador"], "password": datos["password"]})
    assert (r_off.status_code, primera["rol"], r_in.status_code) == (404, "ventas", 200), r_in.text
    assert {"administracion", "operacion"} <= {c["rol"] for c in datos["cuentas"]}
    evidencia["obtenido"] = (f"por defecto {r_off.status_code}; activado: {len(datos['cuentas'])} cuentas, la primera "
                             f"de {primera['rol']}; ingreso con «ventas» y la clave entregada {r_in.status_code}")


def test_commit_antes_de_responder(app, evidencia):
    """CP-MEJ-21 · Cada solicitud confirma su transacción antes de enviar la respuesta
    Datos: todo el código de la API que pide una conexión a la base de datos; luego 5 ingresos seguidos de una consulta inmediata que exige sesión.
    Esperado: toda conexión usa alcance "function" (commit antes de responder) y cada consulta inmediata responde 200, sin el 401 que aparecía justo después de ingresar."""
    import re
    from pathlib import Path
    import app as paquete

    usos, malas = 0, []
    for archivo in Path(paquete.__file__).parent.rglob("*.py"):
        for m in re.finditer(r"Depends\(conexion\b[^)]*\)", archivo.read_text(encoding="utf-8")):
            usos += 1
            if 'scope="function"' not in m.group(0):
                malas.append(f"{archivo.name}: {m.group(0)}")
    assert usos > 20 and not malas, malas
    for _ in range(5):
        cliente = TestClient(app)
        assert cliente.post("/api/sesion", json={"identificador": "lmunoz", "password": PASSWORD_DEMO}).status_code == 200
        assert cliente.get("/api/avisos").status_code == 200
    evidencia["obtenido"] = (f"{usos} usos de la conexión, todos con commit antes de responder; "
                             "5 ingresos seguidos de una consulta inmediata: 200")


# ---------------------------------------------------------------- 1.5: modo oscuro elegible y reloj del taller

def test_tema_antes_de_pintar(app, evidencia):
    """CP-MEJ-22 · El tema elegido se aplica antes de la primera pintura, sin abrir la CSP
    Datos: GET / (index.html y su CSP), /static/tema.js, /sw.js y /static/styles.css.
    Esperado: tema.js se carga sin defer antes de la hoja de estilos y está en la caché del service worker; la CSP sigue sin 'unsafe-inline';
    tema.js guarda la elección en kotoduo-tema y manda sobre el sistema; la hoja de estilos ya no depende de prefers-color-scheme."""
    import re
    c = TestClient(app)
    pagina = c.get("/")
    html, csp = pagina.text, pagina.headers["content-security-policy"]
    tema = c.get("/static/tema.js")
    css = c.get("/static/styles.css").text
    etiqueta = re.search(r'<script src="/static/tema\.js"[^>]*>', html)
    assert tema.status_code == 200 and etiqueta and "defer" not in etiqueta.group(0) and "async" not in etiqueta.group(0)
    assert html.index("/static/tema.js") < html.index("/static/styles.css")
    assert "'/static/tema.js'" in c.get("/sw.js").text
    assert "unsafe-inline" not in csp and "<script>" not in html
    assert "kotoduo-tema" in tema.text and "prefers-color-scheme: dark" in tema.text
    assert "prefers-color-scheme" not in css and css.count('[data-tema="oscuro"]') >= 8
    evidencia["obtenido"] = ("tema.js bloqueante antes de styles.css y en la caché sin conexión; CSP sin 'unsafe-inline'; "
                             f"elección en kotoduo-tema; {css.count('[data-tema=')} reglas por data-tema y ninguna por prefers-color-scheme")


def test_reloj_en_todas_las_pantallas(app, evidencia):
    """CP-MEJ-23 · El reloj del taller está en la estructura fija de la página, no en cada vista
    Datos: GET / (index.html) y /static/app.js.
    Esperado: un reloj en la barra (#reloj-barra) y otro para las páginas públicas (#reloj-publico) fuera de #vista, sin región viva;
    «Saltar al contenido» sigue siendo lo primero; la hora es de America/Santiago en 24 h y un único temporizador los actualiza."""
    c = TestClient(app)
    html = c.get("/").text
    js = c.get("/static/app.js").text
    cuerpo = html[html.index("<body>"):]
    assert cuerpo.index('class="saltar"') < cuerpo.index('id="reloj-barra"') < cuerpo.index('id="vista"')
    assert html.index('id="barra"') < html.index('id="reloj-barra"') < html.index("</header>")
    assert 'id="reloj-publico"' in html and 'data-reloj="largo"' in html and 'data-reloj="corto"' in html
    assert "aria-live" not in html[html.index('id="reloj-barra"'):html.index("</header>")]
    assert "ZONA_TALLER = 'America/Santiago'" in js and "hourCycle: 'h23'" in js
    assert js.count("function iniciarReloj(") == 1 and "relojTaller" not in js
    evidencia["obtenido"] = "reloj en la barra y en la píldora pública, fuera de #vista y sin región viva; hora de Temuco en 24 h con un solo temporizador"


def test_ingreso_se_despliega_con_iniciar_sesion(app, evidencia):
    """CP-MEJ-24 · La tarjeta de ingreso se despliega con «Iniciar sesión» y es un diálogo accesible
    Datos: GET /static/app.js y /static/styles.css.
    Esperado: botón «Iniciar sesión» con aria-expanded y aria-controls hacia la tarjeta; la tarjeta es un diálogo con su título
    (h2, porque el h1 es el titular) y botón «Volver»; Esc la cierra; el escenario queda inerte; sin movimiento no se anima;
    las animaciones son Web Animations (sin estilos en línea, la CSP no se abre); un QR pendiente la deja abierta."""
    c = TestClient(app)
    js = c.get("/static/app.js").text
    css = c.get("/static/styles.css").text
    funcion = js[js.index("function desplegarIngreso("):js.index("async function tarjetasAccesoRapido(")]
    assert "class: 'abrir-ingreso', 'aria-expanded': 'false', 'aria-controls': 'acceso-tarjeta'" in js
    assert "id: 'acceso-tarjeta', role: 'dialog', 'aria-labelledby': 'acceso-titulo'" in js
    assert "h('h2', { class: 'acceso-titulo', id: 'acceso-titulo', text: 'Ingreso al taller' })" in js
    assert "'aria-label': 'Volver'" in js and "h('h1', { class: 'ingreso-titular'" in js
    assert "e.key === 'Escape'" in funcion and "escena.inert = abrir" in funcion and "abrirBtn.focus(" in funcion
    assert "prefers-reduced-motion: reduce" in funcion and "'quieto'" in funcion
    assert ".animate(" in funcion and "setAttribute('style'" not in funcion and "innerHTML" not in funcion
    assert "sessionStorage.getItem('kotoduo-destino')" in funcion
    assert ".ingreso-capa[hidden] { display: none; }" in css and ".ingreso.abierto" in css
    evidencia["obtenido"] = ("«Iniciar sesión» con aria-expanded/aria-controls; diálogo «Ingreso al taller» (h2) con «Volver»; Esc, escenario inerte "
                             "y foco de vuelta; sin animar con «reducir movimiento» o en pausa; Web Animations sin estilos en línea; QR pendiente la abre")

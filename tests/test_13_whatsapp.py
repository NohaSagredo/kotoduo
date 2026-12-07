"""Incidencias y avisos por WhatsApp (migración 012, ADR 0002).

Las pruebas comparten una incidencia y se ejecutan en orden: lmunoz (operación) reporta un problema,
coordinación recibe el aviso por WhatsApp (proveedor simulado), presiona «Marcar resuelta» y escribe
el comentario. El webhook se prueba con envíos firmados igual que los de Meta.
"""

import asyncio
import json
import time

import pytest

from app.despachador import despachar_una_vez
from app.whatsapp import ErrorEnvio, Proveedor, firmar

SECRETO = "secreto-de-prueba"  # el de tests/conftest.py
TEL = {"coordinacion": "56911110001", "admin": "56911110002"}
estado: dict = {}


def _webhook(app_http, mensaje: dict, firma: str | None = None):
    cuerpo = json.dumps({"object": "whatsapp_business_account",
                         "entry": [{"changes": [{"field": "messages", "value": {"messages": [mensaje]}}]}]}).encode()
    return app_http.post("/api/whatsapp/webhook", content=cuerpo, headers={
        "Content-Type": "application/json", "X-Hub-Signature-256": firma or firmar(cuerpo, SECRETO)})


def _boton(telefono: str, token: str) -> dict:
    return {"from": telefono, "id": f"wamid.b{time.time_ns()}", "type": "button",
            "button": {"payload": token, "text": "Marcar resuelta"}}


def _texto(telefono: str, texto: str) -> dict:
    return {"from": telefono, "id": f"wamid.t{time.time_ns()}", "type": "text", "text": {"body": texto}}


def _ultimo(app, telefono: str) -> str:
    return app.state.whatsapp.conversaciones[telefono][-1]["texto"]


@pytest.fixture(scope="module", autouse=True)
def con_telefonos(sesiones, bd_modulo):
    for usuario, tel in TEL.items():
        r = sesiones(usuario).http.put("/api/sesion/whatsapp", json={"telefono": "+" + tel, "acepto": True},
                                       headers={"X-CSRF-Token": sesiones(usuario).csrf})
        assert r.status_code == 200, r.text
    yield
    bd_modulo.execute("UPDATE usuarios SET telefono = NULL, whatsapp_desde = NULL WHERE telefono = ANY(%s)", (list(TEL.values()),))


@pytest.fixture(scope="module")
def bd_modulo(uris):
    import psycopg
    from psycopg.rows import dict_row
    with psycopg.connect(uris["propietario"], row_factory=dict_row, autocommit=True, options="-c search_path=kotoduo") as c:
        yield c


def test_detencion_avisa_por_whatsapp(app, sesiones, bd, evidencia):
    """CP-WSP-01 · Reportar un problema abre una incidencia y avisa por WhatsApp a quien la resuelve
    Datos: lmunoz (operación) detiene una etapa en proceso con «Falla de máquina»; coordinación y administración registraron su teléfono y aceptaron; ventas no.
    Esperado: se abre una incidencia; la bandeja tiene un aviso para cada una de las 2 personas con teléfono y capacidad resolver_incidencias; el mensaje enviado dice quién reportó, el producto y la hora, y lleva el botón «Marcar resuelta»."""
    s = sesiones("lmunoz")
    trabajo = s.get("/api/mi-trabajo").json()["asignadas"]
    e = next(x for x in trabajo if any(a["accion"] == "detener" and not a["impedimento"] for a in x["acciones"]))
    r = s.post(f"/api/etapas/{e['id']}/transicion",
               json={"estado": "pausada", "motivo": "Se cortó el hilo de la bordadora 2", "categoria": "maquina"})
    assert r.status_code == 200, r.text
    inc = bd.execute("SELECT i.* FROM incidencias i WHERE i.evento_id = %s", (r.json()["evento_id"],)).fetchone()
    assert inc and inc["resuelta_en"] is None
    avisos = bd.execute("""SELECT n.*, u.identificador FROM notificaciones n JOIN usuarios u ON u.id = n.usuario_id
                           WHERE n.evento = 'incidencia' AND n.referencia_id = %s ORDER BY u.identificador""", (inc["id"],)).fetchall()
    assert [a["identificador"] for a in avisos] == ["admin", "coordinacion"]
    resultado = asyncio.run(despachar_una_vez(app.state.pool, app.state.whatsapp))
    assert resultado["enviados"] >= 2
    msj = app.state.whatsapp.conversaciones[TEL["coordinacion"]][-1]
    nombre = bd.execute("SELECT nombre FROM usuarios WHERE identificador = 'lmunoz'").fetchone()["nombre"]
    producto = bd.execute("SELECT producto FROM lineas_orden WHERE orden_id = %s ORDER BY id LIMIT 1", (e["orden_id"],)).fetchone()["producto"]
    hora = bd.execute("SELECT hora_taller(%s) AS h", (inc["abierta_en"],)).fetchone()["h"]
    assert e["codigo"] in msj["texto"] and f"Reportó: {nombre}, a las {hora}" in msj["texto"] and producto in msj["texto"]
    assert msj["boton"] == "Marcar resuelta" and msj["token"]
    assert bd.execute("SELECT estado FROM notificaciones WHERE id = %s", (avisos[1]["id"],)).fetchone()["estado"] == "enviada"
    estado.update(incidencia=inc["id"], etapa=e["id"], orden=e["orden_id"], codigo=e["codigo"], token=msj["token"])
    evidencia["obtenido"] = f"incidencia {inc['id']} en {e['codigo']}; 2 avisos enviados; mensaje: «{msj['texto']}»"


def test_sin_consentimiento_no_se_avisa(sesiones, bd, evidencia):
    """CP-WSP-02 · Sin teléfono o sin consentimiento no se envía nada
    Datos: ventas (puede entregar órdenes) no registró teléfono; se intenta activar sin aceptar; se encola un aviso de orden lista de prueba.
    Esperado: activar sin aceptar responde 422; el aviso no tiene fila para ventas; retirar el consentimiento borra el teléfono."""
    v = sesiones("ventas")
    r = v.http.put("/api/sesion/whatsapp", json={"telefono": "56911110009", "acepto": False}, headers={"X-CSRF-Token": v.csrf})
    assert r.status_code == 422
    with bd.transaction(force_rollback=True):
        bd.execute("SELECT encolar_notificacion('orden_lista', -1, '[\"X\", \"Y\"]'::jsonb)")
        quienes = [f["identificador"] for f in bd.execute(
            """SELECT u.identificador FROM notificaciones n JOIN usuarios u ON u.id = n.usuario_id
               WHERE n.evento = 'orden_lista' AND n.referencia_id = -1 ORDER BY 1""").fetchall()]
    assert quienes == ["admin", "coordinacion"]
    r = v.http.put("/api/sesion/whatsapp", json={"telefono": "+56 9 1111 0009", "acepto": True}, headers={"X-CSRF-Token": v.csrf})
    assert r.status_code == 200 and r.json()["telefono"] == "56911110009"
    assert v.delete("/api/sesion/whatsapp").status_code == 204
    fila = bd.execute("SELECT telefono, whatsapp_desde FROM usuarios WHERE identificador = 'ventas'").fetchone()
    assert fila == {"telefono": None, "whatsapp_desde": None}
    evidencia["obtenido"] = f"sin aceptar: 422; aviso de prueba solo para {quienes}; al retirar el consentimiento el teléfono queda vacío"


def test_webhook_verifica_origen(app, evidencia):
    """CP-WSP-03 · El webhook solo acepta lo que viene de Meta
    Datos: verificación GET con el token correcto y con uno incorrecto; POST sin firma y con firma de otro secreto.
    Esperado: 200 con el desafío; 403; 401 y 401 (y la incidencia sigue abierta)."""
    from fastapi.testclient import TestClient
    c = TestClient(app)
    ok = c.get("/api/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "token-de-verificacion", "hub.challenge": "1158201444"})
    malo = c.get("/api/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "otro", "hub.challenge": "x"})
    assert ok.status_code == 200 and ok.text == "1158201444" and malo.status_code == 403
    sin = c.post("/api/whatsapp/webhook", content=b"{}", headers={"Content-Type": "application/json"})
    otra = _webhook(c, _boton(TEL["coordinacion"], estado["token"]), firma=firmar(b"{}", "otro-secreto"))
    assert sin.status_code == 401 and otra.status_code == 401
    evidencia["obtenido"] = f"GET correcto {ok.status_code} «{ok.text}», incorrecto {malo.status_code}; POST sin firma {sin.status_code}, firma ajena {otra.status_code}"


def test_boton_pide_comentario_y_texto_resuelve(app, sesiones, bd, evidencia):
    """CP-WSP-04 · «Marcar resuelta» pide el comentario y la respuesta resuelve la incidencia
    Datos: coordinación presiona el botón del aviso (envío firmado) y luego escribe «Se cambió el hilo y se calibró la tensión»; Meta reenvía el mismo mensaje.
    Esperado: el botón no resuelve todavía y pide el comentario; el texto la resuelve vía whatsapp con ese comentario, queda en la bitácora y sale de la campana; el reenvío no repite nada."""
    from fastapi.testclient import TestClient
    c = TestClient(app)
    tel = TEL["coordinacion"]
    assert _webhook(c, _boton(tel, estado["token"])).status_code == 200
    pregunta = _ultimo(app, tel)
    assert "Escribe en un mensaje cómo se resolvió" in pregunta
    assert bd.execute("SELECT resuelta_en FROM incidencias WHERE id = %s", (estado["incidencia"],)).fetchone()["resuelta_en"] is None
    mensaje = _texto(tel, "Se cambió el hilo y se calibró la tensión")
    assert _webhook(c, mensaje).status_code == 200
    confirmacion = _ultimo(app, tel)
    inc = bd.execute("""SELECT i.*, u.identificador FROM incidencias i JOIN usuarios u ON u.id = i.resuelta_por
                        WHERE i.id = %s""", (estado["incidencia"],)).fetchone()
    assert inc["via"] == "whatsapp" and inc["comentario"] == "Se cambió el hilo y se calibró la tensión" and inc["identificador"] == "coordinacion"
    assert confirmacion.startswith("Listo: la incidencia de")
    auditada = bd.execute("SELECT detalle FROM auditoria WHERE accion = 'resolver_incidencia' AND entidad_id = %s", (inc["id"],)).fetchone()
    assert auditada and auditada["detalle"]["via"] == "whatsapp"
    mensajes = len(app.state.whatsapp.conversaciones[tel])
    assert _webhook(c, mensaje).status_code == 200  # Meta lo reenvía
    assert len(app.state.whatsapp.conversaciones[tel]) == mensajes
    avisos = sesiones("coordinacion").get("/api/avisos").json()
    assert not any(a.get("incidencia_id") == inc["id"] for a in avisos)
    evidencia["obtenido"] = f"botón → «{pregunta}»; texto → «{confirmacion}»; vía {inc['via']}; reenvío ignorado; fuera de la campana"


def test_resolucion_rechazada(app, sesiones, bd, evidencia):
    """CP-WSP-05 · Lo que no debe resolver una incidencia, no la resuelve
    Datos: una incidencia nueva; «cancelar» después del botón; un texto sin botón previo; el pendiente vencido (31 min); el botón desde otro número; administración sin la capacidad (se quita dentro de una transacción que se deshace).
    Esperado: en todos los casos la incidencia sigue abierta y la persona recibe la explicación."""
    from fastapi.testclient import TestClient
    c = TestClient(app)
    s = sesiones("lmunoz")
    r = s.post(f"/api/etapas/{estado['etapa']}/transicion", json={"estado": "en_proceso"})
    assert r.status_code == 200, r.text
    r = s.post(f"/api/etapas/{estado['etapa']}/transicion", json={"estado": "pausada", "motivo": "Falta hilo dorado", "categoria": "insumos"})
    inc = bd.execute("SELECT id FROM incidencias WHERE evento_id = %s", (r.json()["evento_id"],)).fetchone()["id"]
    asyncio.run(despachar_una_vez(app.state.pool, app.state.whatsapp))
    token = bd.execute("SELECT token FROM notificaciones n JOIN usuarios u ON u.id = n.usuario_id WHERE n.referencia_id = %s "
                       "AND n.evento = 'incidencia' AND u.identificador = 'coordinacion'", (inc,)).fetchone()["token"]
    tel = TEL["coordinacion"]
    respuestas = []
    _webhook(c, _boton(tel, token)); _webhook(c, _texto(tel, "cancelar")); respuestas.append(_ultimo(app, tel))
    _webhook(c, _texto(tel, "Ya está")); respuestas.append(_ultimo(app, tel))
    _webhook(c, _boton(tel, token))
    bd.execute("UPDATE whatsapp_pendientes SET desde = now() - interval '31 minutes' WHERE telefono = %s", (tel,))
    _webhook(c, _texto(tel, "Llegó el hilo")); respuestas.append(_ultimo(app, tel))
    _webhook(c, _boton("56999999999", token)); respuestas.append(_ultimo(app, "56999999999"))
    abierta = bd.execute("SELECT resuelta_en FROM incidencias WHERE id = %s", (inc,)).fetchone()["resuelta_en"] is None
    with bd.transaction(force_rollback=True):
        bd.execute("DELETE FROM capacidades_rol WHERE capacidad = 'resolver_incidencias'")
        sin_capacidad = bd.execute("SELECT pedir_comentario(%s, %s) AS t", (token, tel)).fetchone()["t"]
    assert abierta and respuestas[0] == "Listo, la incidencia sigue abierta."
    assert respuestas[1].startswith("No hay ninguna incidencia esperando") and respuestas[2].startswith("No hay ninguna")
    assert respuestas[3] == "Este aviso no fue enviado a este número." and sin_capacidad == "Tu perfil ya no resuelve incidencias."
    estado["segunda"] = inc
    evidencia["obtenido"] = "sigue abierta; respuestas: " + " | ".join(respuestas + [sin_capacidad])


def test_incidencia_visible_en_orden_y_mi_trabajo(sesiones, evidencia):
    """CP-WSP-06 · La incidencia y su comentario se ven en la orden y en Mi trabajo
    Datos: detalle de la orden vista por ventas; Mi trabajo de lmunoz; coordinación intenta resolver desde la web sin comentario y luego con uno.
    Esperado: el detalle lista las incidencias con lo que reportó el operario y, la resuelta, con quién, vía y comentario; sin comentario responde 422; con comentario la etapa de lmunoz muestra quién la resolvió y cómo."""
    det = sesiones("ventas").get(f"/api/ordenes/{estado['orden']}").json()
    resuelta = next(i for i in det["incidencias"] if i["id"] == estado["incidencia"])
    assert resuelta["motivo"] == "Se cortó el hilo de la bordadora 2" and resuelta["categoria"] == "maquina"
    assert resuelta["via"] == "whatsapp" and resuelta["comentario"].startswith("Se cambió el hilo") and resuelta["resuelta_por"]
    c = sesiones("coordinacion")
    assert c.post(f"/api/incidencias/{estado['segunda']}/resolver", json={"comentario": "ok"}).status_code == 422
    r = c.post(f"/api/incidencias/{estado['segunda']}/resolver", json={"comentario": "Bodega entregó 2 conos de hilo dorado"})
    assert r.status_code == 200 and r.json()["via"] == "web"
    assert c.post(f"/api/incidencias/{estado['segunda']}/resolver", json={"comentario": "otra vez"}).status_code == 409
    etapa = next(e for e in sesiones("lmunoz").get("/api/mi-trabajo").json()["asignadas"] if e["id"] == estado["etapa"])
    assert etapa["estado"] == "pausada" and etapa["incidencia"]["comentario"] == "Bodega entregó 2 conos de hilo dorado"
    assert etapa["incidencias"] >= 2
    evidencia["obtenido"] = (f"detalle: {len(det['incidencias'])} incidencias, la de WhatsApp con «{resuelta['comentario']}»; "
                             f"sin comentario 422, con comentario 200, repetir 409; Mi trabajo: «{etapa['incidencia']['comentario']}» "
                             f"por {etapa['incidencia']['resuelta_por']}")


class _Caido(Proveedor):
    nombre = "caido"

    async def enviar_plantilla(self, telefono, plantilla, parametros, token):
        raise ErrorEnvio("HTTP 503: servicio no disponible")


def test_despachador_reintenta(app, bd, evidencia):
    """CP-WSP-07 · Si WhatsApp falla, el aviso se reintenta y no se pierde
    Datos: un aviso pendiente y un proveedor que siempre responde 503; se despacha 5 veces adelantando la hora del reintento.
    Esperado: tras el 1.er fallo queda pendiente con reintento en 1 minuto; tras el 5.º queda «fallida» con el error; un proveedor sano lo envía si vuelve a quedar pendiente."""
    with bd.transaction():
        bd.execute("SELECT encolar_notificacion('orden_lista', -7, '[\"OT-PRUEBA\", \"Cliente\"]'::jsonb)")
    n = bd.execute("SELECT id FROM notificaciones WHERE referencia_id = -7 AND evento = 'orden_lista' ORDER BY id LIMIT 1").fetchone()["id"]
    bd.execute("UPDATE notificaciones SET proximo_intento = now() + interval '1 hour' WHERE estado = 'pendiente' AND id <> %s", (n,))
    asyncio.run(despachar_una_vez(app.state.pool, _Caido()))
    f1 = bd.execute("SELECT estado, intentos, proximo_intento - now() AS espera FROM notificaciones WHERE id = %s", (n,)).fetchone()
    for _ in range(4):
        bd.execute("UPDATE notificaciones SET proximo_intento = now() WHERE id = %s", (n,))
        asyncio.run(despachar_una_vez(app.state.pool, _Caido()))
    f5 = bd.execute("SELECT estado, intentos, error FROM notificaciones WHERE id = %s", (n,)).fetchone()
    assert f1["estado"] == "pendiente" and f1["intentos"] == 1 and 50 < f1["espera"].total_seconds() <= 60
    assert f5["estado"] == "fallida" and f5["intentos"] == 5 and "503" in f5["error"]
    bd.execute("UPDATE notificaciones SET estado = 'pendiente', proximo_intento = now() WHERE id = %s", (n,))
    asyncio.run(despachar_una_vez(app.state.pool, app.state.whatsapp))
    final = bd.execute("SELECT estado FROM notificaciones WHERE id = %s", (n,)).fetchone()["estado"]
    bd.execute("DELETE FROM notificaciones WHERE referencia_id = -7")
    bd.execute("UPDATE notificaciones SET proximo_intento = now() WHERE estado = 'pendiente'")
    assert final == "enviada"
    evidencia["obtenido"] = f"1.er fallo: pendiente, reintento en {int(f1['espera'].total_seconds())} s; 5.º: {f5['estado']} «{f5['error']}»; proveedor sano: {final}"


def test_otros_eventos_una_sola_vez(bd, evidencia):
    """CP-WSP-08 · Diseño por revisar, orden atrasada y orden lista se avisan una sola vez a quien corresponde
    Datos: (dentro de una transacción que se deshace) ventas registra un diseño; una orden abierta vence ayer y se revisan atrasos dos veces; se completa la última etapa de una orden.
    Esperado: diseño → administración (revisar_diseno); atraso → coordinación y administración, y la 2.ª revisión no repite; orden lista → coordinación y administración (ventas no dio su teléfono)."""
    def quienes(evento, ref):
        return [f["identificador"] for f in bd.execute(
            """SELECT u.identificador FROM notificaciones n JOIN usuarios u ON u.id = n.usuario_id
               WHERE n.evento = %s AND n.referencia_id = %s ORDER BY 1""", (evento, ref)).fetchall()]
    with bd.transaction(force_rollback=True):
        ventas = bd.execute("SELECT id FROM usuarios WHERE identificador = 'ventas'").fetchone()["id"]
        admin = bd.execute("SELECT id FROM usuarios WHERE identificador = 'admin'").fetchone()["id"]
        orden = bd.execute("""SELECT o.id FROM ordenes_trabajo o WHERE o.cierre IS NULL AND o.codigo NOT LIKE 'VOL-%'
                              AND EXISTS (SELECT 1 FROM etapas_orden e WHERE e.orden_id = o.id)
                              AND NOT EXISTS (SELECT 1 FROM etapas_orden e WHERE e.orden_id = o.id AND e.estado <> 'pendiente')
                              ORDER BY o.id LIMIT 1""").fetchone()["id"]
        diseno = bd.execute("SELECT registrar_diseno(%s, %s, 'Versión de prueba', NULL) AS id", (orden, ventas)).fetchone()["id"]
        a_diseno = quienes("diseno_por_revisar", diseno)
        bd.execute("UPDATE ordenes_trabajo SET fecha_compromiso = current_date - 1 WHERE id = %s", (orden,))
        primera = bd.execute("SELECT encolar_atrasadas() AS n").fetchone()["n"]
        segunda = bd.execute("SELECT encolar_atrasadas() AS n").fetchone()["n"]
        a_atraso = quienes("orden_atrasada", orden)
        etapas = bd.execute("SELECT id, estado FROM etapas_orden WHERE orden_id = %s ORDER BY posicion", (orden,)).fetchall()
        bd.execute("UPDATE etapas_orden SET estado = 'completada' WHERE id = ANY(%s)", ([e["id"] for e in etapas[:-1]],))
        bd.execute("UPDATE etapas_orden SET estado = 'en_proceso' WHERE id = %s", (etapas[-1]["id"],))
        bd.execute("UPDATE disenos SET estado = 'aprobado', revisado_por = %s, revisado_en = now() WHERE orden_id = %s AND estado = 'pendiente'", (admin, orden))
        bd.execute("SELECT cambiar_estado_etapa(%s, 'completada', %s)", (etapas[-1]["id"], admin))
        a_lista = quienes("orden_lista", orden)
    assert a_diseno == ["admin"]
    assert a_atraso == ["admin", "coordinacion"] and primera >= 2 and segunda == 0
    assert a_lista == ["admin", "coordinacion"]
    evidencia["obtenido"] = f"diseño → {a_diseno}; atraso → {a_atraso} (1.ª revisión {primera}, 2.ª {segunda}); lista → {a_lista}"


def test_permisos_y_reanudacion(sesiones, bd, evidencia):
    """CP-WSP-09 · Solo coordinación y administración resuelven; reanudar cierra la incidencia sin comentario
    Datos: lmunoz (operación) intenta resolver por la web; luego reanuda la etapa con una incidencia abierta.
    Esperado: 403 para operación; al reanudar la incidencia queda cerrada «al reanudar», sin comentario, y deja de avisar."""
    s = sesiones("lmunoz")
    r = s.post(f"/api/etapas/{estado['etapa']}/transicion", json={"estado": "en_proceso"})
    r = s.post(f"/api/etapas/{estado['etapa']}/transicion", json={"estado": "pausada", "motivo": "Revisar tensión", "categoria": "calidad"})
    inc = bd.execute("SELECT id FROM incidencias WHERE evento_id = %s", (r.json()["evento_id"],)).fetchone()["id"]
    prohibido = s.post(f"/api/incidencias/{inc}/resolver", json={"comentario": "Lo arreglé yo"})
    s.post(f"/api/etapas/{estado['etapa']}/transicion", json={"estado": "en_proceso"})
    fila = bd.execute("SELECT via, comentario, resuelta_en FROM incidencias WHERE id = %s", (inc,)).fetchone()
    assert prohibido.status_code == 403
    assert fila["via"] == "reanudacion" and fila["comentario"] is None and fila["resuelta_en"]
    evidencia["obtenido"] = f"operación: {prohibido.status_code} «{prohibido.json()['detail']}»; al reanudar: vía {fila['via']}, sin comentario"

"""Qué se puede hacer con una etapa: lo que la pantalla ofrece es exactamente lo que la base acepta (ADR 0001)."""

import psycopg

# Acción ofrecida → estado al que lleva la etapa en cambiar_estado_etapa().
TRANSICION = {"iniciar": "en_proceso", "reanudar": "en_proceso", "completar": "completada", "detener": "pausada"}


def test_accion_ofrecida_si_y_solo_si_se_acepta(uris, demo_cargada, bd, evidencia):
    """CP-ETA-01 · Lo que se ofrece en pantalla es lo que la base acepta, y con el mismo mensaje
    Datos: todas las etapas de la demostración × todas las personas activas × cada cambio de estado (iniciar, reanudar, completar, detener), cada intento dentro de un punto de guardado que se deshace.
    Esperado: la acción se ofrece sin impedimento ⇔ cambiar_estado_etapa() la acepta; con impedimento, el rechazo trae el mismo mensaje; sin permiso, la acción no se ofrece y se rechaza."""
    # Sin las 20.000 etapas de la prueba de volumen (órdenes VOL-…, CP-CAR-03): son todas iguales y harían
    # del recorrido un millón de llamadas.
    etapas = bd.execute("""SELECT e.id, e.estado FROM etapas_orden e JOIN ordenes_trabajo o ON o.id = e.orden_id
                           WHERE o.codigo NOT LIKE 'VOL-%' ORDER BY e.id""").fetchall()
    personas = [r["id"] for r in bd.execute("SELECT id FROM usuarios WHERE activo ORDER BY id").fetchall()]
    revisadas = aceptadas = con_impedimento = 0
    diferencias: list[str] = []
    with psycopg.connect(uris["propietario"], autocommit=False, options="-c search_path=kotoduo") as c:
        for e in etapas:
            for actor in personas:
                ofrecidas = {a["accion"]: a["impedimento"] for a in
                             c.execute("SELECT acciones_etapa(%s, %s)", (e["id"], actor)).fetchone()[0]}
                for accion, estado in TRANSICION.items():
                    c.execute("SAVEPOINT intento")
                    try:
                        c.execute("SELECT cambiar_estado_etapa(%s, %s, %s, 'motivo de prueba')", (e["id"], estado, actor))
                        rechazo = None
                    except psycopg.Error as err:
                        rechazo = err.diag.message_primary
                    c.execute("ROLLBACK TO SAVEPOINT intento")
                    revisadas += 1
                    # Iniciar y reanudar llevan al mismo estado: cada una corresponde a un estado de partida.
                    if accion not in ofrecidas and accion in ("iniciar", "reanudar") and \
                            (accion == "iniciar") != (e["estado"] == "pendiente"):
                        continue
                    if accion in ofrecidas and ofrecidas[accion] is None:
                        aceptadas += 1
                        if rechazo is not None:
                            diferencias.append(f"etapa {e['id']} actor {actor}: se ofrece {accion} y se rechaza «{rechazo}»")
                    elif accion in ofrecidas:
                        con_impedimento += 1
                        if rechazo != ofrecidas[accion]:
                            diferencias.append(f"etapa {e['id']} actor {actor}: {accion} avisa «{ofrecidas[accion]}» y responde «{rechazo}»")
                    elif rechazo is None:
                        diferencias.append(f"etapa {e['id']} actor {actor}: {accion} no se ofrece y se acepta")
        c.rollback()
    assert not diferencias, "; ".join(diferencias[:5])
    assert aceptadas and con_impedimento
    evidencia["obtenido"] = (f"{revisadas} intentos sobre {len(etapas)} etapas y {len(personas)} personas: "
                             f"{aceptadas} ofrecidas y aceptadas, {con_impedimento} con impedimento y mismo mensaje, 0 diferencias")


def test_etapa_bloqueada_llega_con_su_bloqueo(sesiones, evidencia):
    """CP-ETA-02 · La etapa bloqueada por diseño llega con su bloqueo y la acción deshabilitada
    Datos: detalle de OT-2026-0102 (diseño aún sin aprobar) visto por coordinación.
    Esperado: la primera etapa disponible tiene bloqueo de causa "diseno", e «iniciar» se ofrece con ese mismo mensaje como impedimento."""
    c = sesiones("coordinacion")
    o = c.get("/api/ordenes", params={"q": "OT-2026-0102"}).json()[0]
    e = next(x for x in c.get(f"/api/ordenes/{o['id']}").json()["etapas"] if x["disponible"])
    assert e["bloqueo"]["causa"] == "diseno"
    assert e["acciones"] == [{"accion": "iniciar", "impedimento": e["bloqueo"]["mensaje"]}]
    evidencia["obtenido"] = f"«{e['actividad']}»: bloqueo {e['bloqueo']['causa']} «{e['bloqueo']['mensaje']}»; acciones {e['acciones']}"


def test_quien_no_opera_no_recibe_acciones(sesiones, evidencia):
    """CP-ETA-03 · Quien no opera la etapa ve su estado, pero no acciones
    Datos: detalle de OT-2026-0101 visto por ventas y por coordinación.
    Esperado: ventas recibe cada etapa con acciones vacías; coordinación recibe al menos una acción en la etapa en proceso."""
    o = sesiones("ventas").get("/api/ordenes", params={"q": "OT-2026-0101"}).json()[0]
    ven = sesiones("ventas").get(f"/api/ordenes/{o['id']}").json()["etapas"]
    coo = sesiones("coordinacion").get(f"/api/ordenes/{o['id']}").json()["etapas"]
    assert all(e["acciones"] == [] for e in ven)
    en_proceso = [e for e in coo if e["estado"] == "en_proceso"]
    assert en_proceso and all(e["acciones"] for e in en_proceso)
    evidencia["obtenido"] = (f"ventas: {len(ven)} etapas sin acciones; coordinación en «{en_proceso[0]['actividad']}»: "
                             + ", ".join(a["accion"] for a in en_proceso[0]["acciones"]))

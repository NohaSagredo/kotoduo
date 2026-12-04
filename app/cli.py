"""Tareas de operación.

    python -m app.cli crear-admin --identificador admin --nombre "Administración"
    python -m app.cli demo            # catálogo + usuarios + órdenes de ejemplo

Usa DATABASE_URL (cuenta kotoduo_app). La contraseña del administrador se pide por
consola o se lee de KOTODUO_ADMIN_PASSWORD; nunca se escribe en el código.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
import getpass
import os
from pathlib import Path
import sys

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .imagenes import procesar
from .security import hash_password

DEMO_PASSWORD_ENV = "KOTODUO_DEMO_PASSWORD"
# Las cuentas de ejemplo usan "demo" si no se define otra. Son solo para probar la app:
# en producción no se cargan (se crea el administrador con crear-admin, que exige 10 caracteres).
DEMO_PASSWORD_DEFECTO = "demo"
DEMO_ARCHIVOS = Path(__file__).parent / "demo"  # imágenes de diseño ficticias

# Personas ficticias para la demostración.
USUARIOS = [
    ("admin", "Administración Kotoduo", "administracion", None),
    ("coordinacion", "Paula Rivas", "coordinacion", None),
    ("ventas", "Tomás Vera", "ventas", None),
    ("diseno", "Camila Soto", "diseno", "DIS"),
    ("lmunoz", "Luis Muñoz", "operacion", "BOR"),
    ("aperez", "Ana Pérez", "operacion", "SUB"),
    ("dlagos", "Diego Lagos", "operacion", "IMP"),
    ("rjara", "Rosa Jara", "operacion", "TER"),
]


def conectar() -> psycopg.Connection:
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("Definir DATABASE_URL")
    return psycopg.connect(url, row_factory=dict_row, options="-c search_path=kotoduo")


def pedir_password(variable: str, etiqueta: str) -> str:
    valor = os.environ.get(variable) or getpass.getpass(f"{etiqueta} (mín. 10 caracteres): ")
    if len(valor) < 10:
        sys.exit("La contraseña debe tener al menos 10 caracteres")
    return valor


def crear_admin(identificador: str, nombre: str) -> None:
    password = pedir_password("KOTODUO_ADMIN_PASSWORD", "Contraseña del administrador")
    with conectar() as conn:
        conn.execute(
            """INSERT INTO usuarios (identificador, nombre, password_hash, rol_id)
               SELECT %s, %s, %s, id FROM roles WHERE codigo = 'administracion'""",
            (identificador, nombre, hash_password(password)))
    print(f"Administrador '{identificador}' creado.")


def _orden(conn, u, codigo, cliente, descripcion, dias, tipo, lineas, prioridad="normal"):
    tipo_fila = conn.execute("SELECT id, requiere_diseno FROM tipos_trabajo WHERE codigo = %s",
                             (tipo,)).fetchone() if tipo else None
    oid = conn.execute(
        """INSERT INTO ordenes_trabajo (codigo, cliente, descripcion, fecha_compromiso, creada_por,
                                        tipo_trabajo_id, requiere_diseno, prioridad)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (codigo, cliente, descripcion, date.today() + timedelta(days=dias), u["ventas"],
         tipo_fila["id"] if tipo_fila else None, tipo_fila["requiere_diseno"] if tipo_fila else True, prioridad),
    ).fetchone()["id"]
    for producto, cantidad, specs in lineas:
        conn.execute("INSERT INTO lineas_orden (orden_id, producto, cantidad, especificaciones) "
                     "VALUES (%s, %s, %s, %s)", (oid, producto, cantidad, Jsonb(specs)))
    if tipo_fila:
        conn.execute("""INSERT INTO etapas_orden (orden_id, posicion, actividad, area_id)
                        SELECT %s, posicion, actividad, area_id FROM plantilla_etapas
                        WHERE tipo_trabajo_id = %s""", (oid, tipo_fila["id"]))
    conn.execute("INSERT INTO auditoria (actor_id, accion, entidad, entidad_id, detalle) "
                 "VALUES (%s, 'crear', 'orden', %s, %s)", (u["ventas"], oid, Jsonb({"codigo": codigo, "origen": "demo"})))
    return oid


def _asignar(conn, oid, por_area: dict[str, int]):
    for area, persona in por_area.items():
        conn.execute("""UPDATE etapas_orden SET responsable_id = %s
                        WHERE orden_id = %s AND area_id = (SELECT id FROM areas WHERE codigo = %s)""",
                     (persona, oid, area))


def _diseno(conn, oid, autor, descripcion, decision=None, revisor=None, obs=None, archivo=None):
    did = conn.execute("SELECT registrar_diseno(%s, %s, %s, %s) AS id",
                       (oid, autor, descripcion, "Carpeta compartida / Diseños / " + descripcion[:30])).fetchone()["id"]
    # Primero la lámina de producción y, si existe, el arte aislado (fondo transparente)
    # que el visor 3D aplica sobre el producto.
    for nombre in (archivo, "arte_" + archivo if archivo else None):
        if nombre and (DEMO_ARCHIVOS / nombre).exists():
            limpia, vista = procesar((DEMO_ARCHIVOS / nombre).read_bytes(), "image/png")
            conn.execute("SELECT adjuntar_archivo_diseno(%s, %s, %s, 'image/png', %s, %s)",
                         (did, autor, nombre, limpia, vista))
    if decision:
        conn.execute("SELECT revisar_diseno(%s, %s, %s, %s)", (did, decision, revisor, obs))


def _avanzar(conn, oid, actor, pasos):
    """pasos: lista de (posicion, estado, motivo[, categoria])."""
    for posicion, estado, motivo, *categoria in pasos:
        eid = conn.execute("SELECT id, responsable_id FROM etapas_orden WHERE orden_id = %s AND posicion = %s",
                           (oid, posicion)).fetchone()
        conn.execute("SELECT cambiar_estado_etapa(%s, %s, %s, %s, %s)",
                     (eid["id"], estado, eid["responsable_id"] or actor, motivo, categoria[0] if categoria else None))


def _nota(conn, oid, autor, texto):
    conn.execute("INSERT INTO notas_orden (orden_id, autor_id, texto) VALUES (%s, %s, %s)", (oid, autor, texto))


def _material(conn, oid, autor, descripcion, cantidad, disponible, posicion=None):
    etapa = conn.execute("SELECT id FROM etapas_orden WHERE orden_id = %s AND posicion = %s",
                         (oid, posicion)).fetchone()["id"] if posicion else None
    conn.execute("""INSERT INTO materiales_orden (orden_id, etapa_id, descripcion, cantidad, disponible, actualizado_por)
                    VALUES (%s, %s, %s, %s, %s, %s)""", (oid, etapa, descripcion, cantidad, disponible, autor))


def _producir(conn, oid, posicion, registros):
    """registros: lista de (buenas, merma, nota) sobre la etapa en proceso."""
    etapa = conn.execute("SELECT id, responsable_id FROM etapas_orden WHERE orden_id = %s AND posicion = %s",
                         (oid, posicion)).fetchone()
    for buenas, merma, nota in registros:
        conn.execute("SELECT registrar_produccion(%s, %s, %s, %s, %s)",
                     (etapa["id"], etapa["responsable_id"], buenas, merma, nota))


def demo() -> None:
    password = os.environ.get(DEMO_PASSWORD_ENV) or DEMO_PASSWORD_DEFECTO
    with conectar() as conn:
        if conn.execute("SELECT 1 FROM usuarios LIMIT 1").fetchone():
            sys.exit("La base ya tiene usuarios; la carga de demostración solo se usa en una base vacía.")
        areas = {f["codigo"]: f["id"] for f in conn.execute("SELECT id, codigo FROM areas")}
        if not areas:
            sys.exit("Faltan las áreas: aplicar database/migrations/004_catalogo_base.sql")

        hash_comun = hash_password(password)
        u = {}
        for ident, nombre, rol, area in USUARIOS:
            u[ident] = conn.execute(
                """INSERT INTO usuarios (identificador, nombre, password_hash, rol_id, area_id)
                   SELECT %s, %s, %s, id, %s FROM roles WHERE codigo = %s RETURNING id""",
                (ident, nombre, hash_comun, areas.get(area) if area else None, rol)).fetchone()["id"]

        coord = u["coordinacion"]
        equipo = {"BOR": u["lmunoz"], "SUB": u["aperez"], "IMP": u["dlagos"], "TER": u["rjara"],
                  "CON": u["aperez"], "GRA": u["dlagos"], "INS": u["dlagos"], "DES": u["rjara"]}

        # 1. Bordado en curso: diseño aprobado, primera etapa lista, bordando.
        o1 = _orden(conn, u, "OT-2026-0101", "Colegio San José", "Poleras piqué con escudo bordado al pecho",
                    3, "BORDADO", [("Polera piqué azul marino", 60, {"talla": "S a XL", "bordado": "Escudo 8 cm, pecho izquierdo", "hilos": "Blanco y amarillo"})],
                    prioridad="urgente")
        _asignar(conn, o1, equipo)
        _material(conn, o1, coord, "Poleras piqué azul marino", "60 u", True)
        _material(conn, o1, coord, "Hilo amarillo y blanco", "2 conos c/u", True, 10)
        _diseno(conn, o1, u["diseno"], "Escudo institucional v1", "rechazado", u["diseno"], "El escudo supera 8 cm; reducir y ajustar color del borde.", "escudo_v1.png")
        _diseno(conn, o1, u["diseno"], "Escudo institucional v2 (8 cm)", "aprobado", u["diseno"], archivo="escudo_v2.png")
        _avanzar(conn, o1, coord, [(10, "en_proceso", None), (10, "completada", None), (20, "en_proceso", None)])
        _producir(conn, o1, 20, [(20, 0, None), (15, 2, "Rotura de hilo en la aguja 3")])
        _nota(conn, o1, u["lmunoz"], "Cambié la aguja 3; la bordadora quedó funcionando bien.")

        # 2. Sublimación esperando aprobación del diseño.
        o2 = _orden(conn, u, "OT-2026-0102", "Club Deportivo Andes", "Camisetas de fútbol sublimadas con número",
                    7, "SUBLIMACION", [("Camiseta deportiva", 22, {"talla": "M (10), L (12)", "números": "1 al 22"}),
                                       ("Camiseta arquero", 3, {"talla": "L", "color": "Verde"})])
        _asignar(conn, o2, equipo)
        # La primera etapa queda sin responsable: la operaria de Sublimación puede tomarla.
        conn.execute("UPDATE etapas_orden SET responsable_id = NULL WHERE orden_id = %s AND posicion = 10", (o2,))
        _material(conn, o2, coord, "Camisetas poliéster dry-fit blancas", "25 u", True)
        _material(conn, o2, coord, "Papel de sublimación", "1 rollo", False, 10)
        _diseno(conn, o2, u["ventas"], "Camiseta local, franjas rojas", archivo="camiseta_andes.png")
        _nota(conn, o2, u["ventas"], "El club pide el mismo rojo de la camiseta del año pasado (Pantone 186 C).")

        # 3. Letrero detenido por un impedimento.
        o3 = _orden(conn, u, "OT-2026-0103", "Café Central", "Letrero frontal impreso y laminado 2 x 1 m",
                    1, "LETRERO", [("Letrero lona 2 x 1 m", 1, {"material": "Lona front 13 oz", "terminación": "Laminado mate"})],
                    prioridad="urgente")
        _asignar(conn, o3, equipo)
        _material(conn, o3, coord, "Lona front 13 oz", "2,2 m", True)
        _diseno(conn, o3, u["diseno"], "Logo café y horario", "aprobado", u["diseno"], archivo="letrero_cafe.png")
        _avanzar(conn, o3, coord, [(10, "en_proceso", None), (10, "pausada", "Falta tinta negra; se pidió reposición al proveedor", "insumos")])
        _nota(conn, o3, coord, "El proveedor confirma la tinta negra para mañana a las 10:00.")

        # 4. Grabado con diseño rechazado: no puede producirse.
        o4 = _orden(conn, u, "OT-2026-0104", "Municipalidad de Temuco", "Placas de reconocimiento grabadas",
                    10, "GRABADO", [("Placa acrílico 20 x 15 cm", 12, {"texto": "Nombre y cargo según planilla", "fuente": "Serif"})])
        _asignar(conn, o4, equipo)
        _material(conn, o4, coord, "Acrílico transparente 3 mm", "12 placas", False)
        _diseno(conn, o4, u["diseno"], "Placa con escudo municipal", "rechazado", u["diseno"],
                "Falta confirmar la lista de nombres; ventas debe pedirla.", "placa_municipal.png")

        # 5. Confección terminada (no requiere diseño).
        o5 = _orden(conn, u, "OT-2026-0105", "Fundación Raíces", "Delantales de cocina sin estampado",
                    -2, "CONFECCION", [("Delantal gabardina", 15, {"color": "Negro", "bolsillo": "Frontal"})])
        _asignar(conn, o5, equipo)
        pasos = []
        for pos in (10, 20, 30, 40):
            pasos += [(pos, "en_proceso", None), (pos, "completada", None)]
        _avanzar(conn, o5, coord, pasos)

        # 6. Pedido recién ingresado sin ruta definida.
        _orden(conn, u, "OT-2026-0106", "Emprendimiento Lana Sur", "Pendones roller para feria",
               14, None, [("Pendón roller 80 x 200 cm", 2, {"impresión": "Full color"})])

    print("Datos de demostración cargados. Cuentas:", ", ".join(i for i, *_ in USUARIOS))


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("crear-admin")
    a.add_argument("--identificador", required=True)
    a.add_argument("--nombre", required=True)
    sub.add_parser("demo")
    args = p.parse_args()
    if args.cmd == "crear-admin":
        crear_admin(args.identificador, args.nombre)
    else:
        demo()


if __name__ == "__main__":
    main()

"""Levanta Kotoduo en este equipo sin Docker.

    uv run python scripts/servidor_local.py            # http://127.0.0.1:8000
    uv run python scripts/servidor_local.py --reiniciar  # borra la base local y la crea de nuevo

Usa un PostgreSQL 16 embebido (pgserver) con datos en ~/.local/share/kotoduo/pgdata, aplica las
migraciones con el usuario propietario, conecta la API con la cuenta kotoduo_app y,
si la base está vacía, carga los datos de demostración y su historial (database/demo/historico.sql).
La contraseña de las cuentas demo es "demo", o la definida en KOTODUO_DEMO_PASSWORD.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import pgserver  # noqa: E402
from pgserver.postgres_server import POSTGRES_BIN_PATH  # noqa: E402
import psycopg  # noqa: E402
from psycopg.conninfo import make_conninfo  # noqa: E402
import uvicorn  # noqa: E402

# pgserver no admite espacios en la ruta de datos; para que funcione aunque la carpeta
# del proyecto los tenga, la base local vive fuera de ella.
DATOS = Path(os.environ.get("KOTODUO_DATOS_LOCALES", Path.home() / ".local" / "share" / "kotoduo" / "pgdata"))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--reiniciar", action="store_true", help="eliminar la base local antes de iniciar")
    p.add_argument("--puerto", type=int, default=8000)
    p.add_argument("--host", default="127.0.0.1", help="0.0.0.0 para probar desde un teléfono en la misma red")
    p.add_argument("--acceso-rapido", action="store_true",
                   help="presentaciones: tarjetas en el ingreso para entrar con cada cuenta de demostración")
    args = p.parse_args()

    if args.reiniciar and DATOS.exists():
        # Se detiene con pg_ctl y no con pgserver: este guarda en caché la instancia y, tras
        # borrar el directorio, devolvía un servidor ya detenido (hallazgo DISC-06).
        if (DATOS / "postmaster.pid").exists():
            subprocess.run([str(POSTGRES_BIN_PATH / "pg_ctl"), "-D", str(DATOS), "-w", "-m", "fast", "stop"],
                           check=False, capture_output=True)
        shutil.rmtree(DATOS)
        print("Base local eliminada.")

    if " " in str(DATOS):
        sys.exit(f"La ruta de datos no puede tener espacios: {DATOS}. Defina KOTODUO_DATOS_LOCALES.")
    DATOS.parent.mkdir(parents=True, exist_ok=True)
    srv = pgserver.get_server(DATOS, cleanup_mode="stop")
    base = srv.get_uri()
    with psycopg.connect(base, autocommit=True) as c:
        if not c.execute("SELECT 1 FROM pg_database WHERE datname = 'kotoduo'").fetchone():
            c.execute("CREATE DATABASE kotoduo")
    propietario = make_conninfo(base, dbname="kotoduo")
    app_uri = make_conninfo(propietario, user="kotoduo_app")

    with psycopg.connect(propietario, autocommit=True) as c:
        existe = c.execute("SELECT 1 FROM pg_namespace WHERE nspname = 'kotoduo'").fetchone()
        if not existe:
            for archivo in sorted((RAIZ / "database" / "migrations").glob("*.sql")):
                print("Aplicando", archivo.name)
                c.execute(archivo.read_text(encoding="utf-8"))
            c.execute("ALTER ROLE kotoduo_app WITH LOGIN")

    os.environ["DATABASE_URL"] = app_uri
    # Sin Meta configurado, los avisos por WhatsApp se ven en #/whatsapp-simulador (cuenta admin).
    os.environ.setdefault("WHATSAPP_PROVEEDOR", "simulado")
    os.environ.setdefault("COOKIE_SECURE", "false")  # HTTP local; en producción va detrás de HTTPS
    if args.acceso_rapido:
        os.environ["KOTODUO_ACCESO_RAPIDO"] = "1"
        print("Acceso rápido activado: el ingreso muestra las cuentas de demostración.")
    with psycopg.connect(app_uri) as c:
        vacia = c.execute("SELECT count(*) FROM kotoduo.usuarios").fetchone()[0] == 0
    if vacia:
        from app import cli
        cli.demo()
        # Semanas anteriores ya cerradas, para que "Indicadores" muestre tendencias (datos sintéticos).
        with psycopg.connect(propietario, autocommit=True) as c:
            c.execute((RAIZ / "database" / "demo" / "historico.sql").read_text(encoding="utf-8"))
        print("Historial de demostración cargado.")

    print(f"\nKotoduo disponible en http://{args.host}:{args.puerto}  (Ctrl+C para detener)\n")
    uvicorn.run("app.main:crear_app", factory=True, host=args.host, port=args.puerto, log_level="info", ws="none")


if __name__ == "__main__":
    main()

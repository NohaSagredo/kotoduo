"""Compara los indicadores del piloto con la línea base medida antes de usar Kotoduo.

    DATABASE_URL=postgresql://kotoduo_app:...@localhost/kotoduo \\
    uv run python scripts/comparar_piloto.py \\
        --periodo "Semana 1:2027-01-04:2027-01-10" --periodo "Semana 2:2027-01-11:2027-01-17" \\
        --linea-base piloto/linea_base.csv --consultas piloto/consultas.csv > piloto/resultado.md

Las cifras de cada período salen de la base de datos con el mismo cálculo de la vista
Indicadores (app.routers.indicadores.calcular). Lo que el sistema no puede saber se mide a mano
(docs/PILOTO.md) y entra como CSV con separador ";":

    linea_base.csv   indicador;valor            (claves de INDICADORES y "consultas_dia")
    consultas.csv    fecha;cantidad             (lo que anota la encargada cada día del piloto)

Escribe una tabla Markdown con la línea base, cada período y la diferencia del último período
contra la línea base, indicando para cada indicador si subir es mejor o peor.
"""

from __future__ import annotations

import argparse
import csv
from datetime import date, datetime, time, timedelta
import os
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import psycopg  # noqa: E402
from psycopg.rows import dict_row  # noqa: E402

from app.routers.indicadores import calcular  # noqa: E402

ZONA = ZoneInfo("America/Santiago")
# clave: (nombre, unidad, True si subir es mejor)
INDICADORES = {
    "entregadas": ("Órdenes entregadas", "", True),
    "cumplimiento": ("Entregas a tiempo", "%", True),
    "dias_promedio": ("Días promedio de una orden", "días", False),
    "espera_h": ("Espera promedio entre etapas", "h", False),
    "tasa_merma": ("Merma", "%", False),
    "detenciones": ("Detenciones registradas", "", None),  # más registros puede ser mejor visibilidad
    "consultas_dia": ("Consultas a la encargada por día", "", False),
}


def _periodo(texto: str) -> tuple[str, date, date]:
    try:
        nombre, desde, hasta = texto.rsplit(":", 2)
        return nombre, date.fromisoformat(desde), date.fromisoformat(hasta)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"«{texto}»: usa NOMBRE:AAAA-MM-DD:AAAA-MM-DD") from e


def _csv(ruta: Path) -> list[list[str]]:
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        filas = [f for f in csv.reader(f, delimiter=";") if f and any(c.strip() for c in f)]
    return filas[1:] if filas and not _numero(filas[0][-1]) else filas


def _numero(texto: str) -> float | None:
    try:
        return float(texto.strip().replace(",", "."))
    except ValueError:
        return None


def medir(conn: psycopg.Connection, desde: date, hasta: date, consultas: dict[date, float]) -> dict:
    datos = calcular(conn, datetime.combine(desde, time.min, ZONA), datetime.combine(hasta, time.max, ZONA))
    r = datos["resumen"]
    etapas = sum(a["etapas"] for a in datos["por_area"])
    espera = (sum(a["espera_h"] * a["etapas"] for a in datos["por_area"]) / etapas) if etapas else None
    dias = [desde + timedelta(n) for n in range((hasta - desde).days + 1)]
    anotados = [consultas[d] for d in dias if d in consultas]
    return {"entregadas": r["entregadas"], "cumplimiento": r["cumplimiento"], "dias_promedio": r["dias_promedio"],
            "espera_h": round(espera, 1) if espera is not None else None, "tasa_merma": r["tasa_merma"],
            "detenciones": r["detenciones"],
            "consultas_dia": round(sum(anotados) / len(anotados), 1) if anotados else None}


def _fmt(v: float | None, unidad: str) -> str:
    if v is None:
        return "—"
    texto = f"{v:g}".replace(".", ",")
    return f"{texto} {unidad}".strip() if unidad not in ("%",) else f"{texto} %"


def _diferencia(base: float | None, actual: float | None, sube_mejor: bool | None) -> str:
    if base is None or actual is None:
        return "—"
    d = round(actual - base, 1)
    if d == 0:
        return "sin cambio"
    signo = "+" if d > 0 else "−"
    juicio = "" if sube_mejor is None else (" ✅ mejora" if (d > 0) == sube_mejor else " ⚠️ empeora")
    return f"{signo}{abs(d):g}".replace(".", ",") + juicio


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--periodo", type=_periodo, action="append", required=True,
                   help='"NOMBRE:DESDE:HASTA" (fechas incluidas); se puede repetir')
    p.add_argument("--linea-base", type=Path, help="CSV indicador;valor medido antes del piloto")
    p.add_argument("--consultas", type=Path, help="CSV fecha;cantidad de consultas anotadas por la encargada")
    args = p.parse_args()

    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("Definir DATABASE_URL (la misma cuenta kotoduo_app de la API)")
    base = {k: _numero(v) for k, v in _csv(args.linea_base)} if args.linea_base else {}
    desconocidas = set(base) - set(INDICADORES)
    if desconocidas:
        sys.exit(f"Indicadores desconocidos en la línea base: {', '.join(sorted(desconocidas))}")
    consultas = {date.fromisoformat(f): _numero(n) for f, n in _csv(args.consultas)} if args.consultas else {}

    with psycopg.connect(url, row_factory=dict_row, options="-c search_path=kotoduo") as conn:
        medidas = [(nombre, desde, hasta, medir(conn, desde, hasta, consultas)) for nombre, desde, hasta in args.periodo]

    ultimo = medidas[-1][3]
    cab = ["Indicador", "Línea base"] + [f"{n} ({d:%d-%m} a {h:%d-%m})" for n, d, h, _ in medidas] + ["Cambio vs. línea base"]
    print(f"# Resultado del piloto\n\nGenerado el {datetime.now(ZONA):%d-%m-%Y %H:%M}. "
          "Cifras del sistema calculadas igual que la vista Indicadores; línea base y consultas medidas a mano.\n")
    print("| " + " | ".join(cab) + " |")
    print("|" + "---|" * len(cab))
    for clave, (nombre, unidad, sube_mejor) in INDICADORES.items():
        fila = [nombre, _fmt(base.get(clave), unidad)] + [_fmt(m[clave], unidad) for *_, m in medidas]
        fila.append(_diferencia(base.get(clave), ultimo[clave], sube_mejor))
        print("| " + " | ".join(fila) + " |")
    print("\nLas detenciones no se juzgan: al principio suben porque se empiezan a registrar las que antes no se veían.")


if __name__ == "__main__":
    main()

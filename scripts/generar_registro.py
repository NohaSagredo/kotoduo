"""Convierte evidencia/resultados.json (generado por pytest) en docs/REGISTRO_PRUEBAS.md.

    uv run pytest && uv run python scripts/generar_registro.py
"""

from collections import Counter, defaultdict
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ORIGEN = RAIZ / "evidencia" / "resultados.json"
DESTINO = RAIZ / "docs" / "REGISTRO_PRUEBAS.md"

GRUPOS = {
    "CP-AUT": "Autenticación y sesiones",
    "CP-AUZ": "Autorización por perfil y CSRF",
    "CP-FUN": "Funcionalidad del flujo de negocio",
    "CP-BOR": "Validación de entradas y casos de borde",
    "CP-BD": "Integridad y privilegios en la base de datos",
    "CP-SEG": "Seguridad de aplicación (OWASP)",
    "CP-PRO": "Registro de producción (buenas y merma)",
    "CP-NEG": "Operación diaria: diseño con imagen, toma de trabajo, notas, prioridad, cierre, productos, ruta, materiales y detenciones",
    "CP-CON": "Concurrencia",
    "CP-CAR": "Carga, estrés y volumen",
    "CP-IND": "Indicadores de gestión",
    "CP-PRI": "Protección de datos personales (Ley 21.719)",
    "CP-MEJ": "Versión 1.2: imágenes, hoja con QR, rutas en paralelo, rutas modelo, importación, avisos, acceso y app instalable",
    "CP-ACC": "Accesibilidad WCAG 2.2 AA (sin navegador; con navegador en la E2E)",
    "CP-ETA": "Acciones de etapa: lo que se ofrece es lo que la base acepta",
    "CP-WSP": "Incidencias y avisos por WhatsApp",
}


def celda(texto: str) -> str:
    return str(texto).replace("|", "\\|").replace("\n", " ").strip() or "—"


def main() -> None:
    datos = json.loads(ORIGEN.read_text(encoding="utf-8"))
    casos = datos["casos"]
    conteo = Counter(c["resultado"] for c in casos)
    por_grupo = defaultdict(list)
    for c in casos:
        por_grupo[c["id"].rsplit("-", 1)[0]].append(c)
    sin_grupo = set(por_grupo) - set(GRUPOS)
    if sin_grupo:  # un grupo nuevo que no se agregue aquí quedaría fuera del registro sin aviso
        raise SystemExit(f"Grupos de prueba sin nombre en GRUPOS: {', '.join(sorted(sin_grupo))}")

    out = [
        "# Registro de ejecución de pruebas",
        "",
        "> Documento generado automáticamente por `scripts/generar_registro.py` a partir de "
        "`evidencia/resultados.json`. No editar a mano: volver a ejecutar las pruebas.",
        "",
        f"- **Fecha de ejecución:** {datos['ejecutado_en']}",
        f"- **Entorno:** Python {datos['entorno']['python']} · PostgreSQL {datos['entorno']['postgresql']} · "
        f"{datos['entorno']['sistema']}",
        "- **Comando:** `uv run pytest`",
        f"- **Resultado:** {conteo.get('APROBADA', 0)} aprobadas · {conteo.get('FALLIDA', 0)} fallidas · "
        f"{conteo.get('OMITIDA', 0)} omitidas · {len(casos)} ejecuciones en total",
        "",
        "Cada ejecución corresponde a una función de prueba; los casos parametrizados "
        "(matriz de permisos, valores límite) generan una ejecución por fila.",
        "",
        "## Resumen por grupo",
        "",
        "| Grupo | Ejecuciones | Aprobadas | Fallidas |",
        "|---|---:|---:|---:|",
    ]
    for prefijo, nombre in GRUPOS.items():
        g = por_grupo.get(prefijo, [])
        if g:
            ok = sum(c["resultado"] == "APROBADA" for c in g)
            out.append(f"| {prefijo} · {nombre} | {len(g)} | {ok} | {len(g) - ok} |")

    for prefijo, nombre in GRUPOS.items():
        g = por_grupo.get(prefijo, [])
        if not g:
            continue
        out += ["", f"## {prefijo} · {nombre}", "",
                "| ID | Caso | Datos | Resultado esperado | Resultado obtenido | Estado | Tiempo |",
                "|---|---|---|---|---|---|---:|"]
        for c in g:
            estado = "✅ Aprobada" if c["resultado"] == "APROBADA" else f"❌ {c['resultado'].capitalize()}"
            obtenido = c["obtenido"] or c["error"]
            out.append(f"| {c['id']} | {celda(c['titulo'])} | {celda(c['datos'])} | {celda(c['esperado'])} | "
                       f"{celda(obtenido)} | {estado} | {c['duracion_s']:.2f} s |")

    e2e_ruta = RAIZ / "evidencia" / "e2e.json"
    if e2e_ruta.exists():
        e2e = json.loads(e2e_ruta.read_text(encoding="utf-8"))
        ok = sum(x["resultado"] == "APROBADA" for x in e2e["pasos"])
        out += ["", "## CP-E2E · Interfaz con navegador real", "",
                f"- **Fecha:** {e2e['ejecutado_en']} · **Navegador:** {e2e['navegador']}",
                "- **Comando:** `uv run --script scripts/prueba_e2e.py` (con `scripts/servidor_local.py --reiniciar` en marcha)",
                f"- **Resultado:** {ok}/{len(e2e['pasos'])} pasos aprobados · errores de JavaScript: {len(e2e['errores_javascript'])}",
                "", "| ID | Caso | Resultado esperado | Resultado obtenido | Estado | Tiempo |", "|---|---|---|---|---|---:|"]
        for x in e2e["pasos"]:
            estado = "✅ Aprobada" if x["resultado"] == "APROBADA" else "❌ Fallida"
            out.append(f"| {x['id']} | {celda(x['descripcion'])} | {celda(x['esperado'])} | {celda(x['obtenido'])} | "
                       f"{estado} | {x['duracion_s']:.2f} s |")

    otros = sorted((RAIZ / "evidencia").glob("e2e-*.json"))
    if otros:
        out += ["", "### Otros navegadores", "", "Mismos pasos, cada uno con la base de demostración recién creada. "
                "WebKit de Playwright en Linux a veces pierde la pestaña de un caso al cerrarse las del anterior, "
                "o la deja sin responder; solo entonces el caso se repite (hasta dos veces) y aquí se indica.", "",
                "| Navegador | Fecha | Pasos aprobados | Errores de JavaScript | Pasos fallidos | Repetidos (pestaña perdida) |",
                "|---|---|---:|---:|---|---|"]
        for ruta in otros:
            e = json.loads(ruta.read_text(encoding="utf-8"))
            ok = sum(x["resultado"] == "APROBADA" for x in e["pasos"])
            fallidos = ", ".join(x["id"] for x in e["pasos"] if x["resultado"] != "APROBADA") or "—"
            repetidos = ", ".join(f"{x['id']} ({x['intentos']} intentos)" for x in e["pasos"] if x.get("intentos", 1) > 1) or "—"
            out.append(f"| {celda(e['navegador'])} | {e['ejecutado_en']} | {ok}/{len(e['pasos'])} | "
                       f"{len(e['errores_javascript'])} | {fallidos} | {repetidos} |")

    DESTINO.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{DESTINO.relative_to(RAIZ)}: {len(casos)} ejecuciones ({conteo.get('APROBADA', 0)} aprobadas)")


if __name__ == "__main__":
    main()

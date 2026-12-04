"""Importación de los trabajos vigentes desde la planilla Excel del taller (guardada como CSV).

Flujo: se descarga la plantilla, se completa (o se exporta el Excel actual con esas columnas), se
sube en modo prueba para ver los errores fila por fila y, cuando no hay errores, se importa. Todo
el archivo entra en una sola transacción: o se crean todas las órdenes o ninguna.

Cada fila es un producto; las filas con el mismo código forman una orden. Se aplican las mismas
validaciones que al crear una orden en pantalla (modelo OrdenNueva y reglas de la base de datos).
"""

import csv
from datetime import date, datetime
import io
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import ValidationError
import psycopg

from ..db import auditar, conexion
from ..modelos import OrdenNueva
from ..security import Usuario, requiere
from .ordenes import CREAN_ORDENES, insertar_orden

router = APIRouter(prefix="/api", tags=["importación"])

MAX_ORDENES = 500
COLUMNAS = ["codigo", "cliente", "descripcion", "fecha_compromiso", "tipo", "prioridad", "producto", "cantidad",
            "especificaciones"]
# Nombres alternativos con que suelen venir las columnas en una planilla.
SINONIMOS = {
    "codigo": {"codigo", "orden", "n orden", "no orden", "numero orden", "ot", "codigo orden"},
    "cliente": {"cliente", "empresa", "institucion"},
    "descripcion": {"descripcion", "trabajo", "detalle", "descripcion trabajo"},
    "fecha_compromiso": {"fecha compromiso", "compromiso", "fecha entrega", "entrega", "fecha"},
    "tipo": {"tipo", "tipo trabajo", "tipo de trabajo", "proceso"},
    "prioridad": {"prioridad", "urgente", "urgencia"},
    "producto": {"producto", "prenda", "articulo", "item"},
    "cantidad": {"cantidad", "cant", "unidades"},
    "especificaciones": {"especificaciones", "especificacion", "tallas", "detalle producto"},
}
PLANTILLA = [
    COLUMNAS,
    ["OT-2026-0500", "Colegio San José", "Poleras piqué con escudo bordado", "20-12-2026", "Bordado industrial",
     "normal", "Polera piqué azul marino", "40", "talla: S a XL | ubicación: pecho izquierdo"],
    ["OT-2026-0500", "Colegio San José", "Poleras piqué con escudo bordado", "20-12-2026", "Bordado industrial",
     "normal", "Polera piqué blanca", "20", "talla: M y L"],
    ["OT-2026-0501", "Café Central", "Letrero frontal impreso", "18-12-2026", "LETRERO", "urgente",
     "Letrero impreso 2 × 1 m", "1", ""],
]


def _clave(texto: str) -> str:
    """minúsculas, sin tildes ni signos: "Fecha de Entrega" → "fecha de entrega"."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", sin_tildes.lower()).strip()


class PuntoYComa(csv.excel):
    delimiter = ";"


def _decodificar(contenido: bytes) -> str:
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenido.decode("cp1252")  # Excel en Windows guarda el CSV en esta codificación


def _fecha(texto: str) -> date | None:
    texto = texto.strip()
    if not texto:
        return None
    for formato in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%m-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    raise ValueError(f"fecha «{texto}» no reconocida (usa DD-MM-AAAA)")


def _especificaciones(texto: str) -> dict:
    """"talla: S a XL | color: azul" → {"talla": "S a XL", "color": "azul"}."""
    pares = {}
    for parte in texto.split("|"):
        if ":" in parte:
            k, v = parte.split(":", 1)
            if k.strip():
                pares[k.strip()[:40]] = v.strip()[:200]
    return pares


def _leer(contenido: bytes) -> list[tuple[int, dict]]:
    texto = _decodificar(contenido)
    try:
        dialecto = csv.Sniffer().sniff(texto[:4096], delimiters=";,\t")
    except csv.Error:
        dialecto = PuntoYComa
    filas = list(csv.reader(io.StringIO(texto), dialecto))
    if not filas:
        raise HTTPException(422, "El archivo está vacío")
    cabecera = {}
    for i, nombre in enumerate(filas[0]):
        clave = _clave(nombre)
        for col, alternativas in SINONIMOS.items():
            if clave == col.replace("_", " ") or clave in alternativas:
                cabecera.setdefault(col, i)
    faltan = [c for c in ("codigo", "descripcion", "producto", "cantidad") if c not in cabecera]
    if faltan:
        raise HTTPException(422, "Faltan columnas en la planilla: " + ", ".join(faltan)
                            + ". Descarga la plantilla para ver el formato.")
    datos = []
    for n, fila in enumerate(filas[1:], start=2):
        if not any(c.strip() for c in fila):
            continue
        datos.append((n, {col: (fila[i].strip() if i < len(fila) else "") for col, i in cabecera.items()}))
    return datos


def _tipos(conn: psycopg.Connection) -> dict[str, int]:
    tipos = {}
    for t in conn.execute("SELECT id, codigo, nombre FROM tipos_trabajo WHERE activo").fetchall():
        tipos[_clave(t["codigo"])] = t["id"]
        tipos[_clave(t["nombre"])] = t["id"]
    return tipos


def _armar(conn: psycopg.Connection, filas: list[tuple[int, dict]]) -> tuple[list[dict], list[dict]]:
    """Agrupa las filas en órdenes y las valida. Devuelve (órdenes válidas, errores)."""
    tipos = _tipos(conn)
    grupos: dict[str, dict] = {}
    errores: list[dict] = []
    for n, f in filas:
        codigo = f.get("codigo", "").upper()
        if not codigo:
            errores.append({"fila": n, "mensaje": "falta el código de la orden"})
            continue
        g = grupos.setdefault(codigo, {"filas": [], "base": f, "lineas": []})
        g["filas"].append(n)
        try:
            cantidad = int(re.sub(r"[.\s]", "", f.get("cantidad", "")) or "0")
        except ValueError:
            errores.append({"fila": n, "codigo": codigo, "mensaje": f"cantidad «{f.get('cantidad')}» no es un número"})
            continue
        g["lineas"].append({"producto": f.get("producto", ""), "cantidad": cantidad,
                            "especificaciones": _especificaciones(f.get("especificaciones", ""))})
    if len(grupos) > MAX_ORDENES:
        raise HTTPException(422, f"El archivo trae {len(grupos)} órdenes; el máximo por importación es {MAX_ORDENES}")

    existentes = {r["codigo"] for r in conn.execute(
        "SELECT codigo FROM ordenes_trabajo WHERE codigo = ANY(%s)", (list(grupos),)).fetchall()}
    ordenes = []
    for codigo, g in grupos.items():
        base, fila = g["base"], g["filas"][0]
        if codigo in existentes:
            errores.append({"fila": fila, "codigo": codigo, "mensaje": "ya existe una orden con ese código"})
            continue
        try:
            tipo = base.get("tipo", "")
            tipo_id = tipos.get(_clave(tipo)) if tipo else None
            if tipo and tipo_id is None:
                raise ValueError(f"tipo de trabajo «{tipo}» no existe (revisa Administración → Tipos de trabajo)")
            prioridad = "urgente" if _clave(base.get("prioridad", "")) in {"urgente", "si", "alta", "x"} else "normal"
            orden = OrdenNueva(codigo=codigo, cliente=base.get("cliente") or None, descripcion=base.get("descripcion", ""),
                               fecha_compromiso=_fecha(base.get("fecha_compromiso", "")), tipo_trabajo_id=tipo_id,
                               prioridad=prioridad, lineas=g["lineas"])
        except ValidationError as e:
            campos = ", ".join(sorted({".".join(str(p) for p in err["loc"]) or "dato" for err in e.errors()}))
            errores.append({"fila": fila, "codigo": codigo, "mensaje": f"datos no válidos: {campos}"})
            continue
        except ValueError as e:
            errores.append({"fila": fila, "codigo": codigo, "mensaje": str(e)})
            continue
        ordenes.append({"fila": fila, "orden": orden, "tipo": tipo or None})
    errores.sort(key=lambda e: e["fila"])
    return ordenes, errores


async def _cuerpo(request: Request) -> bytes:
    return await request.body()


@router.get("/ordenes/plantilla.csv")
def plantilla(_: Usuario = Depends(requiere(*CREAN_ORDENES))) -> Response:
    salida = io.StringIO()
    csv.writer(salida, delimiter=";", lineterminator="\r\n").writerows(PLANTILLA)
    return Response("﻿" + salida.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="plantilla-ordenes-kotoduo.csv"'})


@router.post("/ordenes/importar")
def importar(probar: bool = Query(default=True), contenido: bytes = Depends(_cuerpo),
             usuario: Usuario = Depends(requiere(*CREAN_ORDENES)),
             conn: psycopg.Connection = Depends(conexion, scope="function")) -> dict:
    """probar=true revisa sin guardar; probar=false importa todo o nada."""
    if not contenido:
        raise HTTPException(422, "El archivo está vacío")
    ordenes, errores = _armar(conn, _leer(contenido))
    resumen = [{"fila": o["fila"], "codigo": o["orden"].codigo, "cliente": o["orden"].cliente,
                "descripcion": o["orden"].descripcion, "tipo": o["tipo"],
                "fecha_compromiso": o["orden"].fecha_compromiso, "prioridad": o["orden"].prioridad,
                "productos": len(o["orden"].lineas), "unidades": sum(l.cantidad for l in o["orden"].lineas)}
               for o in ordenes]
    if probar:
        return {"importadas": 0, "ordenes": resumen, "errores": errores}
    if errores:
        raise HTTPException(422, f"La planilla tiene {len(errores)} {'error' if len(errores) == 1 else 'errores'}; "
                                 "corrígelos y vuelve a revisar")
    if not ordenes:
        raise HTTPException(422, "La planilla no trae órdenes")
    for o in ordenes:
        insertar_orden(conn, o["orden"], usuario, origen="planilla")
    auditar(conn, usuario.id, "importar", "orden", None, {"ordenes": len(ordenes)})
    return {"importadas": len(ordenes), "ordenes": resumen, "errores": []}

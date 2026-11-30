# /// script
# dependencies = ["numpy==2.1.3", "scipy==1.14.1", "shapely==2.0.6", "trimesh==4.5.3", "mapbox-earcut==1.0.3"]
# ///
"""Genera los modelos 3D del visor de diseño (app/static/modelos/*.glb).

Cada modelo es liviano y procedural (sin archivos de origen externos) y trae un material
llamado "estampado" con coordenadas UV de 0 a 1: el visor le aplica el arte aprobado.
    uv run --script scripts/modelos_3d.py
"""
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import Delaunay
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

SALIDA = Path(__file__).resolve().parent.parent / "app" / "static" / "modelos"


def lineal(c):
    """glTF guarda los colores en espacio lineal; los de este archivo están en sRGB (como en CSS)."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def material(nombre, color, rugosidad=0.9, metal=0.0, alfa=1.0, mezcla=False):
    return trimesh.visual.material.PBRMaterial(
        name=nombre, baseColorFactor=[*map(lineal, color), alfa], roughnessFactor=rugosidad, metallicFactor=metal,
        alphaMode="BLEND" if mezcla else "OPAQUE", doubleSided=mezcla)


def con_uv(malla, uv, mat):
    malla.visual = trimesh.visual.TextureVisuals(uv=uv, material=mat)
    return malla


# ------------------------------------------------------------------ prendas "infladas"
def silueta_polera():
    """Contorno frontal de una polera (metros, origen al centro del ruedo)."""
    der = [(0.25, 0.0), (0.262, 0.47), (0.395, 0.385), (0.465, 0.53), (0.305, 0.685), (0.095, 0.72)]
    cuello = [(0.095 * np.cos(a), 0.72 - 0.065 * np.sin(a)) for a in np.linspace(0, np.pi, 15)[1:-1]]
    izq = [(-x, y) for x, y in reversed(der)]
    return Polygon(der + cuello + izq)


def densificar(poligono, paso):
    anillo = poligono.exterior
    n = max(int(anillo.length / paso), 8)
    return np.array([anillo.interpolate(i / n, normalized=True).coords[0] for i in range(n)])


def prenda(poligono, espesor=0.045, borde=0.07, paso=0.009):
    """Superficie cerrada: frente y espalda "inflados" según la distancia al contorno."""
    contorno = densificar(poligono, paso)
    minx, miny, maxx, maxy = poligono.bounds
    gx, gy = np.meshgrid(np.arange(minx, maxx, paso), np.arange(miny, maxy, paso))
    interior_p = prep(poligono.buffer(-paso * 0.6))
    interior = np.array([(x, y) for x, y in zip(gx.ravel(), gy.ravel()) if interior_p.contains(Point(x, y))])
    pts = np.vstack([contorno, interior])
    tri = Delaunay(pts).simplices
    dentro = prep(poligono.buffer(1e-6))
    tri = np.array([t for t in tri if dentro.contains(Polygon(pts[t]))])

    d = np.array([poligono.exterior.distance(Point(p)) for p in pts])
    perfil = np.sqrt(np.clip(d / borde, 0, 1))
    cuerpo = 1 + 0.25 * np.cos(np.clip(pts[:, 0] / 0.3, -1.5, 1.5))
    z = espesor * perfil * cuerpo
    n_cont = len(contorno)

    frente = np.column_stack([pts, z])
    espalda = np.column_stack([pts, -0.8 * z])
    # Los vértices del contorno se comparten: frente y espalda forman una sola pieza cerrada.
    indice_espalda = np.concatenate([np.arange(n_cont), len(pts) + np.arange(n_cont, len(pts)) - n_cont])
    vertices = np.vstack([frente, espalda[n_cont:]])
    caras = np.vstack([tri, indice_espalda[tri][:, ::-1]])
    malla = trimesh.Trimesh(vertices, caras, process=True)
    uv = (malla.vertices[:, :2] - [minx, miny]) / [maxx - minx, maxy - miny]

    def altura(x, y):
        dd = poligono.exterior.distance(Point(x, y))
        return espesor * np.sqrt(min(dd / borde, 1)) * (1 + 0.25 * np.cos(np.clip(x / 0.3, -1.5, 1.5)))

    # Copia del frente, 1,8 mm por encima: estampado de cobertura total que sigue el borde exacto.
    frente_total = trimesh.Trimesh(np.column_stack([pts, z + 0.0018]), tri, process=False)
    uv_frente = (pts - [minx, miny]) / [maxx - minx, maxy - miny]
    return malla, uv, altura, (frente_total, uv_frente)


def calco(poligono, altura, x0, x1, y0, y1, paso=0.004, recortar=True):
    """Malla del estampado que sigue la superficie de la prenda (UV 0–1 sobre el rectángulo)."""
    xs, ys = np.arange(x0, x1 + 1e-9, paso), np.arange(y0, y1 + 1e-9, paso)
    gx, gy = np.meshgrid(xs, ys)
    pts = np.column_stack([gx.ravel(), gy.ravel()])
    tri = Delaunay(pts).simplices
    if recortar:
        dentro = prep(poligono.buffer(-0.004))
        tri = np.array([t for t in tri if dentro.contains(Point(pts[t].mean(axis=0)))])
    z = np.array([altura(x, y) + 0.0018 for x, y in pts])
    malla = trimesh.Trimesh(np.column_stack([pts, z]), tri, process=False)
    uv = np.column_stack([(pts[:, 0] - x0) / (x1 - x0), (pts[:, 1] - y0) / (y1 - y0)])
    return malla, uv


def cuello_polo(altura):
    """Cuello volteado y tapeta con botones."""
    piezas = []
    for lado in (1, -1):
        cuello = Polygon([(0.0, 0.70), (lado * 0.10, 0.725), (lado * 0.125, 0.70), (lado * 0.06, 0.62), (0.0, 0.655)])
        m = trimesh.creation.extrude_polygon(cuello, 0.006)
        m.apply_translation([0, 0, altura(0.0, 0.66) + 0.004])
        piezas.append(m)
    tapeta = trimesh.creation.box([0.04, 0.13, 0.004])
    tapeta.apply_translation([0, 0.57, altura(0.0, 0.57) + 0.002])
    botones = []
    for y in (0.61, 0.565, 0.52):
        b = trimesh.creation.cylinder(radius=0.0065, height=0.004, sections=20)
        b.apply_translation([0, y, altura(0.0, y) + 0.006])
        botones.append(b)
    return trimesh.util.concatenate(piezas + [tapeta]), trimesh.util.concatenate(botones)


def escena_prenda(nombre, color_tela, zona, polo=False):
    silueta = silueta_polera()
    cuerpo, uv, altura, frente = prenda(silueta)
    tela = material("tela", color_tela, 0.95)
    escena = trimesh.Scene()
    escena.add_geometry(con_uv(cuerpo, uv, tela), node_name="prenda")
    # zona=None: el arte cubre todo el frente (sublimación); si no, un rectángulo (bordado al pecho).
    est, uv_est = frente if zona is None else calco(silueta, altura, *zona, recortar=False)
    escena.add_geometry(con_uv(est, uv_est, material("estampado", (1, 1, 1), 0.85, alfa=0.0, mezcla=True)), node_name="estampado")
    if polo:
        cuello, botones = cuello_polo(altura)
        cuello.visual = trimesh.visual.TextureVisuals(material=tela)
        escena.add_geometry(cuello, node_name="cuello")
        botones.visual = trimesh.visual.TextureVisuals(material=material("botones", (0.93, 0.92, 0.88), 0.4))
        escena.add_geometry(botones, node_name="botones")
    # Centra la prenda en el origen para que el visor la encuadre y la gire sobre su eje.
    escena.apply_translation([0, -0.36, 0])
    aristas_vivas(escena)
    escena.export(SALIDA / f"{nombre}.glb", include_normals=True)


# ------------------------------------------------------------------ soportes rígidos
def caja_con_frente(ancho, alto, fondo, mat_cuerpo, mat_frente, margen=0.0):
    cuerpo = trimesh.creation.box([ancho, alto, fondo])
    cuerpo.visual = trimesh.visual.TextureVisuals(material=mat_cuerpo)
    w, h = ancho - 2 * margen, alto - 2 * margen
    frente = trimesh.Trimesh(
        [[-w / 2, -h / 2, fondo / 2 + 0.001], [w / 2, -h / 2, fondo / 2 + 0.001], [w / 2, h / 2, fondo / 2 + 0.001], [-w / 2, h / 2, fondo / 2 + 0.001]],
        [[0, 1, 2], [0, 2, 3]], process=False)
    return cuerpo, con_uv(frente, np.array([[0, 0], [1, 0], [1, 1], [0, 1]]), mat_frente)


def letrero():
    escena = trimesh.Scene()
    cuerpo, frente = caja_con_frente(2.0, 1.0, 0.04, material("lona", (0.96, 0.95, 0.93), 0.9),
                                     material("estampado", (1, 1, 1), 0.75, alfa=0.0, mezcla=True))
    escena.add_geometry(cuerpo, node_name="bastidor")
    escena.add_geometry(frente, node_name="estampado")
    metal = material("marco", (0.62, 0.63, 0.66), 0.35, metal=0.9)
    for (sx, sy, x, y) in [(2.04, 0.025, 0, 0.5), (2.04, 0.025, 0, -0.5), (0.025, 1.0, 1.0, 0), (0.025, 1.0, -1.0, 0)]:
        perfil = trimesh.creation.box([sx, sy, 0.05])
        perfil.apply_translation([x, y, 0.005])
        perfil.visual = trimesh.visual.TextureVisuals(material=metal)
        escena.add_geometry(perfil)
    aristas_vivas(escena)
    escena.export(SALIDA / "letrero.glb", include_normals=True)


def placa():
    escena = trimesh.Scene()
    contorno = Polygon([(-0.1, -0.075), (0.1, -0.075), (0.1, 0.075), (-0.1, 0.075)]).buffer(-0.008).buffer(0.008, resolution=12)
    acrilico = trimesh.creation.extrude_polygon(contorno, 0.006)
    acrilico.apply_translation([0, 0, -0.003])
    acrilico.visual = trimesh.visual.TextureVisuals(material=material("acrilico", (0.86, 0.93, 0.97), 0.05, alfa=0.35, mezcla=True))
    escena.add_geometry(acrilico, node_name="acrilico")
    grabado = trimesh.Trimesh([[-0.092, -0.067, 0.0035], [0.092, -0.067, 0.0035], [0.092, 0.067, 0.0035], [-0.092, 0.067, 0.0035]],
                              [[0, 1, 2], [0, 2, 3]], process=False)
    escena.add_geometry(con_uv(grabado, np.array([[0, 0], [1, 0], [1, 1], [0, 1]]),
                               material("estampado", (1, 1, 1), 0.6, alfa=0.0, mezcla=True)), node_name="estampado")
    metal = material("metal", (0.8, 0.8, 0.82), 0.25, metal=1.0)
    for x, y in [(-0.085, -0.06), (0.085, -0.06), (0.085, 0.06), (-0.085, 0.06)]:
        separador = trimesh.creation.cylinder(radius=0.006, height=0.016, sections=24)
        separador.apply_translation([x, y, 0.002])
        separador.visual = trimesh.visual.TextureVisuals(material=metal)
        escena.add_geometry(separador)
    aristas_vivas(escena)
    escena.export(SALIDA / "placa.glb", include_normals=True)


def aristas_vivas(escena, excepto=("prenda", "estampado")):
    """Piezas rígidas con sombreado plano: separa los vértices para que las aristas se vean nítidas."""
    for nodo in escena.graph.nodes_geometry:
        transformada, nombre_geom = escena.graph[nodo]
        if nodo not in excepto:
            escena.geometry[nombre_geom].unmerge_vertices()


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    # Polera piqué (bordado): escudo en el pecho izquierdo de quien la usa.
    escena_prenda("polera", (0.13, 0.17, 0.32), (0.055, 0.155, 0.47, 0.57), polo=True)
    # Camiseta (sublimación): el arte cubre todo el frente, mangas incluidas (proporción 0,93 × 0,72).
    escena_prenda("camiseta", (0.97, 0.97, 0.96), None)
    letrero()
    placa()
    for f in sorted(SALIDA.glob("*.glb")):
        print(f.name, f.stat().st_size, "bytes")

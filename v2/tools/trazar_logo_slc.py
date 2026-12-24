#!/usr/bin/env python3
"""Convierte PCB/logo/logo.png en polígonos de serigrafía (PCB/logo/logo_slc.json).

Se traza para un ancho físico fijo porque los mínimos de fabricación dependen del tamaño final.
La frase inferior no se traza: a este tamaño sus letras quedan por debajo del mínimo, así que la placa
la rotula con texto de KiCad. Negro y turquesa pasan al mismo color de serigrafía; lo blanco es hueco.

Uso: python3 tools/trazar_logo_slc.py [vista.png]
"""
import json
import sys
from pathlib import Path

import contourpy
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[1]
FUENTE = ROOT / 'PCB/logo/logo.png'
SALIDA = ROOT / 'PCB/logo/logo_slc.json'

ANCHO_MM = 10.9
MIN_TRAZO = 0.16     # mm; mínimo habitual de serigrafía: 0,15 mm
MIN_HUECO = 0.16     # mm
FACTOR = 3           # ampliación para trabajar por debajo del píxel original
TOLERANCIA = 0.004   # mm; simplificación de los contornos
Y_FRASE = 1040       # píxel desde el que empieza la frase inferior del logo


def disco(r):
    r = int(round(r))
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def simplificar(p, tol):
    """Douglas-Peucker sobre una polilínea cerrada, iterativo."""
    if len(p) < 5:
        return p
    guardar = np.zeros(len(p), dtype=bool)
    guardar[0] = guardar[-1] = True
    pila = [(0, len(p) - 1)]
    while pila:
        a, b = pila.pop()
        if b <= a + 1:
            continue
        ab = p[b] - p[a]
        n = np.hypot(*ab)
        d = np.abs(np.cross(ab, p[a + 1:b] - p[a])) / n if n > 0 else np.hypot(*(p[a + 1:b] - p[a]).T)
        k = int(np.argmax(d))
        if d[k] > tol:
            k += a + 1
            guardar[k] = True
            pila += [(a, k), (k, b)]
    return p[guardar]


def area_firmada(p):
    x, y = p[:, 0], p[:, 1]
    return 0.5 * np.sum(x[:-1] * y[1:] - x[1:] * y[:-1])


def main():
    im = np.asarray(Image.open(FUENTE).convert('RGB'), dtype=float)
    im = im[:Y_FRASE]
    # Todo lo que no sea casi blanco es tinta: negro o turquesa
    tinta = (255 - im.min(axis=2)) > 70
    ys, xs = np.where(tinta)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    recorte = tinta[y0:y1, x0:x1]
    escala_mm = ANCHO_MM / (x1 - x0)       # mm por píxel original
    grande = ndi.zoom(recorte.astype(float), FACTOR, order=1) > 0.5
    mm_px = escala_mm / FACTOR
    # Abre los detalles blancos finos (reloj, ola, flechas) hasta el hueco mínimo que admite la serigrafía
    r_h = MIN_HUECO / 2 / mm_px
    blanco = ~grande
    fino = blanco & ~ndi.binary_opening(blanco, disco(r_h))
    etiquetas, n = ndi.label(fino)
    if n:
        areas = ndi.sum(fino, etiquetas, range(1, n + 1))
        grandes = np.nonzero(areas > (2 * r_h) ** 2)[0] + 1
        fino = np.isin(etiquetas, grandes)
    grande = grande & ~ndi.binary_dilation(fino, disco(r_h * 0.8))
    pad = 4
    campo = ndi.gaussian_filter(np.pad(grande.astype(float), pad), 1.2)
    gen = contourpy.contour_generator(z=campo, name='serial', line_type='Separate')
    lineas = gen.lines(0.5)
    exteriores, huecos = [], []
    for ln in lineas:
        if len(ln) < 6:
            continue
        p = (ln - pad) * mm_px
        p = simplificar(p, TOLERANCIA)
        if len(p) < 4:
            continue
        a = area_firmada(p)
        if abs(a) < 0.012:      # menos de ~0,1 × 0,1 mm: ruido
            continue
        (exteriores if a > 0 else huecos).append(p)
    # Asigna cada hueco al exterior que lo contiene
    from matplotlib.path import Path as MPath
    salida = []
    por_exterior = [[] for _ in exteriores]
    rutas = [MPath(e) for e in exteriores]
    for h in huecos:
        centro = h[0]
        candidatos = [i for i, r in enumerate(rutas) if r.contains_point(centro)]
        if candidatos:
            i = min(candidatos, key=lambda c: abs(area_firmada(exteriores[c])))
            por_exterior[i].append(h)
    for e, hs in zip(exteriores, por_exterior):
        q = dict(exterior=[[round(float(a), 3), round(float(b), 3)] for a, b in e[:-1]],
                 huecos=[[[round(float(a), 3), round(float(b), 3)] for a, b in h[:-1]] for h in hs])
        salida.append(q)
    alto = (y1 - y0) * escala_mm
    SALIDA.write_text(json.dumps(dict(fuente='logo/logo.png', ancho_mm=ANCHO_MM, alto_mm=round(alto, 3), min_trazo_mm=MIN_TRAZO,
                                      min_hueco_mm=MIN_HUECO, poligonos=salida)) + '\n')
    print(f'Logo SLC: {ANCHO_MM} × {alto:.2f} mm, {len(salida)} polígonos, {sum(len(q["huecos"]) for q in salida)} huecos')
    if len(sys.argv) > 1:
        s = 40
        vista = Image.new('L', (int(ANCHO_MM * s) + 20, int(alto * s) + 20), 255)
        dib = ImageDraw.Draw(vista)
        for q in salida:
            dib.polygon([(x * s + 10, y * s + 10) for x, y in q['exterior']], fill=0)
            for h in q['huecos']:
                dib.polygon([(x * s + 10, y * s + 10) for x, y in h], fill=255)
        vista.save(sys.argv[1])


if __name__ == '__main__':
    main()

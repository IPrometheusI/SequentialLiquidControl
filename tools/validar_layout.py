#!/usr/bin/env python3
"""Revisa en la PCB lo que el DRC no ve: clases de red, anchos, desacople y agujeros de montaje.

Uso, con el Python de KiCad: validar_layout.py <placa.kicad_pcb>
Escribe build/physical/layout.json y termina con error si falla una regla obligatoria.
Las reglas se adaptaron a dos capas THT desde la lista de 19 puntos de pcb-layout-llm
(github.com/Ssbullock/pcb-layout-llm, evaluate_physical_board_quality).
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import pcbnew

import design as D

ROOT = Path(__file__).resolve().parents[1]
mm = pcbnew.ToMM
corto = lambda n: n.rsplit('/', 1)[-1]

DESACOPLE_MAX = 6.5        # mm del pin VCC al pad del 100 nF
CARGAS = {'VBAT', 'VIN', 'VLOAD'} | {n for n in D.HIGH_CURRENT if n.startswith('OUT_')}
SENSIBLES = {'RC_TIME', 'DISCH', 'CTRL555', 'CLK', 'RESET_N', 'START', 'TZ_N'}
ACOPLE_MM = 1.0            # separación borde a borde, en la misma cara


def xy(v):
    return mm(v.x), mm(v.y)


def d_pseg(p, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0 if l2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def main():
    placa = Path(sys.argv[1])
    b = pcbnew.LoadBoard(str(placa))
    pro = json.loads(placa.with_suffix('.kicad_pro').read_text())
    ancho_clase = {c['name']: c['track_width'] for c in pro['net_settings']['classes']}
    pistas = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
    vias = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    redes = {str(n): r for n, r in b.GetNetsByName().items() if str(n)}
    fallos, avisos = [], []

    # 1. Cada red de potencia en su clase. El patrón de clase compara el nombre completo (/Hoja/RED).
    esperada = {**{n: 'Power' for n in D.POWER_LOGIC}, **{n: 'HighCurrent' for n in D.HIGH_CURRENT}, 'GND': 'Ground'}
    clases = {}
    for n, clase in sorted(esperada.items()):
        reales = [r for r in redes if corto(r) == n]
        if not reales:
            fallos.append(f'la red {n} no está en la placa')
        for r in reales:
            clases[r] = redes[r].GetNetClassName()
            if clases[r] != clase:
                fallos.append(f'{r} está en {clases[r]}, no en {clase}')

    # 2. Ninguna pista más fina que su clase
    finas = defaultdict(float)
    largo_clase = defaultdict(float)
    for t in pistas:
        c = t.GetNetClassName()
        largo_clase[c] += mm(t.GetLength())
        if mm(t.GetWidth()) < ancho_clase.get(c, 0) - 1e-3:
            finas[(t.GetNetname(), c, round(mm(t.GetWidth()), 2))] += mm(t.GetLength())
    for (r, c, w), L in sorted(finas.items()):
        fallos.append(f'{r}: {L:.1f} mm a {w} mm, su clase {c} pide {ancho_clase[c]} mm')

    # 3. Desacople: el VCC de los DIP lógicos es el último pin (8 en el 555, 14 o 16 en los demás)
    caps = [f for r, f in fps.items() if r.startswith('C') and f.GetValue() == '100n']
    desacople = {}
    for r, f in sorted(fps.items()):
        if not r.startswith('U'):
            continue
        vcc = [p for p in f.Pads() if p.GetNumber() == str(len(f.Pads())) and corto(p.GetNetname()) in D.POWER_LOGIC]
        if not vcc:
            continue
        p = vcc[0]
        d, c = min((math.dist(xy(p.GetPosition()), xy(q.GetPosition())), cf.GetReference())
                   for cf in caps for q in cf.Pads() if q.GetNetname() == p.GetNetname())
        desacople[r] = (round(d, 1), c)
        if d > DESACOPLE_MAX:
            fallos.append(f'{r} pin {p.GetNumber()}: su 100 nF más cercano ({c}) está a {d:.1f} mm')

    # 4. Cobre bajo la cabeza del tornillo
    agujeros = {}
    for r, f in sorted(fps.items()):
        if not r.startswith('H'):
            continue
        c = xy(f.GetPosition())
        cerca = [(d_pseg(c, xy(t.GetStart()), xy(t.GetEnd())) - mm(t.GetWidth()) / 2, corto(t.GetNetname())) for t in pistas]
        cerca += [(math.dist(c, xy(v.GetPosition())) - mm(v.GetWidth(pcbnew.F_Cu)) / 2, corto(v.GetNetname()) + ' (vía)') for v in vias]
        d, red = min(cerca)
        agujeros[r] = (round(d, 2), red)
        if d < D.RADIO_LIBRE_AGUJERO - 1e-3:
            fallos.append(f'{r}: {red} a {d:.2f} mm del centro, el mínimo es {D.RADIO_LIBRE_AGUJERO} mm')

    # 5. Cobre de cargas corriendo junto a redes del temporizador y del reloj (informativo)
    agresor = [(t.GetLayer(), xy(t.GetStart()), xy(t.GetEnd()), mm(t.GetWidth()) / 2, corto(t.GetNetname()))
               for t in pistas if corto(t.GetNetname()) in CARGAS]
    acople = {}
    for t in pistas:
        n = corto(t.GetNetname())
        if n not in SENSIBLES:
            continue
        a, c = xy(t.GetStart()), xy(t.GetEnd())
        L = mm(t.GetLength())
        k = max(1, int(L / .25))
        dmin, junto = acople.get(n, (99.0, 0.0))
        for i in range(k):
            p = (a[0] + (c[0] - a[0]) * (i + .5) / k, a[1] + (c[1] - a[1]) * (i + .5) / k)
            ds = [d_pseg(p, g1, g2) - w - mm(t.GetWidth()) / 2 for capa, g1, g2, w, _ in agresor if capa == t.GetLayer()]
            if ds:
                dmin = min(dmin, min(ds))
                if min(ds) < ACOPLE_MM:
                    junto += L / k
        acople[n] = (round(dmin, 2), round(junto, 1))
    for n, (dmin, junto) in sorted(acople.items()):
        if junto > 0:
            avisos.append(f'{n}: {junto} mm a menos de {ACOPLE_MM} mm de una pista de carga')

    # 6. Geometría de las pistas (informativo)
    extremos = defaultdict(list)
    for t in pistas:
        if corto(t.GetNetname()) == 'GND' or t.GetLength() == 0:
            continue
        a, c = xy(t.GetStart()), xy(t.GetEnd())
        for p, q in ((a, c), (c, a)):
            extremos[(t.GetNetname(), t.GetLayer(), round(p[0], 2), round(p[1], 2))].append((q[0] - p[0], q[1] - p[1]))
    pads_red = defaultdict(list)
    for f in fps.values():
        for p in f.Pads():
            pads_red[p.GetNetname()].append(p)
    esquinas = sueltos = 0
    for (r, _, x, y), v in extremos.items():
        punto = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
        if any(p.HitTest(punto) for p in pads_red[r]) or any(w.GetNetname() == r and w.HitTest(punto) for w in vias):
            continue
        if len(v) == 1:
            sueltos += 1
        elif len(v) == 2:
            (a1, b1), (a2, b2) = v
            l1, l2 = math.hypot(a1, b1), math.hypot(a2, b2)
            if l1 > .35 and l2 > .35 and math.degrees(math.acos(max(-1, min(1, (a1 * a2 + b1 * b2) / (l1 * l2))))) <= 92:
                esquinas += 1
    if sueltos:
        fallos.append(f'{sueltos} extremos de pista sin pad ni vía')
    vias_red = defaultdict(int)
    for v in vias:
        vias_red[v.GetNetname()] += 1
    tejido = {corto(r): c for r, c in vias_red.items() if r not in clases and c > max(2, len(pads_red[r]))}
    largo_red = defaultdict(float)
    for t in pistas:
        largo_red[t.GetNetname()] += mm(t.GetLength())
    rodeos = {}
    for r, ps in pads_red.items():
        if len(ps) == 2 and r not in clases:
            span = math.dist(xy(ps[0].GetPosition()), xy(ps[1].GetPosition()))
            if span >= 8 and largo_red[r] / span > 2.2:
                rodeos[corto(r)] = round(largo_red[r] / span, 2)

    res = {
        'fallos': fallos, 'avisos': avisos,
        'clases': clases, 'largo_por_clase_mm': {c: round(L, 1) for c, L in sorted(largo_clase.items())},
        'desacople_mm': desacople, 'desacople_max_mm': max(d for d, _ in desacople.values()),
        'agujeros_mm': agujeros, 'agujero_min_mm': min(d for d, _ in agujeros.values()),
        'acople_cargas_mm': acople, 'esquinas_90': esquinas, 'redes_con_vias_de_mas': tejido, 'rodeos': rodeos,
    }
    out = ROOT / 'build/physical/layout.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + '\n')

    print(f"Layout: {len(clases)} redes de potencia revisadas; pistas por clase (mm) {res['largo_por_clase_mm']}")
    print(f"Layout: desacople máximo {res['desacople_max_mm']} mm (≤ {DESACOPLE_MAX}); agujeros, cobre más cercano a {res['agujero_min_mm']} mm (≥ {D.RADIO_LIBRE_AGUJERO})")
    print(f"Layout: cargas junto a temporizador/reloj, mínimo {min(d for d, _ in acople.values())} mm borde a borde; "
          f"{esquinas} esquinas de 90°, vías de más {tejido}, rodeos {rodeos}")
    for a in avisos:
        print('  aviso:', a)
    for f in fallos:
        print('  FALLO:', f)
    sys.exit(1 if fallos else 0)


if __name__ == '__main__':
    main()

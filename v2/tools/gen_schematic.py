#!/usr/bin/env python3
"""Genera el esquemático jerárquico desde design.py. No se edita a mano.

Las compuertas se dibujan una a una con su símbolo lógico. Cada pin recibe un tramo corto con etiqueta o
símbolo de alimentación, salvo los que se unen con `enlace`, que además comprueba que ambos estén en la misma red.
"""
import base64
import copy
import json
import math
import os
import sys
import uuid
from collections import defaultdict
from io import BytesIO
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D  # noqa: E402
from devices import DEVICES, NOMBRES_SIMBOLO, POWER_UNIT  # noqa: E402
from sexp import Q, dump, parse  # noqa: E402

ROOT_DIR = Path(__file__).resolve().parents[1]
OUT = ROOT_DIR / 'PCB'
SYMDIR = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/'
NS = uuid.uuid5(uuid.NAMESPACE_URL, 'sequential-liquid-control/' + D.REVISION)
TRAMO = 2.54
PIEZA = {p['ref']: p for p in D.PIEZAS}
PAGINAS_RED = defaultdict(set)
for _p in D.PIEZAS:
    for _n in _p['pines'].values():
        PAGINAS_RED[_n].add(_p['page'])
POTENCIA = {'GND': 'power:GND', '+5V': 'power:+5V'}


def uid(*k):
    return str(uuid.uuid5(NS, '/'.join(map(str, k))))


ROOT = uid('root')
RUTA = '/' + ROOT


def f(v):
    s = f'{v:.4f}'.rstrip('0').rstrip('.')
    return s if s != '-0' else '0'


def tag(x, t):
    return [y for y in x if isinstance(y, list) and y and y[0] == t]


_libs = {}


def simbolo(lib_id):
    """Símbolo de biblioteca, aplanado si deriva de otro con (extends)."""
    lib, name = lib_id.split(':')
    if lib not in _libs:
        path = OUT / (lib + '.kicad_sym') if lib == 'LiquidMixer' else Path(SYMDIR + lib + '.kicad_sym')
        _libs[lib] = parse(path.read_text(encoding='utf8'))[0]

    def buscar(n):
        s = next(x for x in _libs[lib] if isinstance(x, list) and x[0] == 'symbol' and x[1] == n)
        padres = tag(s, 'extends')
        if not padres:
            return s
        padre = str(padres[0][1])
        c = copy.deepcopy(buscar(padre))
        c[1] = Q(n)
        propias = {str(p[1]): p for p in tag(s, 'property')}
        for i, x in enumerate(c):
            if isinstance(x, list) and x and x[0] == 'property' and str(x[1]) in propias:
                c[i] = propias[str(x[1])]
            elif isinstance(x, list) and x and x[0] == 'symbol':
                x[1] = Q(n + str(x[1])[len(padre):])
        return c

    return buscar(name)


def pines_de(lib_id, unit=1):
    """{número: (x, y, ángulo)} de una unidad, en coordenadas del símbolo."""
    name = lib_id.split(':')[1]
    res = {}
    for sub in tag(simbolo(lib_id), 'symbol'):
        u, b = str(sub[1])[len(name) + 1:].split('_')[:2]
        if int(u) in (0, unit) and int(b) in (0, 1):
            for p in tag(sub, 'pin'):
                at = tag(p, 'at')[0]
                res[str(tag(p, 'number')[0][1])] = (float(at[1]), float(at[2]), float(at[3]))
    return res


def girar(rot, x, y):
    """Del símbolo (y hacia arriba) a la hoja (y hacia abajo)."""
    return {0: (x, -y), 90: (-y, -x), 180: (-x, y), 270: (y, x)}[rot]


def fuente(justifica=None, size=1.27, negrita=False):
    fn = ['font', ['size', size, size]]
    if negrita:
        fn.append(['bold', 'yes'])
    e = ['effects', fn]
    if justifica:
        e.append(['justify'] + justifica.split())
    return e


class Inst:
    def __init__(self, parte, unit, x, y, rot):
        self.parte, self.unit, self.x, self.y, self.rot = parte, unit, x, y, rot
        self.pines = pines_de(parte['lib'], unit)

    def xy(self, n):
        px, py, _ = self.pines[str(n)]
        gx, gy = girar(self.rot, px, py)
        return (self.x + gx, self.y + gy)

    def afuera(self, n):
        ang = self.pines[str(n)][2]
        a = math.radians(ang + 180)
        return girar(self.rot, round(math.cos(a)), round(math.sin(a)))

    def red(self, n):
        return self.parte['pines'].get(str(n))


class Hoja:
    def __init__(self, archivo=None, titulo=None, pagina=1, sheetid=None, nombre=None):
        self.items, self.libs, self.n = [], {}, 0
        self.file = archivo or D.PROYECTO + '.kicad_sch'
        self.title = titulo or D.TITULO
        self.page = pagina
        self.sheetid = sheetid or ROOT
        self.path = RUTA if pagina == 1 else RUTA + '/' + self.sheetid
        self.nombre = nombre
        self.pwr = pagina * 1000

    def _id(self, tipo):
        self.n += 1
        return uid(self.file, tipo, self.n)

    # ------------------------------------------------------------ primitivas
    def cable(self, x1, y1, x2, y2):
        if abs(x1 - x2) < 1e-7 and abs(y1 - y2) < 1e-7:
            return
        self.items.append(['wire', ['pts', ['xy', f(x1), f(y1)], ['xy', f(x2), f(y2)]],
                           ['stroke', ['width', 0], ['type', 'default']], ['uuid', Q(self._id('w'))]])

    def linea(self, *pts):
        for a, b in zip(pts, pts[1:]):
            self.cable(a[0], a[1], b[0], b[1])

    def union(self, x, y):
        self.items.append(['junction', ['at', f(x), f(y)], ['diameter', 0], ['color', 0, 0, 0, 0], ['uuid', Q(self._id('j'))]])

    def nc(self, x, y):
        self.items.append(['no_connect', ['at', f(x), f(y)], ['uuid', Q(self._id('n'))]])

    def etiqueta(self, nombre, x, y, ang=0):
        """Etiqueta local si la red no sale de la hoja; global si llega a otra."""
        just = 'left bottom' if ang in (0, 90) else 'right bottom'
        paginas = PAGINAS_RED.get(nombre, set())
        if len(paginas) > 1 or nombre in ('VLOAD',):
            just = 'left' if ang in (0, 90) else 'right'
            self.items.append(['global_label', Q(nombre), ['shape', 'bidirectional'], ['at', f(x), f(y), ang], fuente(just), ['uuid', Q(self._id('g'))]])
        else:
            self.items.append(['label', Q(nombre), ['at', f(x), f(y), ang], fuente(just), ['uuid', Q(self._id('l'))]])

    def texto(self, t, x, y, size=1.27, negrita=False):
        self.items.append(['text', Q(t), ['exclude_from_sim', 'no'], ['at', f(x), f(y), 0], fuente('left top', size, negrita), ['uuid', Q(self._id('t'))]])

    def caja(self, x1, y1, x2, y2):
        self.items.append(['rectangle', ['start', f(x1), f(y1)], ['end', f(x2), f(y2)],
                           ['stroke', ['width', 0], ['type', 'dash']], ['fill', ['type', 'none']], ['uuid', Q(self._id('r'))]])

    def _prop(self, nombre, valor, x, y, oculto=False, justifica=None, ang=0):
        p = ['property', Q(nombre), Q(valor), ['at', f(x), f(y), ang]]
        if oculto:
            p.append(['hide', 'yes'])
        return p + [['show_name', 'no'], ['do_not_autoplace', 'no'], fuente(justifica)]

    def _simbolo(self, lib_id, ref, unit, x, y, rot, valor, fp, ref_at, val_at, oculta_ref=False, oculta_val=False, extra=None, en_bom=True):
        base = simbolo(lib_id)
        self.libs[lib_id] = base
        props = {str(p[1]): str(p[2]) for p in tag(base, 'property')}
        s = ['symbol', ['lib_id', Q(lib_id)], ['at', f(x), f(y), rot], ['unit', unit], ['body_style', 1],
             ['exclude_from_sim', 'no'], ['in_bom', 'yes' if en_bom else 'no'], ['on_board', 'yes'], ['in_pos_files', 'yes' if en_bom else 'no'],
             ['dnp', 'no'], ['uuid', Q(uid('sym', ref, unit))],
             self._prop('Reference', ref, ref_at[0], ref_at[1], oculta_ref, *ref_at[2:]),
             self._prop('Value', valor, val_at[0], val_at[1], oculta_val, *val_at[2:]),
             self._prop('Footprint', fp, x, y, True),
             self._prop('Datasheet', props.get('Datasheet', ''), x, y, True),
             self._prop('Description', props.get('Description', ''), x, y, True)]
        for num in sorted(pines_de(lib_id, unit), key=lambda n: int(n) if n.isdigit() else 0):
            s.append(['pin', Q(num), ['uuid', Q(uid('pin', ref, unit, num))]])
        for key, value in (extra or {}).items():
            if key in ('Datasheet', 'Description'):
                for item in s:
                    if isinstance(item, list) and item[:2] == ['property', key]:
                        item[2] = Q(value)
            else:
                s.append(self._prop(key, value, x, y, True))
        s.append(['instances', ['project', Q(D.PROYECTO), ['path', Q(self.path), ['reference', Q(ref)], ['unit', unit]]]])
        self.items.append(s)

    # ------------------------------------------------------------ piezas y conexiones
    def pieza(self, ref, x, y, rot=0, unit=1, ref_at=None, val_at=None, oculta_val=False):
        p = PIEZA[ref]
        extra = {'MPN': p['mpn'], 'Manufacturer': p['manufacturer'], 'Mouser': p['mouser'], 'BOM Comments': p['notes'], 'Datasheet': p['datasheet']}
        ref_at = ref_at or (x + 2.54, y - 1.27, 'left')
        val_at = val_at or (x + 2.54, y + 1.27, 'left')
        self._simbolo(p['lib'], ref, unit, x, y, rot, p['valor'], p['fp'], ref_at, val_at, oculta_val=oculta_val, extra=extra,
                      en_bom=not ref.startswith(('H', 'TP')))
        return Inst(p, unit, x, y, rot)

    def alimentacion(self, red, x, y, ang):
        self.pwr += 1
        rot = (ang + 90) % 360 if 'GND' in red else (ang - 90) % 360
        dx, dy = round(math.cos(math.radians(ang))), -round(math.sin(math.radians(ang)))
        self._simbolo(POTENCIA[red], f'#PWR{self.pwr:04d}', 1, x, y, rot, red, '', (x, y), (x + dx * 3.81, y + dy * 3.81), oculta_ref=True, en_bom=False)

    def bandera(self, x, y):
        self.pwr += 1
        self._simbolo('power:PWR_FLAG', f'#FLG{self.pwr:04d}', 1, x, y, 0, 'PWR_FLAG', '', (x, y), (x, y - 3.81), oculta_ref=True, en_bom=False)

    def terminar(self, red, x, y, ang):
        if red in POTENCIA:
            self.alimentacion(red, x, y, ang)
        else:
            self.etiqueta(red, x, y, ang)

    def talon(self, inst, n, largo=TRAMO):
        """Tramo corto hacia afuera del pin, con su etiqueta; marca sin conexión si el pin no tiene red."""
        ax, ay = inst.xy(n)
        red = inst.red(n)
        if red is None:
            self.nc(ax, ay)
            return
        vx, vy = inst.afuera(n)
        bx, by = ax + vx * largo, ay + vy * largo
        self.cable(ax, ay, bx, by)
        self.terminar(red, bx, by, {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[(vx, vy)])

    def talones(self, inst, omitir=(), largo=TRAMO):
        for n in inst.pines:
            if n not in omitir:
                self.talon(inst, n, largo)

    def enlace(self, a, pa, b, pb, xm=None):
        """Une dos pines de la misma red con un trazo ortogonal."""
        assert a.red(pa) == b.red(pb), (a.parte['ref'], pa, b.parte['ref'], pb, a.red(pa), b.red(pb))
        p, q = a.xy(pa), b.xy(pb)
        if xm is None or abs(p[1] - q[1]) < 1e-6:
            self.linea(p, q)
        else:
            self.linea(p, (xm, p[1]), (xm, q[1]), q)
        self.etiqueta(a.red(pa), p[0] + 1.27, p[1])

    def barra(self, inst, pines, red, largo=TRAMO, extremo='abajo'):
        """Une varios pines contiguos de un lado con una barra y un solo símbolo de alimentación."""
        xy = [inst.xy(n) for n in pines]
        vx = inst.afuera(pines[0])[0]
        xb = xy[0][0] + vx * largo
        for x, y in xy:
            self.cable(x, y, xb, y)
        ys = sorted(y for _, y in xy)
        if len(ys) > 1:
            self.cable(xb, ys[0], xb, ys[-1])
        for y in ys[1:-1]:
            self.union(xb, y)
        if extremo == 'abajo':
            self.cable(xb, ys[-1], xb, ys[-1] + TRAMO)
            if len(ys) > 1:
                self.union(xb, ys[-1])
            self.alimentacion(red, xb, ys[-1] + TRAMO, 270)
        else:
            self.cable(xb, ys[0], xb, ys[0] - TRAMO)
            if len(ys) > 1:
                self.union(xb, ys[0])
            self.alimentacion(red, xb, ys[0] - TRAMO, 90)

    def compuerta(self, ref, unit, x, y):
        """Compuerta con su referencia y parte encima del símbolo."""
        return self.pieza(ref, x, y, unit=unit, ref_at=(x - 5.08, y - 6.35, 'left'), val_at=(x + 1.27, y - 6.35, 'left'))

    def guardar(self):
        ls = ['lib_symbols']
        for lib_id, sym in sorted(self.libs.items()):
            c = copy.deepcopy(sym)
            c[1] = Q(lib_id)
            ls.append(c)
        tb = ['title_block', ['title', Q(self.title)], ['date', Q(D.FECHA)], ['rev', Q(D.REVISION)], ['company', Q(D.COMPANIA)],
              ['comment', 1, Q('Autores: ' + D.AUTORES)]]
        d = ['kicad_sch', ['version', 20260306], ['generator', Q('eeschema')], ['generator_version', Q('10.0')],
             ['uuid', Q(self.sheetid)], ['paper', Q('A3')], tb, ls] + self.items + (
            [['sheet_instances', ['path', Q('/'), ['page', Q('1')]]]] if self.page == 1 else []) + [['embedded_fonts', 'no']]
        (OUT / self.file).write_text(dump(d) + '\n', encoding='utf8')


# ===================================================================== páginas
def pagina_alimentacion(h):
    h.texto('Entrada de 9 V y reguladores', 25.4, 25.4, 2.0, True)
    h.texto('Batería recargable de 8,4 V por J1 (centro positivo). D1 protege contra inversión de polaridad.', 25.4, 30.48)
    h.texto('Dos reguladores de baja caída, uno para las cargas y otro para la lógica. Comparten batería y GND: no hay aislamiento galvánico.', 25.4, 34.29)
    yv, yg = 58.42, 88.9
    j1 = h.pieza('J1', 30.48, yv + 2.54, ref_at=(22.86, yv - 3.81, 'left'), val_at=(22.86, yv + 8.89, 'left'))
    d1 = h.pieza('D1', 50.8, yv, rot=180, ref_at=(50.8, yv - 3.81), val_at=(50.8, yv + 3.81))
    h.nc(*j1.xy(3))
    h.linea(j1.xy(1), d1.xy(2))
    h.etiqueta('VBAT', 41.91, yv)
    h.linea(j1.xy(2), (40.64, j1.xy(2)[1]), (40.64, yg))
    xs = [63.5]
    c1 = h.pieza('C1', xs[0], yv + 10.16, ref_at=(xs[0] + 2.54, yv + 8.89, 'left'), val_at=(xs[0] + 2.54, yv + 11.43, 'left'))
    u12 = h.pieza('U12', 106.68, yv, ref_at=(99.06, yv - 6.35, 'left'), val_at=(106.68, yv - 6.35, 'left'))
    h.linea(d1.xy(1), (xs[0], yv), u12.xy(3))
    h.union(xs[0], yv)
    h.etiqueta('VIN', 83.82, yv)
    h.bandera(90.17, yv)
    h.union(90.17, yv)
    h.linea((c1.x, yv), c1.xy(1))
    h.linea(c1.xy(2), (c1.x, yg))
    # LM1117-ADJ: VLOAD = 1,25 V · (1 + R2/R1)
    xr, xc = 124.46, 137.16
    r1 = h.pieza('R1', xr, yv + 8.89, ref_at=(xr + 2.54, yv + 7.62, 'left'), val_at=(xr + 2.54, yv + 10.16, 'left'))
    r2 = h.pieza('R2', xr, yv + 21.59, rot=180, ref_at=(xr + 2.54, yv + 20.32, 'left'), val_at=(xr + 2.54, yv + 22.86, 'left'))
    c2 = h.pieza('C2', xc, yv + 10.16, ref_at=(xc + 2.54, yv + 8.89, 'left'), val_at=(xc + 2.54, yv + 11.43, 'left'))
    h.linea(u12.xy(2), (xr, yv), (xc, yv), (152.4, yv))
    h.union(xr, yv)
    h.union(xc, yv)
    h.etiqueta('VLOAD', 152.4, yv)
    h.linea((xr, yv), r1.xy(1))
    h.linea((xc, yv), c2.xy(1))
    h.linea(c2.xy(2), (xc, yg))
    h.linea(r1.xy(2), r2.xy(2))
    yadj = r1.xy(2)[1]
    h.linea(u12.xy(1), (u12.xy(1)[0], yadj), (xr, yadj))
    h.union(xr, yadj)
    h.etiqueta('ADJ', 110.49, yadj)
    h.linea(r2.xy(1), (xr, yg))
    h.linea((40.64, yg), (xs[0], yg), (xr, yg), (xc, yg))
    for x in (xs[0], xr):
        h.union(x, yg)
    h.alimentacion('GND', 88.9, yg, 270)
    h.union(88.9, yg)
    h.bandera(96.52, yg)
    h.union(96.52, yg)
    h.texto('VLOAD = 1,25 V · (1 + 820/220) + 60 µA · 820 Ω ≈ 5,96 V', 99.06, yg + 3.81)
    h.texto('Con la caída del ULN2003 (1,0–1,3 V) cada carga recibe unos 4,7–5 V', 99.06, yg + 7.62)
    # Rama lógica
    yl, yg2 = 124.46, 149.86
    h.etiqueta('VIN', 40.64, yl, 180)
    d2 = h.pieza('D2', 50.8, yl, rot=180, ref_at=(50.8, yl - 3.81), val_at=(50.8, yl + 3.81))
    h.cable(40.64, yl, d2.xy(2)[0], yl)
    c3 = h.pieza('C3', xs[0], yl + 10.16, ref_at=(xs[0] + 2.54, yl + 8.89, 'left'), val_at=(xs[0] + 2.54, yl + 11.43, 'left'))
    u13 = h.pieza('U13', 106.68, yl, ref_at=(99.06, yl - 6.35, 'left'), val_at=(106.68, yl - 6.35, 'left'))
    h.linea(d2.xy(1), (xs[0], yl), u13.xy(2))
    h.union(xs[0], yl)
    h.etiqueta('VIN_LOG', 80.01, yl)
    h.bandera(92.71, yl)
    h.union(92.71, yl)
    h.linea((c3.x, yl), c3.xy(1))
    h.linea(c3.xy(2), (c3.x, yg2))
    xc5 = 137.16
    c4 = h.pieza('C4', xr, yl + 10.16, ref_at=(xr + 2.54, yl + 8.89, 'left'), val_at=(xr + 2.54, yl + 11.43, 'left'))
    c5 = h.pieza('C5', xc5, yl + 10.16, ref_at=(xc5 + 2.54, yl + 8.89, 'left'), val_at=(xc5 + 2.54, yl + 11.43, 'left'))
    h.linea(u13.xy(3), (xr, yl), (xc5, yl), (149.86, yl))
    h.union(xr, yl)
    h.union(xc5, yl)
    h.alimentacion('+5V', 149.86, yl, 90)
    h.linea((xr, yl), c4.xy(1))
    h.linea(c4.xy(2), (xr, yg2))
    h.linea((xc5, yl), c5.xy(1))
    h.linea(c5.xy(2), (xc5, yg2))
    h.linea(u13.xy(1), (u13.xy(1)[0], yg2))
    h.linea((xs[0], yg2), (u13.xy(1)[0], yg2), (xr, yg2), (xc5, yg2))
    for x in (u13.xy(1)[0], xr):
        h.union(x, yg2)
    h.alimentacion('GND', 88.9, yg2, 270)
    h.union(88.9, yg2)
    h.texto('D2 y C3 sostienen la lógica cuando un motor arranca y la batería cae.', 25.4, yg2 + 5.08)
    # Unidades de alimentación de los CI y desacople
    h.texto('Alimentación de los CI y desacople local (100 nF junto a cada uno)', 185.42, 25.4, 2.0, True)
    x0, dx, y0 = 195.58, 22.86, 58.42
    orden = ['U5', 'U6', 'U7', 'U8', 'U9', 'U10']
    for k, ref in enumerate(orden):
        p = PIEZA[ref]
        x = x0 + k * dx
        u = h.pieza(ref, x, y0, unit=POWER_UNIT[p['kind']], ref_at=(x + 2.54, y0 - 1.27, 'left'), val_at=(x + 2.54, y0 + 1.27, 'left'))
        h.talones(u)
    x0c, y0c = 195.58, 106.68
    refs = list(D.DESACOPLE.items())
    for k, (u, cref) in enumerate(sorted(refs, key=lambda it: int(it[0][1:]))):
        x = x0c + (k % 5) * 27.94
        y = y0c + (k // 5) * 30.48
        c = h.pieza(cref, x, y, ref_at=(x + 2.54, y - 1.27, 'left'), val_at=(x + 2.54, y + 1.27, 'left'))
        h.talones(c)
        h.texto(u, x + 2.54, y + 3.81)
    # Agujeros
    h.texto('Agujeros de montaje M3', 25.4, 172.72, 1.5, True)
    for k in range(4):
        x = 30.48 + k * 15.24
        h.pieza(f'H{k + 1}', x, 182.88, ref_at=(x - 2.54, 177.8, 'left'), val_at=(x - 2.54, 187.96, 'left'))


def pagina_entradas(h):
    h.texto('Sensores de nivel, START y STOP', 25.4, 25.4, 2.0, True)
    h.texto('Contacto cerrado = nivel lógico 1. RC y Schmitt filtran el rebote y el ruido en el cable de cada sensor.', 25.4, 30.48)
    filas = [('L0', 'J2'), ('L1', 'J3'), ('L2', 'J4'), ('L3', 'J5')]
    unidades = {'L0': 1, 'L1': 2, 'L2': 3, 'L3': 4}
    y0, dy = 50.8, 27.94
    rs = [p for p in D.PIEZAS if p['ref'].startswith('R') and p['page'] == 'Entradas' and p['valor'] == '1k']
    cs = [p for p in D.PIEZAS if p['ref'].startswith('C') and p['page'] == 'Entradas']
    for k, (nom, jref) in enumerate(filas):
        y = y0 + k * dy
        contacto = 'CONTACT_' + nom
        raw = 'RAW_' + nom
        r = next(p for p in rs if set(p['pines'].values()) == {contacto, raw})
        c = next(p for p in cs if set(p['pines'].values()) == {raw, 'GND'})
        xj = 38.1
        j = h.pieza(jref, xj, y, rot=180, ref_at=(xj - 7.62, y - 3.81, 'left'), val_at=(xj - 7.62, y + 6.35, 'left'))
        h.linea(j.xy(1), (55.88, y))
        h.talon(j, 2)
        h.etiqueta(contacto, 48.26, y)
        ri = h.pieza(r['ref'], 73.66, y, rot=90, ref_at=(73.66, y - 3.81), val_at=(73.66, y + 3.81))
        h.cable(55.88, y, ri.xy(1)[0], y)
        xn = 91.44
        ci = h.pieza(c['ref'], xn, y + 10.16, ref_at=(xn + 2.54, y + 8.89, 'left'), val_at=(xn + 2.54, y + 11.43, 'left'))
        h.linea(ri.xy(2), (xn, y))
        h.linea((xn, y), ci.xy(1))
        h.talon(ci, 2)
        u = h.compuerta('U5', unidades[nom], 116.84, y)
        h.linea((xn, y), u.xy(next(n for n in u.pines if u.red(n) == raw)))
        h.union(xn, y)
        h.etiqueta(raw, 96.52, y)
        h.talon(u, next(n for n in u.pines if u.red(n) == nom), 5.08)
    # START: interruptor local, sin cable externo
    y = y0 + 4 * dy
    h.texto('START: interruptor local, se muestrea con el reloj', 25.4, y - 1.27)
    h.talones(h.compuerta('U5', 5, 116.84, y), largo=5.08)
    # STOP y reinicio de encendido
    y = y0 + 5 * dy
    h.texto('STOP: SW1.3 cierra a +5 V', 25.4, y + 2.54)
    h.etiqueta('STOP_SW', 55.88, y, 180)
    r_s = next(p for p in rs if 'STOP_SW' in p['pines'].values())
    ri = h.pieza(r_s['ref'], 73.66, y, rot=90, ref_at=(73.66, y - 3.81), val_at=(73.66, y + 3.81))
    h.cable(55.88, y, ri.xy(1)[0], y)
    xn = 91.44
    r_p = next(p for p in D.PIEZAS if p['page'] == 'Entradas' and p['valor'] == '154k')
    c_p = next(p for p in cs if set(p['pines'].values()) == {'+5V', 'RAW_STOP'})
    rp = h.pieza(r_p['ref'], xn, y + 10.16, ref_at=(xn + 2.54, y + 8.89, 'left'), val_at=(xn + 2.54, y + 11.43, 'left'))
    cp = h.pieza(c_p['ref'], xn, y - 10.16, ref_at=(xn + 2.54, y - 11.43, 'left'), val_at=(xn + 2.54, y - 8.89, 'left'))
    h.linea(ri.xy(2), (xn, y))
    h.linea((xn, y), rp.xy(1))
    h.talon(rp, 2)
    h.linea((xn, y), cp.xy(2))
    h.talon(cp, 1)
    u = h.compuerta('U5', 6, 116.84, y)
    h.linea((xn, y), u.xy(next(n for n in u.pines if u.red(n) == 'RAW_STOP')))
    h.union(xn, y)
    h.etiqueta('RAW_STOP', 96.52, y)
    h.talon(u, next(n for n in u.pines if u.red(n) == 'RESET_N'), 5.08)
    h.texto('Al encender, C lleva RAW_STOP al riel: RESET_N queda bajo unos 15 ms y el registro arranca en Init.', 25.4, y + 19.05)
    # Interruptores y resistencias
    sw = h.pieza('SW1', 198.12, 81.28, ref_at=(190.5, 66.04, 'left'), val_at=(198.12, 66.04, 'left'))
    h.talones(sw, omitir=('1', '2', '3', '4', '5', '6', '7', '8'), largo=5.08)
    h.barra(sw, ['1', '2'], 'GND', extremo='arriba')
    h.talon(sw, '3', 7.62)
    h.talon(sw, '4', 5.08)
    h.barra(sw, ['5', '6', '7', '8'], '+5V')
    h.texto('SW1 (ON = cerrado)', 185.42, 45.72, 1.5, True)
    tabla = ['1  NI = 1: tres ingredientes', '2  START', '3  STOP (a +5 V)', '4  TEST: fuerza estado inválido',
             '5  Tiempo D: peso 1 s', '6  Tiempo D: peso 2 s', '7  Tiempo D: peso 4 s', '8  Tiempo D: peso 8 s']
    for k, t in enumerate(tabla):
        h.texto(t, 243.84, 66.04 + 3.81 * k)
    for ref, y in (('RN1', 127.0), ('RN2', 157.48), ('RN3', 187.96)):
        rn = h.pieza(ref, 198.12, y, ref_at=(185.42, y - 10.16, 'left'), val_at=(198.12, y - 10.16, 'left'))
        h.talones(rn, largo=5.08)
    h.texto('RN1 y RN2 son pull-up; RN3, pull-down de los bits de tiempo.', 185.42, 210.82)
    h.texto('NI, START, TEST y el tiempo son interruptores locales que se muestrean con el reloj: no llevan RC.', 185.42, 214.63)
    h.texto('Un bit de tiempo en ON pone un 1 en la entrada del contador: se carga D directamente.', 185.42, 218.44)


def pagina_maquina(h):
    h.texto('Máquina de estados con tres flip-flops', 25.4, 25.4, 2.0, True)
    h.texto('Init 000, Fill_1 001, Fill_2 011, Fill_3 010, Mix 110, Empty 111. Estados inválidos: 100 y 101.', 25.4, 30.48)
    u2 = h.pieza('U2', 55.88, 76.2, ref_at=(45.72, 61.0, 'left'), val_at=(58.42, 61.0, 'left'))
    h.talones(u2)
    u3 = h.pieza('U3', 55.88, 152.4, ref_at=(45.72, 134.0, 'left'), val_at=(58.42, 134.0, 'left'))
    h.talones(u3, omitir=('4', '5'))
    h.barra(u3, ['4', '5'], 'GND', largo=5.08)
    h.texto('S4 y S5 (inválidos) no se usan: la alarma sale de A·/B', 25.4, 180.34)
    h.texto('Salidas Moore: V1=S1, V2=S3, V3=S2, MX=S6, V0=S7', 25.4, 184.15)
    # Bloques NAND-NAND
    x1, x2, x3 = 139.7, 180.34, 226.06
    # DA
    h.texto('DA = A·/(S7·L0) + S3·L2·/NI + S2·L3 + TEST', x1 - 15.24, 40.64, 1.27, True)
    g_a = h.compuerta('U7', 1, x1, 50.8)
    g_x = h.compuerta('U9', 1, x1, 66.04)
    g_y = h.compuerta('U7', 2, x1, 81.28)
    g_da = h.compuerta('U10', 1, x2, 66.04)
    for g, salida in ((g_a, '3'), (g_x, '12'), (g_y, '6')):
        h.talones(g, omitir=(salida,))
    h.enlace(g_a, '3', g_da, '1', x1 + 17.78)
    h.enlace(g_x, '12', g_da, '2', x1 + 15.24)
    h.enlace(g_y, '6', g_da, '4', x1 + 17.78)
    h.talones(g_da, omitir=('1', '2', '4'), largo=5.08)
    # Compuertas libres
    h.talones(h.compuerta('U7', 3, x2, 88.9))
    h.talones(h.compuerta('U7', 4, x3, 88.9))
    h.texto('Compuertas libres: entradas a GND para que no floten', x2 - 7.62, 96.52)
    # DB
    h.texto('DB = S1·L1 + B·/(S7·L0)', x1 - 15.24, 104.14, 1.27, True)
    g_1 = h.compuerta('U6', 2, x1, 114.3)
    g_b = h.compuerta('U6', 3, x1, 129.54)
    g_db = h.compuerta('U6', 4, x2, 121.92)
    h.talones(g_1, omitir=('6',))
    h.talones(g_b, omitir=('8',))
    h.enlace(g_1, '6', g_db, '12', x1 + 15.24)
    h.enlace(g_b, '8', g_db, '13', x1 + 15.24)
    h.talon(g_db, '11', 5.08)
    # DC
    h.texto('DC = S0·START + /A·C·/(B·L2) + TZ + S7·/L0', x1 - 15.24, 144.78, 1.27, True)
    g_go = h.compuerta('U8', 3, x1, 154.94)
    g_bl = h.compuerta('U8', 1, x1 - 25.4, 175.26)
    g_t = h.compuerta('U9', 2, x1, 172.72)
    g_h = h.compuerta('U8', 2, x1, 190.5)
    g_dc = h.compuerta('U10', 2, x2, 172.72)
    h.talones(g_go, omitir=('8',))
    h.talones(g_bl, omitir=('3',))
    h.talones(g_t, omitir=('5', '6'))
    h.talones(g_h, omitir=('6',))
    h.enlace(g_bl, '3', g_t, '5', x1 - 12.7)
    h.enlace(g_go, '8', g_dc, '9', x1 + 17.78)
    h.enlace(g_t, '6', g_dc, '10', x1 + 15.24)
    h.enlace(g_h, '6', g_dc, '13', x1 + 17.78)
    h.talones(g_dc, omitir=('9', '10', '13'), largo=5.08)
    # Compuertas comunes
    x4 = 279.4
    h.texto('Fin del vaciado: /(S7·L0)', x4 - 12.7, 40.64, 1.27, True)
    h.talones(h.compuerta('U6', 1, x4, 50.8), largo=5.08)
    h.texto('/TZ = /(S6 · cuenta en 0), para la entrada de DC', x4 - 12.7, 66.04, 1.27, True)
    h.talones(h.compuerta('U9', 3, x4, 76.2), largo=5.08)
    # Alarma
    h.texto('Alarma de estado inválido: A·/B', x4 - 12.7, 104.14, 1.27, True)
    g_al = h.compuerta('U8', 4, x4, 114.3)
    h.talones(g_al, omitir=('11',))
    xl = x4 + 33.02
    d9 = h.pieza('D9', xl, 104.14, rot=90, ref_at=(xl + 2.54, 102.87, 'left'), val_at=(xl + 2.54, 105.41, 'left'))
    r_al = next(p for p in D.PIEZAS if 'LED_ALARM' in p['pines'].values() and p['ref'].startswith('R'))
    ral = h.pieza(r_al['ref'], xl, 91.44, ref_at=(xl + 2.54, 90.17, 'left'), val_at=(xl + 2.54, 92.71, 'left'))
    h.talon(ral, '1')
    h.linea(ral.xy('2'), d9.xy('2'))
    h.linea(g_al.xy('11'), (xl, g_al.xy('11')[1]), d9.xy('1'))
    h.etiqueta('ALARM_N', x4 + 10.16, 114.3)
    h.etiqueta('LED_ALARM', xl, 98.425)
    h.texto('Los estados 100 y 101 no tienen salidas activas y quedan retenidos con ALARMA encendida hasta STOP.', x4 - 12.7, 127.0)
    h.texto('SW1.4 (TEST) fuerza el estado inválido desde Init para demostrar la alarma.', x4 - 12.7, 130.81)


def pagina_tiempo(h):
    h.texto('Reloj de 1 Hz con NE555', 25.4, 25.4, 2.0, True)
    h.texto('T = 0,693 · (1 kΩ + 2 · 154 kΩ) · 4,7 µF ≈ 1 s. Sin calibración: la precisión la fija la tolerancia de C (±10 %).', 25.4, 30.48)
    r_a = next(p for p in D.PIEZAS if p['page'] == 'Tiempo' and set(p['pines'].values()) == {'+5V', 'DISCH'})
    r_b = next(p for p in D.PIEZAS if p['page'] == 'Tiempo' and set(p['pines'].values()) == {'DISCH', 'RC_TIME'})
    c_t = next(p for p in D.PIEZAS if p['page'] == 'Tiempo' and set(p['pines'].values()) == {'RC_TIME', 'GND'})
    c_c = next(p for p in D.PIEZAS if p['page'] == 'Tiempo' and set(p['pines'].values()) == {'CTRL555', 'GND'})
    r_l = next(p for p in D.PIEZAS if p['page'] == 'Tiempo' and set(p['pines'].values()) == {'CLK', 'LED_CLK'})
    x = 50.8
    ra = h.pieza(r_a['ref'], x, 55.88, ref_at=(x + 2.54, 54.61, 'left'), val_at=(x + 2.54, 57.15, 'left'))
    rb = h.pieza(r_b['ref'], x, 73.66, ref_at=(x + 2.54, 72.39, 'left'), val_at=(x + 2.54, 74.93, 'left'))
    ct = h.pieza(c_t['ref'], x, 93.98, ref_at=(x + 2.54, 92.71, 'left'), val_at=(x + 2.54, 95.25, 'left'))
    h.talon(ra, '1')
    h.linea(ra.xy('2'), rb.xy('1'))
    h.etiqueta('DISCH', x, 64.77)
    h.linea(rb.xy('2'), ct.xy('1'))
    h.etiqueta('RC_TIME', x, 83.82)
    h.talon(ct, '2')
    u1 = h.pieza('U1', 111.76, 81.28, ref_at=(99.06, 66.04, 'left'), val_at=(120.65, 66.04, 'left'))
    h.talones(u1, omitir=('8', '4'))
    h.talon(u1, '8', 7.62)
    h.talon(u1, '4', 7.62)
    cc = h.pieza(c_c['ref'], 88.9, 111.76, ref_at=(91.44, 110.49, 'left'), val_at=(91.44, 113.03, 'left'))
    h.talon(cc, '1')
    h.talon(cc, '2')
    rl = h.pieza(r_l['ref'], 147.32, 68.58, ref_at=(149.86, 67.31, 'left'), val_at=(149.86, 69.85, 'left'))
    h.talon(rl, '1')
    d3 = h.pieza('D3', 147.32, 83.82, rot=90, ref_at=(149.86, 82.55, 'left'), val_at=(149.86, 85.09, 'left'))
    h.linea(rl.xy('2'), d3.xy('2'))
    h.etiqueta('LED_CLK', 147.32, 76.2)
    h.talon(d3, '1')
    h.texto('Temporizador de mezcla de 4 bits', 25.4, 134.62, 2.0, True)
    h.texto('Fuera de Mix, /LOAD = S6 = 0 mantiene D cargado. En Mix cuenta hacia abajo.', 25.4, 139.7)
    h.texto('Con la cuenta en 0, MAX/MIN activa TZ. El motor funciona D + 1 periodos: 16 s como máximo.', 25.4, 143.51)
    u4 = h.pieza('U4', 66.04, 182.88, ref_at=(55.88, 162.0, 'left'), val_at=(68.58, 162.0, 'left'))
    h.talones(u4, omitir=('5',))
    h.talon(u4, '5', 7.62)
    # Display
    h.texto('Display de la cuenta', 134.62, 134.62, 2.0, True)
    h.texto('Muestra D fuera de Mix y la cuenta regresiva durante Mix.', 134.62, 139.7)
    h.texto('De 10 a 15 el CD4511 deja el display en blanco.', 134.62, 143.51)
    u16 = h.pieza('U16', 165.1, 182.88, ref_at=(154.94, 162.0, 'left'), val_at=(167.64, 162.0, 'left'))
    h.talones(u16, omitir=('4',))
    h.talon(u16, '4', 7.62)
    x_r = 215.9
    for k, s in enumerate('ABCDEFG'):
        ref = next(p['ref'] for p in D.PIEZAS if p['ref'].startswith('R') and 'SEG_' + s in p['pines'].values())
        y = 162.56 + k * 6.35
        r = h.pieza(ref, x_r, y, rot=90, ref_at=(x_r, y - 2.54), val_at=(x_r, y + 2.54))
        h.talones(r)
    ds = h.pieza('DS1', 271.78, 182.88, ref_at=(261.62, 165.1, 'left'), val_at=(274.32, 165.1, 'left'))
    h.talones(ds)


def pagina_salidas(h):
    h.texto('Etapa de potencia', 25.4, 25.4, 2.0, True)
    h.texto('ULN2003AN: siete Darlington con diodos de rueda libre hacia COM. Solo una carga activa a la vez (decodificador).', 25.4, 30.48)
    u = h.pieza('U11', 58.42, 111.76, ref_at=(45.72, 93.98, 'left'), val_at=(58.42, 93.98, 'left'))
    h.talones(u, omitir=('10', '11', '6', '7'), largo=5.08)
    h.barra(u, ['6', '7'], 'GND')
    h.nc(*u.xy('10'))
    h.nc(*u.xy('11'))
    filas = [('V1', 'J6', 'Bomba del ingrediente 1'), ('V2', 'J7', 'Bomba del ingrediente 2'), ('V3', 'J8', 'Bomba del ingrediente 3'),
             ('MX', 'J9', 'Motor mezclador'), ('V0', 'J10', 'Bomba de vaciado')]
    y0, dy = 50.8, 42.0
    for k, (nom, jref, titulo) in enumerate(filas):
        y = y0 + k * 41.91
        yo = y + 22.86
        red = 'OUT_' + nom
        c = next(p for p in D.PIEZAS if p['ref'].startswith('C') and set(p['pines'].values()) == {'VLOAD', red})
        r = next(p for p in D.PIEZAS if p['ref'].startswith('R') and set(p['pines'].values()) == {'VLOAD', 'LED_' + nom})
        led = next(p for p in D.PIEZAS if p['ref'].startswith('D') and red in p['pines'].values())
        xc, xr, xj = 203.2, 165.1, 256.54
        ci = h.pieza(c['ref'], xc, y + 11.43, ref_at=(xc + 2.54, y + 10.16, 'left'), val_at=(xc + 2.54, y + 12.7, 'left'))
        ri = h.pieza(r['ref'], xr, y + 6.35, ref_at=(xr + 2.54, y + 5.08, 'left'), val_at=(xr + 2.54, y + 7.62, 'left'))
        di = h.pieza(led['ref'], xr, y + 17.78, rot=90, ref_at=(xr + 2.54, y + 16.51, 'left'), val_at=(xr + 2.54, y + 19.05, 'left'))
        j = h.pieza(jref, xj, y + 2.54, ref_at=(xj + 2.54, y - 1.27, 'left'), val_at=(xj + 2.54, y + 6.35, 'left'))
        h.etiqueta('VLOAD', 149.86, y, 180)
        h.linea((149.86, y), (xr, y), (xc, y), j.xy('1')[0:2] if abs(j.xy('1')[1] - y) < 1e-6 else (j.xy('1')[0] - 2.54, y))
        h.union(xr, y)
        h.union(xc, y)
        if abs(j.xy('1')[1] - y) > 1e-6:
            h.linea((j.xy('1')[0] - 2.54, y), (j.xy('1')[0] - 2.54, j.xy('1')[1]), j.xy('1'))
        h.linea((xr, y), ri.xy('1'))
        h.linea(ri.xy('2'), di.xy('2'))
        h.etiqueta('LED_' + nom, xr, y + 12.065)
        h.linea((xc, y), ci.xy('1'))
        h.linea(di.xy('1'), (xr, yo), (xc, yo), (xj - 10.16, yo), (xj - 10.16, j.xy('2')[1]), j.xy('2'))
        h.linea(ci.xy('2'), (xc, yo))
        h.union(xc, yo)
        h.etiqueta(red, xr + 12.7, yo)
        h.texto(nom + ': ' + titulo, xj + 5.08, y + 8.89)


def pagina_lectura(h):
    h.texto('Lectura con una ESP32 DevKit V1', 25.4, 25.4, 2.0, True)
    h.texto('Dos multiplexores 4051 con selector común: S2 S1 S0 eligen el canal y Z1 y Z2 entregan las dos señales a la vez.', 25.4, 30.48)
    h.texto('RN4 mantiene el selector en 0 sin ESP32. Los selectores tienen niveles TTL y aceptan sus 3,3 V.', 25.4, 34.29)
    filas = [('U14', 76.2, 'Z1'), ('U15', 137.16, 'Z2')]
    for ref, y, z in filas:
        u = h.pieza(ref, 76.2, y, ref_at=(66.04, y - 20.32, 'left'), val_at=(78.74, y - 20.32, 'left'))
        h.talones(u, omitir=('6', '7'))
        h.barra(u, ['6', '7'], 'GND', largo=5.08)
        h.texto('Salida ' + z, 104.14, y - 12.7, 1.27, True)
        for k, s in enumerate(D.CANALES[ref]):
            h.texto(f'{k}: {s}', 104.14, y - 8.89 + k * 3.81)
    xr = 152.4

    def resistencia(a, b, y):
        ref = next(p['ref'] for p in D.PIEZAS if p['ref'].startswith('R') and set(p['pines'].values()) == {a, b})
        h.talones(h.pieza(ref, xr, y, rot=90, ref_at=(xr, y - 3.81), val_at=(xr, y + 3.81)))

    h.texto('Divisores de Z1 y Z2', xr - 15.24, 53.34, 1.5, True)
    for k, z in enumerate(('Z1', 'Z2')):
        resistencia('MON_' + z, z, 63.5 + k * 25.4)
        resistencia(z, 'GND', 76.2 + k * 25.4)
    h.texto('Serie de los selectores', xr - 15.24, 121.92, 1.5, True)
    for k in range(3):
        resistencia(f'ESP_S{k}', f'SEL{k}', 132.08 + k * 12.7)
    h.talones(h.pieza('RN4', 182.88, 142.24, ref_at=(175.26, 132.08, 'left'), val_at=(182.88, 132.08, 'left')), largo=5.08)
    h.texto('Zócalos de la ESP32', 205.74, 53.34, 1.5, True)
    h.talones(h.pieza('J11', 218.44, 88.9, ref_at=(205.74, 66.04, 'left'), val_at=(218.44, 66.04, 'left')))
    h.talones(h.pieza('J12', 281.94, 88.9, ref_at=(269.24, 66.04, 'left'), val_at=(281.94, 66.04, 'left')))
    h.texto('OLED por I2C', 205.74, 124.46, 1.5, True)
    h.talones(h.pieza('J13', 218.44, 137.16, ref_at=(210.82, 129.54, 'left'), val_at=(210.82, 146.05, 'left')))
    for k, t in enumerate(('La ESP32 se alimenta por su USB: VIN queda sin conectar y J11 y J12 solo le dan GND y señales.',
                           '10 kΩ y 18 kΩ dejan Z1 y Z2 en unos 3,2 V y limitan la corriente si la ESP32 está apagada.',
                           'La serie de 1 kΩ limita la corriente si la ESP32 pone un selector en alto con la placa apagada.',
                           'J13 lleva GND, 3V3, SCL y SDA. Los 3,3 V salen de la ESP32 y no tocan ningún otro riel.',
                           'La fila izquierda tiene dos columnas en la PCB, para 25,4 o 22,86 mm entre filas: se suelda solo una.')):
        h.texto(t, 205.74, 160.02 + k * 3.81)


def raiz():
    h = Hoja()
    h.texto(D.TITULO + ' — Mezclador secuencial de líquidos', 25.4, 20.32, 2.54, True)
    h.texto(f'{D.COMPANIA}. Autores: {D.AUTORES}. Revisión {D.REVISION}.', 25.4, 27.94, 1.52)
    h.texto('Batería recargable por conector de barril. Lógica 74HC a 5 V, tres flip-flops de estado, alarma de estado inválido, temporizador de 4 bits con display y lectura por multiplexores.', 25.4, 32.0, 1.27)
    for index, (page, title) in enumerate(D.PAGINAS.items(), 2):
        sid = uid('sheet', page)
        col, row = (index - 2) % 3, (index - 2) // 3
        x, y = 25.4 + 114.3 * col, 50.8 + 58.42 * row
        h.items.append(['sheet', ['at', x, y], ['size', 96.52, 38.1], ['exclude_from_sim', 'no'], ['in_bom', 'yes'], ['on_board', 'yes'], ['dnp', 'no'],
                        ['stroke', ['width', 0.254], ['type', 'solid']], ['fill', ['color', 245, 248, 255, 1]], ['uuid', Q(sid)],
                        ['property', Q('Sheetname'), Q(page), ['at', x, y - 1.27, 0], fuente('left bottom')],
                        ['property', Q('Sheetfile'), Q(page + '.kicad_sch'), ['at', x, y + 39.37, 0], fuente('left top')],
                        ['instances', ['project', Q(D.PROYECTO), ['path', Q(RUTA), ['page', Q(str(index))]]]]])
        h.texto(title, x + 3.81, y + 7.62, 1.27)
    y = 170.18
    h.texto('Secuencia', 25.4, y, 1.8, True)
    for k, t in enumerate(['Init (START) → Fill_1: V1 hasta L1 → Fill_2: V2 hasta L2 → NI=1: Fill_3: V3 hasta L3 → Mix: MX durante D → Empty: V0 hasta L0 → Init',
                           'NI=0: de Fill_2 a Mix directamente. Fuera de Mix el temporizador mantiene D, de SW1; en Mix cuenta hacia abajo hasta 0.',
                           'STOP y el encendido borran el registro sin esperar al reloj; todas las salidas se apagan de inmediato.',
                           'Estados 100 y 101: ALARMA encendida y cargas apagadas hasta STOP. SW1.4 (TEST) los fuerza desde Init para demostrarlo.']):
        h.texto(t, 25.4, y + 5.08 + k * 4.5)
    # Logo del proyecto
    try:
        from PIL import Image
        im = Image.open(ROOT_DIR / 'PCB/logo/logo.png').convert('RGB')
        im.thumbnail((360, 360))
        buf = BytesIO()
        im.save(buf, 'PNG', optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode()
        lineas = [Q(b64[i:i + 76]) for i in range(0, len(b64), 76)]
        # A 1 píxel = 25,4/300 mm a escala 1: 360 px = 30,5 mm
        h.items.append(['image', ['at', 372.0, 45.0], ['scale', 1.5], ['uuid', Q(h._id('img'))], ['data'] + lineas])
    except ImportError:
        pass
    h.guardar()


def main():
    if any(n.startswith('~') and n.endswith('.lck') for n in os.listdir(OUT)):
        sys.exit('KiCad tiene el proyecto abierto; cerrarlo antes de regenerar.')
    from gen_package_lib import main as biblioteca
    biblioteca()
    for f_old in OUT.glob('*.kicad_sch'):
        f_old.unlink()
    dib = dict(Alimentacion=pagina_alimentacion, Entradas=pagina_entradas, Maquina=pagina_maquina, Tiempo=pagina_tiempo, Salidas=pagina_salidas, Lectura=pagina_lectura)
    for index, (page, title) in enumerate(D.PAGINAS.items(), 2):
        h = Hoja(page + '.kicad_sch', title, index, uid('sheet', page), page)
        dib[page](h)
        h.guardar()
    raiz()
    pro = OUT / (D.PROYECTO + '.kicad_pro')
    if pro.exists():
        d = json.loads(pro.read_text())
        d['sheets'] = [[ROOT, 'Root']] + [[uid('sheet', p), p] for p in D.PAGINAS]
        pro.write_text(json.dumps(d, indent=2) + '\n')
    print('Esquemático generado:', len(D.PIEZAS), 'piezas,', len(D.PAGINAS), 'hojas')


if __name__ == '__main__':
    main()

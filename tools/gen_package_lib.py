#!/usr/bin/env python3
"""Biblioteca del proyecto: símbolos 74HC y huellas de la bornera de 3,5 mm y del conector de barril.

Las compuertas toman el dibujo de la biblioteca 74xx de KiCad, de igual pinout que los SN74HC.
HC175, HC238 y HC40103 se dibujan desde la tabla de pines de devices.py.
"""
import copy
import shutil
from pathlib import Path

from devices import DEVICES, NOMBRES_SIMBOLO, SIMBOLOS_KICAD
from sexp import Q, dump, parse

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'kicad'
SYMDIR = Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols')


def effect(size=1.0):
    return ['effects', ['font', ['size', size, size]]]


def simbolo_cuerpo(kind, pp):
    """Símbolo de un solo cuerpo: entradas a la izquierda, salidas a la derecha, alimentación arriba y abajo."""
    nombre = NOMBRES_SIMBOLO[kind]
    izq = [(n, d) for n, d in pp.items() if d[1] == 'input']
    der = [(n, d) for n, d in pp.items() if d[1] == 'output']
    filas = max(len(izq), len(der))
    alto = 2.54 * (filas + 1)
    h = round(alto / 2 / 2.54) * 2.54
    hw = 10.16
    d = ['symbol', Q(nombre), ['pin_names', ['offset', 1.016]], ['exclude_from_sim', 'no'], ['in_bom', 'yes'], ['on_board', 'yes'],
         ['property', Q('Reference'), Q('U'), ['at', -hw, h + 1.27, 0], ['effects', ['font', ['size', 1.27, 1.27]], ['justify', 'left']]],
         ['property', Q('Value'), Q(nombre), ['at', -hw, -h - 1.27, 0], ['effects', ['font', ['size', 1.27, 1.27]], ['justify', 'left']]],
         ['property', Q('Footprint'), Q(''), ['at', 0, 0, 0], ['hide', 'yes'], effect()],
         ['property', Q('Datasheet'), Q(''), ['at', 0, 0, 0], ['hide', 'yes'], effect()],
         ['property', Q('Description'), Q('Pinout del fabricante; ver datasheets/revB'), ['at', 0, 0, 0], ['hide', 'yes'], effect()]]
    cuerpo = ['symbol', Q(nombre + '_1_1'),
              ['rectangle', ['start', -hw, h], ['end', hw, -h], ['stroke', ['width', 0.254], ['type', 'default']], ['fill', ['type', 'background']]]]

    def pin(n, etiqueta, x, y, ang, tipo):
        cuerpo.append(['pin', tipo, 'line', ['at', x, y, ang], ['length', 5.08], ['name', Q(etiqueta), effect()], ['number', Q(n), effect()]])

    for lista, x, ang in ((izq, -hw - 5.08, 0), (der, hw + 5.08, 180)):
        for i, (n, (etq, tipo)) in enumerate(lista):
            pin(n, etq, x, h - 2.54 * (i + 1), ang, tipo)
    for n, (etq, tipo) in pp.items():
        if tipo == 'power_in':
            pin(n, etq, 0, -h - 5.08 if etq == 'GND' else h + 5.08, 90 if etq == 'GND' else 270, tipo)
    d.append(cuerpo)
    return d


def simbolo_kicad(kind):
    """Copia un símbolo de 74xx con el nombre del encapsulado 74HC que se compra."""
    origen = SIMBOLOS_KICAD[kind]
    lib = parse((SYMDIR / '74xx.kicad_sym').read_text(encoding='utf8'))[0]

    def buscar(n):
        return next(x for x in lib if isinstance(x, list) and x[:2] == ['symbol', n])

    s = copy.deepcopy(buscar(origen))
    ext = [x for x in s if isinstance(x, list) and x and x[0] == 'extends']
    if ext:      # p. ej. 74LS14 hereda de 74HC14
        origen = str(ext[0][1])
        s = copy.deepcopy(buscar(origen))
    nombre = NOMBRES_SIMBOLO[kind]
    s[1] = Q(nombre)
    for it in s:
        if isinstance(it, list) and it:
            if it[0] == 'symbol':
                it[1] = Q(str(it[1]).replace(origen, nombre, 1))
            elif it[0] == 'property' and str(it[1]) == 'Value':
                it[2] = Q(nombre)
    return s


def simbolo_mcp1702():
    """MCP1702 en TO-92: el dibujo del 78L05 con su orden de pines, 1 GND, 2 VIN, 3 VOUT."""
    lib = parse((SYMDIR / 'Regulator_Linear.kicad_sym').read_text(encoding='utf8'))[0]
    s = copy.deepcopy(next(x for x in lib if isinstance(x, list) and x[:2] == ['symbol', 'MC78L05_TO92']))
    nombre = 'MCP1702-5002E-TO'
    s[1] = Q(nombre)
    mapa = {'GND': '1', 'VI': '2', 'VO': '3'}

    def renumerar(x):
        for y in x:
            if isinstance(y, list) and y:
                if y[0] == 'pin':
                    n = str(next(z for z in y if isinstance(z, list) and z[0] == 'name')[1])
                    next(z for z in y if isinstance(z, list) and z[0] == 'number')[1] = Q(mapa[n])
                else:
                    renumerar(y)

    renumerar(s)
    for it in s:
        if isinstance(it, list) and it:
            if it[0] == 'symbol':
                it[1] = Q(str(it[1]).replace('MC78L05_TO92', nombre, 1))
            elif it[0] == 'property' and str(it[1]) == 'Value':
                it[2] = Q(nombre)
    return s


def huella_bornera():
    """Same Sky TB0011-350-02: paso 3,50; agujero 1,10; cuerpo 7,00 × 6,90 × 8,50; pines centrados en 3,45.

    Con 0° el cable entra por el lado -y. Dos bloques a 7,00 mm encajan entre sí, por eso el patio coincide con el cuerpo.
    """
    x1, y1, x2, y2 = -1.75, -3.45, 5.25, 3.45
    L = ['(footprint "Terminal_TB0011_350_02" (version 20260206) (generator "SequentialLiquidControl") (layer "F.Cu")',
         '(descr "Bornera de tornillo Same Sky TB0011-350-02, paso 3,50 mm; datasheets/revB/tb0011_350.pdf")',
         '(tags "terminal block screw 3.5mm") (attr through_hole)',
         f'(property "Reference" "REF**" (at 1.75 {y2 + 1.3}) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         f'(property "Value" "TB0011-350-02" (at 1.75 {y2 + 2.8}) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))']
    for capa, ancho in (('F.CrtYd', 0.05), ('F.Fab', 0.1)):
        for p, q in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
            L.append(f'(fp_line (start {p[0]} {p[1]}) (end {q[0]} {q[1]}) (stroke (width {ancho}) (type solid)) (layer "{capa}"))')
    # Serigrafía solo al frente y atrás: los bloques vecinos encajan por los costados
    for y in (y1 + 0.05, y2 - 0.05):
        L.append(f'(fp_line (start {x1 + 0.15} {y}) (end {x2 - 0.15} {y}) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))')
    # Marca de la entrada del cable
    L.append(f'(fp_line (start {x1 + 0.6} {y1 + 0.9}) (end {x2 - 0.6} {y1 + 0.9}) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))')
    L.append('(pad "1" thru_hole roundrect (at 0 0) (size 2.2 2.2) (drill 1.1) (layers "*.Cu" "*.Mask") (roundrect_rratio 0.2))')
    L.append('(pad "2" thru_hole circle (at 3.5 0) (size 2.2 2.2) (drill 1.1) (layers "*.Cu" "*.Mask"))')
    # Modelo ilustrativo de otra bornera del mismo paso. Girado 180° para que el cable entre por -y, con el pin 2
    # de vuelta sobre su pad, y a 0,8 de fondo para aproximar los 6,9 mm del TB0011 en vez de sus 8,6 mm.
    L.append('(model "${KICAD10_3DMODEL_DIR}/TerminalBlock_Phoenix.3dshapes/TerminalBlock_Phoenix_PT-1,5-2-3.5-H_1x02_P3.50mm_Horizontal.step" '
             '(offset (xyz 3.5 0 0)) (scale (xyz 1 0.8 1)) (rotate (xyz 0 0 180)))')
    L.append(')')
    (OUT / 'LiquidMixer.pretty' / 'Terminal_TB0011_350_02.kicad_mod').write_text('\n'.join(L) + '\n', encoding='utf8')


def main():
    (OUT / 'LiquidMixer.pretty').mkdir(parents=True, exist_ok=True)
    doc = ['kicad_symbol_lib', ['version', 20241209], ['generator', Q('SequentialLiquidControl')]]
    for kind in SIMBOLOS_KICAD:
        doc.append(simbolo_kicad(kind))
    for kind, pp in DEVICES.items():
        doc.append(simbolo_cuerpo(kind, pp))
    doc.append(simbolo_mcp1702())
    (OUT / 'LiquidMixer.kicad_sym').write_text(dump(doc) + '\n', encoding='utf8')
    (OUT / 'sym-lib-table').write_text('(sym_lib_table (version 7) (lib (name "LiquidMixer") (type "KiCad") (uri "${KIPRJMOD}/LiquidMixer.kicad_sym") (options "") (descr "CI 74HC del proyecto")))\n')
    (OUT / 'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "LiquidMixer") (type "KiCad") (uri "${KIPRJMOD}/LiquidMixer.pretty") (options "") (descr "Bornera de 3,5 mm y conector de barril")))\n')
    huella_bornera()
    # El conector de barril es el mismo de MUX7 (Same Sky PJ-202A)
    shutil.copy(ROOT / 'tools/recursos/BarrelJack_Horizontal.kicad_mod', OUT / 'LiquidMixer.pretty/BarrelJack_Horizontal.kicad_mod')
    print('Biblioteca del proyecto generada')


if __name__ == '__main__':
    main()

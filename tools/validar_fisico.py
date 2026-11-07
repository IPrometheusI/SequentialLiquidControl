#!/usr/bin/env python3
"""Compara el circuito, pin a pin, contra el diagrama de estados del enunciado.

Sin argumentos usa las redes de design.py; con un .net usa las que KiCad exportó.
El oráculo es validar_logica.oracle, transcrito de la Figura 1 de forma independiente del circuito.
"""
import itertools
import json
import sys
from pathlib import Path

from pin_model import PINES_4511, SEGMENTOS_4511, Model, physical_parts
from validar_logica import oracle

ROOT = Path(__file__).resolve().parents[1]
SALIDAS = {'V0': 'S7_V0', 'V1': 'S1_V1', 'V2': 'S3_V2', 'V3': 'S2_V3', 'MX': 'S6_MX'}
NIVELES = ('L0', 'L1', 'L2', 'L3')
# Pines del display 5101AS, de su hoja de datos, y señal esperada en cada canal de lectura
PINES_DISPLAY = dict(a=7, b=6, c=4, d=2, e=1, f=9, g=10)
CANALES = {'U14': ['S1_V1', 'S3_V2', 'S2_V3', 'S6_MX', 'S7_V0', 'ALARM_N', 'START', 'RESET_N'],
           'U15': ['L0', 'L1', 'L2', 'L3', 'Q0', 'Q1', 'Q2', 'Q3']}


def poner(m, L0=0, L1=0, L2=0, L3=0, NI=0, START=0, STOP=0, TEST=0):
    """Traduce el nivel de cada entrada a su nodo físico: contacto cerrado = RAW bajo."""
    m.set(RAW_L0=int(not L0), RAW_L1=int(not L1), RAW_L2=int(not L2), RAW_L3=int(not L3),
          RAW_START=int(not START), RAW_STOP=int(bool(STOP)), NI_N=int(not NI), TEST_N=int(not TEST))


def fijar_tiempo(m, dato):
    """Un interruptor en ON pone su bit en 1: el contador carga D."""
    for k in range(4):
        m.external['D' + str(k)] = (dato >> k) & 1
    m.set()


def activas(m):
    return [k for k, n in SALIDAS.items() if m.v[n]]


def exhaustivo(parts):
    """Todos los estados válidos con todas las entradas, contra el oráculo."""
    m = Model(parts)
    casos = 0
    for state in ESTADOS_VALIDOS:
        for bits in itertools.product((0, 1), repeat=6):
            i = dict(zip(('L0', 'L1', 'L2', 'L3', 'NI', 'START'), bits))
            for count in (0, 1, 15):
                poner(m, **i)
                m.force(state, count)
                tz = int(state == 6 and count == 0)
                esperado = oracle(state, dict(i, STOP=0, TZ=tz))
                assert m.v['DA'] == esperado['DA'] and m.v['DB'] == esperado['DB'] and m.v['DC'] == esperado['DC'], (state, i, count)
                for k, net in SALIDAS.items():
                    assert m.v[net] == esperado[k], (k, state, i)
                # /LOAD = S6: carga fuera de Mix y cuenta hacia abajo durante todo Mix
                assert m.v[m.cnt['pines']['11']] == int(state == 6), ('LOAD', state)
                assert m.v[m.cnt['pines']['4']] == 0 and m.v[m.cnt['pines']['5']] == 1, 'CTEN o D/U'
                assert m.v['ALARM_N'] == 1, ('falsa alarma', state)
                assert len(activas(m)) <= 1
                casos += 1
    return casos


ESTADOS_VALIDOS = [0, 1, 3, 2, 6, 7]


def ciclo(parts, ni, dato):
    """Un ciclo completo de operación con los sensores respondiendo a cada etapa."""
    m = Model(parts)
    poner(m, NI=ni, STOP=1)
    fijar_tiempo(m, dato)
    m.edge()
    assert m.state == 0
    poner(m, NI=ni)
    for _ in range(3):
        m.edge()
        assert m.state == 0, 'Arranca sin START'
    poner(m, NI=ni, START=1)
    visitados, mezcla, mostrados = [], 0, []
    niveles = dict(L0=0, L1=0, L2=0, L3=0)
    for t in range(80):
        s = m.state
        if not visitados or visitados[-1] != s:
            visitados.append(s)
        if s == 1:
            niveles.update(L1=1)
        if s == 3:
            niveles.update(L2=1)
        if s == 2:
            niveles.update(L3=1)
        if s == 7:
            niveles.update(L0=1)
        poner(m, NI=ni, START=int(t == 0), **niveles)
        mezcla += m.v['S6_MX']
        if m.v['S6_MX']:
            mostrados.append(m.count)
        assert len(activas(m)) <= 1 and m.v['ALARM_N'] == 1
        m.edge()
        if t > 0 and m.state == 0 and len(visitados) > 2:
            break
    assert m.state == 0, (ni, dato, 'no terminó', m.state)
    esperado = [0, 1, 3, 2, 6, 7] if ni else [0, 1, 3, 6, 7]
    assert visitados == esperado, (ni, dato, visitados)
    assert mezcla == dato + 1, (ni, dato, mezcla)
    assert mostrados == list(range(dato, -1, -1)), (ni, dato, mostrados)
    return mezcla


def stop_asincrono(parts):
    """STOP apaga la salida y vuelve a Init en cualquier estado, sin esperar reloj."""
    n = 0
    for state in ESTADOS_VALIDOS + [4, 5]:
        m = Model(parts)
        poner(m)
        m.force(state, 5)
        poner(m, STOP=1)
        assert m.state == 0 and not activas(m) and m.v['ALARM_N'] == 1, state
        m.edge()
        assert m.state == 0, state
        n += 1
    return n


def alarma(parts):
    """Los estados inválidos encienden ALARMA, sin salidas, y quedan retenidos hasta STOP."""
    n = 0
    for state in (4, 5):
        for bits in itertools.product((0, 1), repeat=6):
            m = Model(parts)
            poner(m, **dict(zip(('L0', 'L1', 'L2', 'L3', 'NI', 'START'), bits)))
            m.force(state)
            assert m.v['ALARM_N'] == 0 and not activas(m), state
            m.edge()
            assert m.state == 4 and m.v['ALARM_N'] == 0 and not activas(m), (state, m.state)
            m.edge()
            assert m.state == 4
            n += 1
    # Interruptor de prueba: desde Init fuerza un estado inválido; solo STOP lo borra
    m = Model(parts)
    poner(m)
    m.edge()
    poner(m, TEST=1)
    m.edge()
    assert m.state == 4 and m.v['ALARM_N'] == 0
    poner(m)
    m.edge()
    assert m.state == 4 and m.v['ALARM_N'] == 0
    poner(m, STOP=1)
    assert m.state == 0 and m.v['ALARM_N'] == 1
    return n


def contador(parts):
    """Carga asíncrona, cuenta regresiva y TZ del SN74HC191 con todos los valores de D."""
    m = Model(parts)
    casos = 0
    poner(m, STOP=1)
    m.edge()
    poner(m)
    for dato in range(16):
        fijar_tiempo(m, dato)
        # Fuera de Mix el contador muestra D y TZ queda inactivo, aun con D = 0
        m.force(0, 15)
        assert m.count == dato and m.v['TZ_N'] == 1, dato
        m.edge()
        assert m.count == dato
        # Entrada a Mix: Fill_3 con L3. El primer periodo sigue mostrando D.
        poner(m, L3=1)
        m.force(2)
        m.edge()
        assert m.count == dato and m.state == 6, (dato, m.count, m.state)
        poner(m)
        pasos = 0
        while m.count != 0:
            assert m.v['TZ_N'] == 1 and m.state == 6
            m.edge()
            pasos += 1
        assert pasos == dato and m.v['TZ_N'] == 0 and m.state == 6, dato
        m.edge()
        # Al salir de Mix vuelve a cargar D sin esperar al reloj
        assert m.state == 7 and m.count == dato, (dato, m.state, m.count)
        casos += 1
    return casos


def ecuaciones(parts):
    """Ecuaciones de la máquina de estados, impresas en la cara inferior, y sus salidas, contra el circuito en todos los estados."""
    m = Model(parts)
    casos = 0
    for estado in range(8):
        a, b, c = (estado >> 2) & 1, (estado >> 1) & 1, estado & 1
        s = [int(estado == n) for n in range(8)]
        for l0, l1, l2, l3, ni, start, test in itertools.product((0, 1), repeat=7):
            for cuenta in (0, 7):
                poner(m, L0=l0, L1=l1, L2=l2, L3=l3, NI=ni, START=start, TEST=test)
                m.force(estado, cuenta)
                assert m.state == estado, estado
                tz = s[6] and m.count == 0
                da = (a and not (s[7] and l0)) or (s[3] and l2 and not ni) or (s[2] and l3) or test
                db = (s[1] and l1) or (b and not (s[7] and l0))
                dc = (s[0] and start) or ((not a) and c and not (b and l2)) or tz or (s[7] and not l0)
                assert (m.v['DA'], m.v['DB'], m.v['DC']) == (int(bool(da)), int(bool(db)), int(bool(dc))), (estado, l0, l1, l2, l3, ni, start, test, cuenta)
                assert all(m.v[n] == s[k] for n, k in (('S1_V1', 1), ('S3_V2', 3), ('S2_V3', 2), ('S6_MX', 6), ('S7_V0', 7))), estado
                assert m.v['TZ_N'] == int(not tz) and m.v[m.cnt['pines']['11']] == s[6], estado
                # ALARM_N baja y enciende el LED: ALARMA = A·/B
                assert m.v['ALARM_N'] == int(not (a and not b)), estado
                casos += 1
    # STOP borra el registro desde cualquier estado
    for estado in range(8):
        poner(m)
        m.force(estado)
        poner(m, STOP=1)
        assert m.state == 0, estado
    return casos


def display(parts):
    """Cableado del CD4511 al display, por resistencias, y cifra mostrada con cada cuenta."""
    por_ref = {p['ref']: p for p in parts}
    u16, ds = por_ref['U16']['pines'], por_ref['DS1']['pines']
    assert ds['3'] == ds['8'] == 'GND', 'Cátodo común'
    assert u16['3'] == u16['4'] == '+5V' and u16['5'] == 'GND', 'LT, BL o LE'
    for seg, pin in PINES_4511.items():
        res = [p for p in parts if p['ref'].startswith('R') and not p['ref'].startswith('RN') and u16[str(pin)] in p['pines'].values()]
        assert len(res) == 1, ('resistencia de segmento', seg)
        otra = next(n for n in res[0]['pines'].values() if n != u16[str(pin)])
        assert ds[str(PINES_DISPLAY[seg])] == otra, ('segmento', seg, res[0]['ref'])

    def mostrado(m):
        return {seg for seg, pin in PINES_4511.items() if m.v[u16[str(pin)]]}

    casos = 0
    for valor in range(16):
        esperado = set(SEGMENTOS_4511.get(valor, ''))
        # Contando durante Mix
        m = Model(parts)
        m.force(6, valor)
        assert m.count == valor and mostrado(m) == esperado, ('Mix', valor, mostrado(m))
        # Fuera de Mix muestra el tiempo programado
        m = Model(parts)
        fijar_tiempo(m, valor)
        assert m.state == 0 and mostrado(m) == esperado, ('Init', valor, mostrado(m))
        casos += 2
    return casos


def lectura(parts):
    """Selector, salidas y señal de cada canal hasta la ESP32, y conexiones del OLED."""
    por_ref = {p['ref']: p for p in parts}
    j = por_ref['J11']['pines']
    der = por_ref['J12']['pines']
    oled = por_ref['J13']['pines']
    rn4 = por_ref['RN4']['pines']
    assert j['14'] == der['14'] == oled['1'] == rn4['1'] == 'GND', 'GND de la ESP32, del OLED o de RN4'

    def libre(red):
        return red is None or red.startswith('unconnected')

    # La ESP32 va por USB: VIN sin conectar, y sus 3,3 V solo llegan al OLED
    assert libre(j.get('15')), 'VIN de la ESP32 debe quedar sin conectar'
    assert der['15'] == oled['2'], '3V3 del OLED'
    assert [p['ref'] for p in parts if der['15'] in p['pines'].values()] == ['J12', 'J13'], '3V3 toca otro componente'
    assert der['2'] == oled['3'] and der['5'] == oled['4'], 'SCL o SDA del OLED'
    # Solo las señales previstas llegan a la ESP32
    usados = {str(n) for n in (4, 5, 8, 9, 10, 14)}
    assert all(libre(r) for n, r in j.items() if n not in usados), 'Pin de J11 de más'
    assert all(libre(r) for n, r in der.items() if n not in {'2', '5', '14', '15'}), 'Pin de J12 de más'
    salidas = {}
    for ref, pin_j in (('U14', '4'), ('U15', '5')):
        u = por_ref[ref]['pines']
        assert u['6'] == u['7'] == 'GND', ('E o VEE', ref)
        for pin_sel, pin_u in (('8', '11'), ('9', '10'), ('10', '9')):
            assert u[pin_u] in rn4.values(), ('pull-down del selector', ref, pin_u)
            res = [p for p in parts if p['ref'].startswith('R') and set(p['pines'].values()) == {j[pin_sel], u[pin_u]}]
            assert len(res) == 1 and res[0]['valor'] == '1k', ('serie del selector', ref, pin_u)
        res = [p for p in parts if p['ref'].startswith('R') and set(p['pines'].values()) == {u['3'], j[pin_j]}]
        assert len(res) == 1 and res[0]['valor'] == '10k', ('serie de salida', ref)
        res = [p for p in parts if p['ref'].startswith('R') and set(p['pines'].values()) == {j[pin_j], 'GND'}]
        assert len(res) == 1 and res[0]['valor'] == '18k', ('divisor de salida', ref)
        salidas[ref] = u['3']
    m = Model(parts)
    casos = 0
    for estado in (0, 1, 3, 2, 6, 7, 4):
        for bits in itertools.product((0, 1), repeat=4):
            for cuenta in (0, 5, 10, 15):
                poner(m, **dict(zip(NIVELES, bits)))
                m.force(estado, cuenta)
                for canal in range(8):
                    m.set(SEL0=canal & 1, SEL1=(canal >> 1) & 1, SEL2=(canal >> 2) & 1)
                    for ref, senales in CANALES.items():
                        assert m.v[salidas[ref]] == m.v[senales[canal]], (ref, canal, estado, bits, cuenta)
                        casos += 1
    return casos


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else None
    parts = physical_parts(path)
    combinaciones = exhaustivo(parts)
    ciclos = sum(1 for ni, d in itertools.product((0, 1), range(16)) if ciclo(parts, ni, d))
    paradas = stop_asincrono(parts)
    invalidos = alarma(parts)
    cuentas = contador(parts)
    formulas = ecuaciones(parts)
    cifras = display(parts)
    lecturas = lectura(parts)
    out = dict(origen='pines de KiCad' if path else 'pines de design.py', combinaciones=combinaciones, ciclos=ciclos,
               stop_estados=paradas, alarma_casos=invalidos, contador_valores=cuentas, ecuaciones_casos=formulas, display_casos=cifras, lectura_casos=lecturas, fallos=0,
               mezcla='D + 1 periodos de reloj', referencia='Oráculo de validar_logica.py, Figura 1 del enunciado')
    carpeta = ROOT / 'build/physical'
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / ('pins_kicad.json' if path else 'pins_design.json')).write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
    print(out)


if __name__ == '__main__':
    main()

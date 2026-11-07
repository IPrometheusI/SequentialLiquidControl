#!/usr/bin/env python3
"""Compara el circuito, pin a pin, contra el diagrama de estados del enunciado.

Sin argumentos usa las redes de design.py; con un .net usa las que KiCad exportó.
El oráculo es validar_logica.oracle, transcrito de la Figura 1 de forma independiente del circuito.
"""
import itertools
import json
import sys
from pathlib import Path

from pin_model import Model, physical_parts
from validar_logica import oracle

ROOT = Path(__file__).resolve().parents[1]
SALIDAS = {'V0': 'S7_V0', 'V1': 'S1_V1', 'V2': 'S3_V2', 'V3': 'S2_V3', 'MX': 'S6_MX'}
NIVELES = ('L0', 'L1', 'L2', 'L3')


def poner(m, L0=0, L1=0, L2=0, L3=0, NI=0, START=0, STOP=0, TEST=0):
    """Traduce el nivel de cada entrada a su nodo físico: contacto cerrado = RAW bajo."""
    m.set(RAW_L0=int(not L0), RAW_L1=int(not L1), RAW_L2=int(not L2), RAW_L3=int(not L3),
          RAW_START=int(not START), RAW_STOP=int(bool(STOP)), NI_N=int(not NI), TEST_N=int(not TEST))


def fijar_tiempo(m, dato):
    """Un interruptor en ON pone su bit en 0: el contador recibe 15 - D."""
    for k in range(4):
        m.external['D_N' + str(k)] = int(not (dato >> k) & 1)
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
                tz = int(state == 6 and count == 15)
                esperado = oracle(state, dict(i, STOP=0, TZ=tz))
                assert m.v['DA'] == esperado['DA'] and m.v['DB'] == esperado['DB'] and m.v['DC'] == esperado['DC'], (state, i, count)
                for k, net in SALIDAS.items():
                    assert m.v[net] == esperado[k], (k, state, i)
                assert m.v['PST'] == esperado['PST'], ('PST', state, i)
                # TM: habilita la cuenta durante todo Mix
                assert all(m.v[m.cnt['pines'][str(n)]] == int(state == 6) for n in (7, 10)), ('TM', state)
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
    visitados, mezcla, cargas = [], 0, 0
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
        cargas += m.v['PST']
        assert len(activas(m)) <= 1 and m.v['ALARM_N'] == 1
        m.edge()
        if t > 0 and m.state == 0 and len(visitados) > 2:
            break
    assert m.state == 0, (ni, dato, 'no terminó', m.state)
    esperado = [0, 1, 3, 2, 6, 7] if ni else [0, 1, 3, 6, 7]
    assert visitados == esperado, (ni, dato, visitados)
    assert cargas == 1, (ni, dato, cargas)
    assert mezcla == dato + 1, (ni, dato, mezcla)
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
    """Carga, cuenta, retención y RCO del SN74HC161 con todos los valores de D."""
    m = Model(parts)
    casos = 0
    poner(m, STOP=1)
    m.edge()
    poner(m)
    for dato in range(16):
        fijar_tiempo(m, dato)
        # Fuera de Mix el contador retiene y TZ queda en 0, aun con la cuenta en 15
        m.force(0, 15)
        assert m.v['TZ'] == 0 and m.v['TZ_N'] == 1
        m.edge()
        assert m.count == 15
        # Carga por PST: Fill_3 con L3
        poner(m, L3=1)
        m.force(2)
        assert m.v['PST_N'] == 0
        m.edge()
        assert m.count == 15 - dato and m.state == 6, (dato, m.count, m.state)
        poner(m)
        pasos = 0
        while m.count != 15:
            assert m.v['TZ_N'] == 1 and m.state == 6
            m.edge()
            pasos += 1
        assert pasos == dato and m.v['TZ_N'] == 0 and m.state == 6, dato
        m.edge()
        assert m.state == 7, dato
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
    out = dict(origen='pines de KiCad' if path else 'pines de design.py', combinaciones=combinaciones, ciclos=ciclos,
               stop_estados=paradas, alarma_casos=invalidos, contador_valores=cuentas, fallos=0,
               mezcla='D + 1 periodos de reloj', referencia='Oráculo de validar_logica.py, Figura 1 del enunciado')
    carpeta = ROOT / 'build/physical'
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / ('pins_kicad.json' if path else 'pins_design.json')).write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
    print(out)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Comprueba la parte analógica con los valores que tiene el circuito (design.py o netlist de KiCad).

Filtros de entrada y reset de encendido: transitorio en ngspice con umbrales del SN74HC14 a 4,5 V.
Reloj, reguladores y etapa de potencia: cálculo con los límites de cada hoja de datos.
No sustituye medir en banco: bombas y batería no tienen modelo publicado.
"""
import json
import math
import re
import subprocess
import sys
from pathlib import Path

from pin_model import physical_parts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/spice/analogico'
# SN74HC14 a VCC = 4,5 V, 25 °C (mín, típ, máx)
VT_MAS = (1.55, 2.5, 3.13)
VT_MENOS = (0.9, 1.6, 2.45)
# ULN2003A: VCE(sat) típica y máxima por corriente de colector en A
VCE = {0.10: (0.9, 1.1), 0.20: (1.0, 1.3), 0.35: (1.2, 1.6)}
TETA_TO220 = 60.0      # °C/W al aire, sin disipador; TI da 23,8 solo con la pestaña soldada a un plano
TETA_DIP16 = 66.7      # °C/W, ULN2003AN
LM1117_VREF = (1.225, 1.25, 1.27)   # sobre temperatura
LM1117_DROPOUT = 1.15  # V típico a 500 mA
LM1117_IADJ = 60e-6    # A típico
LM1117_ILIM = 0.8      # A mínimo
D1_VF = 0.45           # V, 1N5819 a 0,4 A
D2_VF = 0.85           # V, 1N4148 a 30 mA, con el display encendido
MCP1702_DROP = 0.2     # V, a 30 mA; la hoja da 0,625 V a 250 mA
BATERIA_MAH = 650      # CRCibernética BAT-CB2734
# ESP32: niveles de entrada de su hoja de datos, con VDD = 3,3 V
ESP32_VIH, ESP32_VMAX = 0.75 * 3.3, 3.3 + 0.3
HCT_VIH = 2.0          # V, selectores del CD74HCT4051
VD_PROTECCION = 0.6    # V, diodo de protección de una entrada
RON_4051_TIP, RON_4051_MAX = 0.09, 0.18    # kΩ, CD74HCT4051 a 4,5 V y 25 °C
# CD4511B a VDD = 5 V, 25 °C: VOH típica de 4,55 V sin carga y de 4,25 V a 5 mA
VOH_4511 = (4.55, 0.06)    # V, V/mA
VF_DISPLAY = 1.8           # V típico por segmento del 5101AS


def valor(texto):
    t = texto.split()[0].lower().replace('µ', 'u')
    m = re.match(r'^([\d.]+)([kmun]?)', t)
    return float(m.group(1)) * {'': 1, 'k': 1e3, 'm': 1e6, 'u': 1e-6, 'n': 1e-9}[m.group(2)]


def buscar(parts, prefijo, redes):
    return next(p for p in parts if p['ref'].startswith(prefijo) and set(p['pines'].values()) == set(redes))


def spice(nombre, lineas, medidas, tran='1u 40m'):
    OUT.mkdir(parents=True, exist_ok=True)
    ruta = OUT / (nombre + '.cir')
    ruta.write_text('\n'.join([f'* {nombre}'] + lineas + ['.control', 'tran ' + tran] + medidas + ['quit', '.endc', '.end']) + '\n')
    r = subprocess.run(['ngspice', '-b', ruta.name], cwd=OUT, capture_output=True, text=True, timeout=60)
    ruta.with_suffix('.log').write_text(r.stdout + r.stderr)
    if r.returncode:
        raise RuntimeError('ngspice falló: ' + nombre)
    return {k: float(v) for k, v in re.findall(r'^\s*(\w+)\s*=\s*([-+\d.eE]+)', r.stdout, re.M)}


def entradas(parts):
    """Contacto que cierra y abre: niveles estáticos fuera de los umbrales y tiempo de filtro."""
    res = []
    for nombre in ('L0', 'L1', 'L2', 'L3'):
        raw, contacto = 'RAW_' + nombre, 'CONTACT_' + nombre
        serie = buscar(parts, 'R', (contacto, raw))
        cap = buscar(parts, 'C', (raw, 'GND'))
        red_pull = next(p for p in parts if p['ref'] == 'RN1')
        assert raw in red_pull['pines'].values() and red_pull['pines']['1'] == '+5V'
        rp, rs, c = valor('10k'), valor(serie['valor']), valor(cap['valor'])
        cerrado = 5.25 * rs / (rp + rs)
        assert cerrado < VT_MENOS[0], (nombre, cerrado)
        m = spice('entrada_' + nombre, ['VCC vcc 0 4.75', 'Vctl ctl 0 PWL(0 1 5m 1 5.001m 0 45m 0)', f'Rp vcc raw {rp}', f'Rs raw contacto {rs}', f'C raw 0 {c}',
                                        'S contacto 0 ctl 0 SW1', '.model SW1 SW(Ron=0.1 Roff=1e12 Vt=0.5 Vh=0)', '.ic v(raw)=4.75'],
                  [f'meas tran cae WHEN v(raw)={VT_MENOS[1]} FALL=1', f'meas tran sube WHEN v(raw)={VT_MAS[1]} RISE=1'], tran='2u 45m')
        # El contacto cierra en t = 0 con el filtro cargado y abre a los 5 ms
        cierre_us = m['cae'] * 1e6
        apertura_ms = (m['sube'] - 5.001e-3) * 1e3
        assert 0 < cierre_us < 500 and 0.2 < apertura_ms < 5, (nombre, m)
        res.append(dict(entrada=nombre, nivel_cerrado_v=round(cerrado, 3), detecta_cierre_us=round(cierre_us, 1), detecta_apertura_ms=round(apertura_ms, 2)))
    return res


def reset(parts):
    """Encendido y STOP: RESET_N se mantiene bajo hasta que RAW_STOP cae bajo VT-."""
    r = buscar(parts, 'R', ('RAW_STOP', 'GND'))
    c = buscar(parts, 'C', ('+5V', 'RAW_STOP'))
    rv, cv = valor(r['valor']), valor(c['valor'])
    res = {}
    for nombre, vt in (('mas_corto', VT_MENOS[2]), ('tipico', VT_MENOS[1]), ('mas_largo', VT_MENOS[0])):
        m = spice('reset_' + nombre, ['* El riel sube en 2,5 ms: 47 uF cargados por el 78L05 a unos 100 mA', 'Vr rail 0 PWL(0 0 2.5m 5 100m 5)', f'C rail raw {cv}', f'R raw 0 {rv}'],
                  [f'meas tran fin WHEN v(raw)={vt} FALL=1'], tran='5u 40m')
        res[nombre + '_ms'] = round((m['fin'] - 2.5e-3) * 1e3, 2)
    # Mientras VCC sube, RAW_STOP sigue al riel: el borrado está activo desde que el CI funciona
    assert res['mas_corto_ms'] > 1.0, res
    # Fuga máxima del SN74HC14 (±1 µA) contra la resistencia a GND: debe quedar bajo VT- mínimo
    fuga = 1e-6 * rv
    assert fuga < VT_MENOS[0], fuga
    res['fuga_max_v'] = round(fuga, 3)
    return res


def reloj(parts):
    """T = 0,693 (Ra + 2 Rb) C del NE555, sin calibración: fija el valor nominal y las tolerancias."""
    ra = valor(buscar(parts, 'R', ('+5V', 'DISCH'))['valor'])
    rb = valor(buscar(parts, 'R', ('DISCH', 'RC_TIME'))['valor'])
    ct = valor(buscar(parts, 'C', ('RC_TIME', 'GND'))['valor'])
    u1 = next(p for p in parts if p['ref'] == 'U1')
    assert u1['pines']['2'] == u1['pines']['6'] == 'RC_TIME' and u1['pines']['7'] == 'DISCH' and u1['pines']['4'] == '+5V'

    def periodo(fa=1.0, fb=1.0, fc=1.0, itrig=0.0):
        # Con corriente de TRIG en la descarga, que dura algo más. Umbrales de 1/3 y 2/3 de 5 V.
        vt = itrig * rb * fb
        t_alto = 0.693 * (ra * fa + rb * fb) * ct * fc
        t_bajo = rb * fb * ct * fc * math.log((3.333 - vt) / (1.667 - vt))
        return t_alto + t_bajo, t_alto

    nominal, alto = periodo()
    assert abs(nominal - 1.0) < 0.02, nominal
    tipico = periodo(itrig=0.5e-6)[0]
    minimo = periodo(0.95, 0.99, 0.90)[0]
    maximo = periodo(1.05, 1.01, 1.10, itrig=0.9e-6)[0]
    return dict(periodo_nominal_s=round(nominal, 3), con_corriente_trig_s=round(tipico, 3), periodo_min_s=round(minimo, 3), periodo_max_s=round(maximo, 3),
                ciclo_trabajo=round(alto / nominal, 3), hz_min=round(1 / maximo, 2), hz_max=round(1 / minimo, 2))


def display(parts):
    """Corriente por segmento: la salida del CD4511 baja un poco con la carga."""
    u16 = next(p for p in parts if p['ref'] == 'U16')
    r = next(p for p in parts if p['ref'].startswith('R') and not p['ref'].startswith('RN') and u16['pines']['13'] in p['pines'].values())
    i_ma = (VOH_4511[0] - VF_DISPLAY) / (valor(r['valor']) / 1e3 + VOH_4511[1])
    assert i_ma < 25, 'El CD4511 no entrega esa corriente'
    return dict(i_segmento_ma=round(i_ma, 2), i_cifra_8_ma=round(7 * i_ma, 1))


def lectura_esp32(parts):
    """Niveles entre 5 V y 3,3 V: divisor de Z1 y Z2, serie de los selectores y corrientes si una de las dos está apagada."""
    j11 = next(p for p in parts if p['ref'] == 'J11')['pines']
    u14 = next(p for p in parts if p['ref'] == 'U14')['pines']
    rs = valor(buscar(parts, 'R', (u14['3'], j11['4']))['valor']) / 1e3
    rb = valor(buscar(parts, 'R', (j11['4'], 'GND'))['valor']) / 1e3
    # Peor caso alto: riel de 5,1 V, sin caída en el 4051. Peor caso bajo: salida 74HC de 4,3 V con carga.
    nominal = 5.0 * rb / (rs + RON_4051_TIP + rb)
    maximo = 5.1 * rb * 1.05 / (rb * 1.05 + rs * 0.95)
    minimo = 4.3 * rb * 0.95 / (rb * 0.95 + rs * 1.05 + RON_4051_MAX)
    i_senal = 5.0 / (rs + RON_4051_TIP + rb)
    assert ESP32_VIH <= minimo and maximo <= ESP32_VMAX, (minimo, maximo)
    assert i_senal < 4, 'Las salidas 74HC no deben dar más de 4 mA'
    # Selectores: 3,3 V por la serie, contra el pull-down de 10 kΩ de RN4
    rsel = valor(buscar(parts, 'R', (j11['8'], 'SEL0'))['valor']) / 1e3
    v_sel = 3.3 * 10.0 / (10.0 + rsel)
    assert v_sel >= HCT_VIH, v_sel
    # Placa apagada con la ESP32 por USB, y ESP32 apagada con la placa encendida: corriente por los diodos de protección
    i_sel_apagada = (3.3 - VD_PROTECCION) / rsel
    i_z_apagada = (nominal - VD_PROTECCION) / (rs * rb / (rs + rb))
    assert i_sel_apagada < 4 and i_z_apagada < 1, (i_sel_apagada, i_z_apagada)
    return dict(z_alto_v=round(nominal, 2), z_alto_min_v=round(minimo, 2), z_alto_max_v=round(maximo, 2), vih_v=round(ESP32_VIH, 2), vmax_v=round(ESP32_VMAX, 1),
                i_senal_ma=round(i_senal, 2), sel_alto_v=round(v_sel, 2), i_sel_apagada_ma=round(i_sel_apagada, 1), i_z_apagada_ma=round(i_z_apagada, 1))


def potencia(parts):
    r1 = valor(buscar(parts, 'R', ('VLOAD', 'ADJ'))['valor'])
    r2 = valor(buscar(parts, 'R', ('ADJ', 'GND'))['valor'])
    u12 = next(p for p in parts if p['ref'] == 'U12')
    assert u12['pines'] == {'1': 'ADJ', '2': 'VLOAD', '3': 'VIN'}
    u11 = next(p for p in parts if p['ref'] == 'U11')
    assert u11['pines']['9'] == 'VLOAD' and u11['pines']['8'] == 'GND'
    u13 = next(p for p in parts if p['ref'] == 'U13')
    assert u13['pines'] == {'1': 'GND', '2': 'VIN_LOG', '3': '+5V'}
    vload = [v * (1 + r2 / r1) + LM1117_IADJ * r2 for v in LM1117_VREF]
    assert vload[2] <= 6.2 and 1.25 / r1 >= 5e-3, 'Divisor del LM1117 fuera de rango o sin carga mínima'
    # Tensión en la carga para cada estado de la batería, con piezas típicas
    tabla = []
    for vbat in (8.4, 7.8, 7.4, 7.0, 6.5):
        vin = vbat - D1_VF
        vl = min(vload[1], vin - LM1117_DROPOUT)
        fila = dict(bateria_v=vbat, vload_v=round(vl, 2), bomba_350ma_v=round(vl - VCE[0.35][0], 2), motor_250ma_v=round(vl - 1.1, 2))
        fila['logica_v'] = round(min(5.0, vin - D2_VF - MCP1702_DROP), 2)
        tabla.append(fila)
    assert all(f['bomba_350ma_v'] <= 6.0 and f['motor_250ma_v'] <= 6.0 for f in tabla)
    assert tabla[-1]['logica_v'] >= 4.5, 'La lógica se sale de regulación dentro del rango de la batería'
    # El peor caso térmico es la batería llena con una bomba a 400 mA
    i = 0.40
    vin = 8.4 - D1_VF
    p_reg = (vin - vload[1]) * i
    p_uln = 1.4 * i
    t_reg = 25 + p_reg * TETA_TO220
    t_uln = 25 + p_uln * TETA_DIP16
    assert t_reg < 125 and t_uln < 125
    # Con un adaptador de 9 V sigue dentro de límites
    p_9v = (9.0 - D1_VF - vload[1]) * i
    i_in = (5.0 - 1.4) / 2700
    i_led = (5.0 - 2.0) / 1000
    assert i_in < 4e-3 and i_led < 4e-3
    # Consumo y autonomía estimados: reposo = divisor del LM1117 + NE555 + LED de reloj + MCP1702
    i_reposo = 1.25 / r1 + 3e-3 + 1.5e-3 + 2e-6
    # Con el display mostrando un 8, el peor caso; en blanco con D de 10 a 15
    i_con_8 = i_reposo + display(parts)['i_cifra_8_ma'] * 1e-3
    return dict(vload_v=[round(v, 2) for v in vload], tabla=tabla, p_reg_w=round(p_reg, 2), t_reg_c=round(t_reg), p_uln_w=round(p_uln, 2), t_uln_c=round(t_uln),
                p_reg_9v_w=round(p_9v, 2), ilim_a=LM1117_ILIM, vbat_regula_desde_v=round(vload[1] + LM1117_DROPOUT + D1_VF, 1),
                i_entrada_uln_ma=round(i_in * 1e3, 2), i_led_ma=round(i_led * 1e3, 1), i_reposo_ma=round(i_reposo * 1e3, 1), i_reposo_8_ma=round(i_con_8 * 1e3, 1),
                horas_bomba=round(BATERIA_MAH / (350 + i_con_8 * 1e3), 1), horas_reposo=round(BATERIA_MAH / (i_con_8 * 1e3)), horas_reposo_blanco=round(BATERIA_MAH / (i_reposo * 1e3)))


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else None
    parts = physical_parts(path)
    res = dict(origen='pines de KiCad' if path else 'pines de design.py', entradas=entradas(parts), reset=reset(parts), reloj=reloj(parts), display=display(parts), esp32=lectura_esp32(parts), potencia=potencia(parts), fallos=0)
    (ROOT / 'build/physical').mkdir(parents=True, exist_ok=True)
    (ROOT / 'build/physical' / ('analog_kicad.json' if path else 'analog_design.json')).write_text(json.dumps(res, ensure_ascii=False, indent=2) + '\n')
    print('Analógico:', json.dumps(dict(reset=res['reset'], reloj=res['reloj'], display=res['display'], esp32=res['esp32'], potencia=res['potencia']), ensure_ascii=False))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Simulación mixta XSPICE del cableado físico, generada desde los pines del netlist de KiCad.

A diferencia de pin_model.py, cada compuerta y flip-flop tiene retardo de propagación, así que aquí se
verían las carreras entre el registro y el contador. Los modelos son funcionales: no modelan metaestabilidad.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from devices import GATES
from pin_model import FF175, physical_parts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/spice/control'


class Compilador:
    def __init__(self, parts):
        self.parts = parts
        self.lineas = []
        self.n = 0
        redes = sorted({n for p in parts for n in p['pines'].values()})
        self.red = {n: 'd' + str(k) for k, n in enumerate(redes)}

    def nodo(self, p, pin):
        return self.red[p['pines'][str(pin)]] if str(pin) in p['pines'] else f"nc_{p['ref']}_{pin}"

    def nuevo(self):
        self.n += 1
        return 'int' + str(self.n)

    def compuerta(self, tipo, ent, sal=None):
        sal = sal or self.nuevo()
        self.n += 1
        e = ent[0] if tipo == 'inv' else '[' + ' '.join(ent) + ']'
        self.lineas.append(f'A{self.n} {e} {sal} {tipo}')
        return sal

    def ff(self, d, clk, s, r, q, nq=None):
        self.n += 1
        self.lineas.append(f'A{self.n} {d} {clk} {s} {r} {q} {nq or self.nuevo()} dff')

    def compilar(self):
        cero = self.red['GND']
        for p in self.parts:
            k = p.get('kind')
            n = lambda pin: self.nodo(p, pin)
            if k in GATES:
                for pins in GATES[k]:
                    self.compuerta('inv' if k == 'HC14' else 'nandg', [n(x) for x in pins[:-1]], n(pins[-1]))
            elif k == 'HC238':
                hab = [n(6), self.compuerta('inv', [n(4)]), self.compuerta('inv', [n(5)])]
                bits = [n(1), n(2), n(3)]
                nb = [self.compuerta('inv', [b]) for b in bits]
                for val, pin in enumerate([15, 14, 13, 12, 11, 10, 9, 7]):
                    self.compuerta('andg', hab + [bits[i] if val & (1 << i) else nb[i] for i in range(3)], n(pin))
            elif k == 'HC175':
                reset = self.compuerta('inv', [n(1)])
                for f in FF175:
                    self.ff(n(f['d']), n(9), cero, reset, n(f['q']), n(f['nq']))
            elif k == 'HC191':
                # Contador arriba/abajo con carga asíncrona. MAX/MIN = cuenta en 0 hacia abajo, o en 15 hacia arriba
                entradas = [n(i) for i in [15, 1, 10, 9]]
                qs = [n(i) for i in [3, 2, 6, 7]]
                qs = [q if not q.startswith('nc_') else self.nuevo() for q in qs]
                nqs = [self.compuerta('inv', [q]) for q in qs]
                abajo, arriba = n(5), self.compuerta('inv', [n(5)])
                activa = self.compuerta('inv', [n(4)])
                carga = self.compuerta('inv', [n(11)])
                for i, q in enumerate(qs):
                    conmuta = activa if i == 0 else self.compuerta('org', [self.compuerta('andg', [activa, abajo] + nqs[:i]),
                                                                           self.compuerta('andg', [activa, arriba] + qs[:i])])
                    uno = self.compuerta('andg', [carga, entradas[i]])
                    cero_q = self.compuerta('andg', [carga, self.compuerta('inv', [entradas[i]])])
                    self.ff(self.compuerta('xorg', [q, conmuta]), n(14), uno, cero_q, q)
                self.compuerta('org', [self.compuerta('andg', [abajo] + nqs), self.compuerta('andg', [arriba] + qs)], n(12))
        return self.lineas


def caso(parts, ni, dato=None, stop=None):
    c = Compilador(parts)
    tarjetas = c.compilar()
    nombre = f'ni{ni}' + ('_stop' if stop else '')
    OUT.mkdir(parents=True, exist_ok=True)
    L = ['* Cableado físico; compuertas 50 ns, flip-flops 80 ns', 'VCC vcc 0 5', 'VCLK clk 0 PULSE(0 5 0.5 10n 10n 0.5 1)']
    ext = {'+5V': 'vcc', 'GND': '0', 'CLK': 'clk'}
    for nom, t in (('L1', 5), ('L2', 9), ('L3', 13), ('L0', 30), ('START', 2)):
        nodo = 'a_' + nom
        ext['RAW_' + nom] = nodo
        L.append(f'V{nom} {nodo} 0 PWL(0 5 {t} 5 {t + 1e-8:.8f} 0 60 0)')
    # START vuelve a abrirse después de un pulso
    L[-1] = 'VSTART a_START 0 PWL(0 5 2 5 2.00000001 0 4 0 4.00000001 5 60 5)'
    ext['NI_N'] = 'a_ni'
    L.append(f'VNI a_ni 0 {0 if ni else 5}')
    ext['TEST_N'] = 'vcc'
    # Reset de encendido y STOP: RAW_STOP alto durante el primer segundo, y en el instante del STOP
    ext['RAW_STOP'] = 'a_stop'
    pulso = f' {stop} 0 {stop + 1e-8:.8f} 5 {stop + 0.2:.8f} 5 {stop + 0.2 + 1e-8:.8f} 0' if stop else ''
    L.append(f'VSTOP a_stop 0 PWL(0 5 0.2 5 0.20000001 0{pulso} 60 0)')
    # Un interruptor en ON pone su bit en 1: el contador carga D
    for k in range(4):
        ext['D' + str(k)] = f'a_p{k}'
        L.append(f'VP{k} a_p{k} 0 {5 if dato & (1 << k) else 0}')
    for i, (red, nodo) in enumerate(ext.items()):
        if red in c.red:
            L.append(f'AIN{i} [{nodo}] [{c.red[red]}] adc')
    L += ['.model adc adc_bridge(in_low=1.35 in_high=3.15)', '.model inv d_inverter(rise_delay=50n fall_delay=50n)', '.model andg d_and(rise_delay=50n fall_delay=50n)',
          '.model org d_or(rise_delay=50n fall_delay=50n)', '.model nandg d_nand(rise_delay=50n fall_delay=50n)', '.model xorg d_xor(rise_delay=50n fall_delay=50n)',
          '.model dff d_dff(clk_delay=80n set_delay=80n reset_delay=80n ic=0)', '.model probe dac_bridge(out_low=0 out_high=5 t_rise=10n t_fall=10n)'] + tarjetas
    sondas = ['S6_MX', 'S1_V1', 'S3_V2', 'S2_V3', 'S7_V0', 'ALARM_N', 'TZ_N']
    for i, n in enumerate(sondas):
        L.append(f'AP{i} [{c.red[n]}] [p_{n}] probe')
    L += ['.control', 'tran 5m 45 0 5m', 'meas tran mx_on WHEN v(p_S6_MX)=2.5 RISE=1', 'meas tran mx_off WHEN v(p_S6_MX)=2.5 FALL=1',
          'meas tran v1_on WHEN v(p_S1_V1)=2.5 RISE=1', 'meas tran v2_on WHEN v(p_S3_V2)=2.5 RISE=1', 'meas tran v0_on WHEN v(p_S7_V0)=2.5 RISE=1',
          'meas tran v0_off WHEN v(p_S7_V0)=2.5 FALL=1', 'meas tran v3_max MAX v(p_S2_V3)', 'meas tran al_min MIN v(p_ALARM_N) FROM=1 TO=45', 'quit', '.endc', '.end']
    ruta = OUT / (nombre + '.cir')
    ruta.write_text('\n'.join(L) + '\n')
    r = subprocess.run(['ngspice', '-b', ruta.name], cwd=OUT, capture_output=True, text=True, timeout=120)
    ruta.with_suffix('.log').write_text(r.stdout + r.stderr)
    m = {k: float(v) for k, v in re.findall(r'^(\w+)\s*=\s*([-+\d.eE]+)', r.stdout, re.M)}
    if r.returncode or 'mx_on' not in m or 'mx_off' not in m:
        raise RuntimeError('XSPICE falló: ' + str(ruta.with_suffix('.log')))
    assert m['al_min'] > 2.5, 'Alarma falsa'
    assert m['v1_on'] < m['v2_on'] < m['mx_on'], m
    if stop:
        assert abs(m['mx_off'] - stop) < 1e-3, m
        assert 'v0_on' not in m, 'V0 se activó después de STOP'
    else:
        assert abs((m['mx_off'] - m['mx_on']) - (dato + 1)) < 1e-3, m
        assert m['v0_on'] > m['mx_on'] and 'v0_off' in m, m
    if ni:
        assert m['v3_max'] > 2.5, 'V3 debe activarse con NI=1'
    elif not stop:
        assert m['v3_max'] < 2.5, 'V3 no debe activarse con NI=0'
    return dict(caso=nombre, mezcla_inicio_s=round(m['mx_on'], 3), mezcla_fin_s=round(m['mx_off'], 3), duracion_s=round(m['mx_off'] - m['mx_on'], 3), paso=True)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else None
    parts = physical_parts(path)
    res = [caso(parts, 0, 3), caso(parts, 1, 3), caso(parts, 1, 3, stop=16.3)]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / ('resultados_kicad.json' if path else 'resultados_design.json')).write_text(json.dumps(res, ensure_ascii=False, indent=2) + '\n')
    for r in res:
        print('XSPICE:', r)


if __name__ == '__main__':
    main()

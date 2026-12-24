#!/usr/bin/env python3
"""Datos de las figuras del paper, calculados con las mismas herramientas que validan la placa.

Uso: python3 paper/generar_datos.py [netlist de KiCad]
Sin netlist usa los pines de tools/design.py, que build.sh compara con los de KiCad.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / 'tools'))
import validar_analogico as va
import validar_spice as vs
from pin_model import physical_parts

D = 5            # tiempo de mezcla programado en las formas de onda
STOP = 16.3      # s, entre dos flancos del reloj
SENALES = ['CLK', 'START', 'L1', 'L2', 'L3', 'L0', 'S1_V1', 'S3_V2', 'S2_V3', 'S6_MX', 'S7_V0', 'RESET_N', 'Q0', 'Q1', 'Q2', 'Q3']


def ondas(parts, archivo, **caso):
    """Corre un caso de validar_spice.py con sondas extra y guarda solo los cambios de nivel."""
    with tempfile.TemporaryDirectory() as tmp:
        vs.OUT = Path(tmp)
        r = vs.caso(parts, 1, D, **caso)
        red = vs.Compilador(parts).red
        texto = (vs.OUT / (r['caso'] + '.cir')).read_text().split('.control')[0]
        texto += '\n'.join(f'AX{i} [{red[s]}] [x{i}] probe' for i, s in enumerate(SENALES))
        texto += '\n.control\nset wr_singlescale\ntran 5m 45 0 5m\nwrdata ondas.txt ' + ' '.join(f'v(x{i})' for i in range(len(SENALES)))
        texto += '\nquit\n.endc\n.end\n'
        (vs.OUT / 'ondas.cir').write_text(texto)
        subprocess.run(['ngspice', '-b', 'ondas.cir'], cwd=tmp, capture_output=True, check=True, timeout=120)
        filas = [[float(x) for x in l.split()] for l in (vs.OUT / 'ondas.txt').read_text().splitlines()]
    bits = [(f[0], [int(v > 2.5) for v in f[1:]]) for f in filas]
    for _, b in bits:
        b[11] = 1 - b[11]        # RESET_N es STOP invertido
    nombres = [s.split('_')[-1] for s in SENALES[:11]] + ['STOP']
    fila = lambda t, b: f'{t:.3f} ' + ' '.join(map(str, b[:12])) + f' {sum(q << k for k, q in enumerate(b[12:]))}'
    # Un cambio dura decenas de ns: por cada milisegundo basta el último nivel, precedido del anterior
    estable = dict((round(t, 3), b) for t, b in bits)
    sal, previo = ['t ' + ' '.join(nombres) + ' cuenta'], None
    for t, b in estable.items():
        if b != previo:
            if previo is not None:
                sal.append(fila(t, previo))
            sal.append(fila(t, b))
            previo = b
    sal.append(fila(bits[-1][0], previo))
    (AQUI / 'datos' / archivo).write_text('\n'.join(sal) + '\n')
    print(archivo, r, len(sal), 'filas')


def alimentacion(parts):
    """Tensiones según la batería, con el mismo cálculo de validar_analogico.potencia()."""
    p = va.potencia(parts)
    sal = ['bateria vload bomba motor logica']
    for k in range(60, 85):
        vbat = k / 10
        vin = vbat - va.D1_VF
        vl = min(p['vload_v'][1], vin - va.LM1117_DROPOUT)
        fila = (vl, vl - va.VCE[0.35][0], vl - 1.1, min(5.0, vin - va.D2_VF - va.MCP1702_DROP))
        sal.append(f'{vbat:.1f} ' + ' '.join(f'{v:.2f}' for v in fila))
    for f in p['tabla']:
        linea = next(s for s in sal[1:] if s.startswith(f"{f['bateria_v']:.1f} ")).split()
        esperado = [f['vload_v'], f['bomba_350ma_v'], f['motor_250ma_v'], f['logica_v']]
        assert all(abs(float(a) - b) < 0.011 for a, b in zip(linea[1:], esperado)), (linea, f)
    (AQUI / 'datos/alimentacion.dat').write_text('\n'.join(sal) + '\n')
    print('alimentacion.dat', len(sal), 'filas')


if __name__ == '__main__':
    piezas = physical_parts(sys.argv[1] if len(sys.argv) > 1 else None)
    ondas(piezas, 'ciclo.dat')
    ondas(piezas, 'stop.dat', stop=STOP)
    alimentacion(piezas)

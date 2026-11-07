#!/usr/bin/env python3
"""Genera docs/VALIDACION.md con los resultados guardados por el build."""
import json
import re
from pathlib import Path

import design as D

ROOT = Path(__file__).resolve().parents[1]


def leer(p):
    return json.loads((ROOT / p).read_text())


def main():
    erc = leer('build/physical/erc.json')
    drc = leer('build/physical/drc.json')
    ev = [v for s in erc['sheets'] for v in s['violations']]
    assert not ev, 'ERC con hallazgos'
    electricos = [x for x in drc.get('violations', []) if not x['type'].startswith(('silk', 'text_'))]
    silk = len(drc.get('violations', [])) - len(electricos)
    assert not electricos and not drc.get('unconnected_items') and not drc.get('schematic_parity'), 'DRC con hallazgos'
    fis = leer('build/physical/pins_kicad.json')
    ana = leer('build/physical/analog_kicad.json')
    spi = leer('build/spice/control/resultados_kicad.json')
    bom = leer('build/resumen_bom.json')
    assert fis['fallos'] == ana['fallos'] == 0 and all(r['paso'] for r in spi)
    pot = ana['potencia']
    jlc = (ROOT / 'docs/jlcpcb.txt').read_text().strip().splitlines()[-1]
    n_ic = sum(1 for p in D.PIEZAS if p['fp'].startswith('Package_DIP'))
    w, h = D.PLACA
    tabla = '\n'.join(f"| {f['bateria_v']} V | {f['vload_v']} V | {f['bomba_350ma_v']} V | {f['motor_250ma_v']} V | {f['logica_v']} V |" for f in pot['tabla'])
    filtros = ana['entradas'][0]
    rep = ana['reset']
    rel = ana['reloj']
    total = f"{bom['total_crc']:,.2f}".replace(',', ' ').replace('.', ',')
    texto = (f"""# Validación — revisión {D.REVISION}

**CAD comprobado; hardware sin medir.** Placa de {str(w).replace('.0', '')} × {str(h).replace('.', ',')} mm, dos capas, THT, {n_ic} CI en DIP más dos reguladores.
Se reconstruye todo con `zsh build.sh`; los resultados de abajo los escribe ese mismo proceso.

## Resultados

| Comprobación | Resultado |
|---|---|
| Ecuaciones originales y Logisim contra el diagrama del enunciado | 2048 combinaciones, 0 diferencias |
| Circuito físico, pin a pin desde el netlist de KiCad, contra ese diagrama | {fis['combinaciones']} combinaciones, 0 fallos |
| Ciclos completos con 2 y 3 ingredientes y todos los valores de D | {fis['ciclos']} ciclos, 0 fallos |
| STOP asíncrono desde cada estado | {fis['stop_estados']} estados, pasa |
| Estados inválidos: alarma, cargas apagadas, retención hasta STOP | {fis['alarma_casos']} casos, pasa |
| Contador: carga, cuenta y TZ para cada valor | {fis['contador_valores']} valores, 0 fallos |
| XSPICE con retardos, desde el netlist | 2 y 3 ingredientes, STOP en mezcla: pasa |
| ERC / DRC eléctrico / sin conectar / paridad | **0 / 0 / 0 / 0** ({silk} avisos de serigrafía) |
| Redes de diseño, netlist y pads de la PCB | 0 diferencias |
| Medidas contra los límites de fabricación | {jlc} ([detalle](jlcpcb.txt)) |
| BOM con cantidades y stock de Mouser | {bom['mpn']} MPN, ₡{total} |

También se probó que estas pruebas detectan errores: doce cableados equivocados a propósito (entradas cruzadas, TZ desconectado,
sin carga del contador, reset al aire, bits de tiempo cruzados, entre otros) hicieron fallar la validación los doce. Esa prueba se corrió una vez y no forma parte del build.

## Comportamiento que conviene tener presente

- **MX dura D + 1 periodos de reloj,** de 1 a 16 s. MX es salida Moore del estado Mix, como en `EQUATIONS.txt`.
- **Reloj fijo, sin calibrar.** Periodo nominal de {rel['periodo_nominal_s']} s. Con las tolerancias queda entre {rel['periodo_min_s']} y {rel['periodo_max_s']} s; casi todo viene de C (±10 %).
  Es un valor calculado: el efecto de la tensión sobre un cerámico X5R no está incluido y puede acortar el periodo unos por ciento.
- **La bomba se apaga hasta 1 s después de que el sensor actúa,** porque la máquina solo avanza con el reloj.
- **START es por nivel,** como en el diagrama: si queda en ON, al terminar el vaciado arranca otro ciclo.
- **Las entradas no se sincronizan con doble flip-flop.** Dos transiciones cambian más de un bit: Fill_2→Mix y Empty→Init. Si L2 o L0 cambian
  justo en el flanco del reloj, una ventana de decenas de ns cada segundo, el registro podría caer en un estado equivocado. Es muy improbable, y
  se eligió así para ahorrar CI. Los demás pasos cambian un solo bit y no tienen este riesgo.
- **Sobre la alarma:** los estados 100 y 101 no tienen salida activa y quedan retenidos; solo STOP los borra. SW1.4 (TEST) fuerza uno desde Init para demostrarla.
- **Sin simulación de sensores:** se quitaron los interruptores L0…L3. Para probar sin agua, puentear el pin 1 con el pin 2 de J2…J5.

## Alimentación (cálculo con hojas de datos, piezas típicas)

| Batería | VLOAD | Bomba a 350 mA | Motor a 250 mA | +5 V lógica |
|---:|---:|---:|---:|---:|
{tabla}

El motor pide 4,5–6 V y las bombas 2,5–6 V. VLOAD se mantiene regulado con la batería por encima de {pot['vbat_regula_desde_v']} V; por debajo baja con ella.
En el peor caso de tolerancias del ULN2003 la carga recibe hasta 0,4 V menos.

- LM1117 con la batería llena y 400 mA: {pot['p_reg_w']} W, unos {pot['t_reg_c']} °C en la unión a 25 °C de ambiente, sin disipador. Limita la corriente a {pot['ilim_a']} A como mínimo.
- ULN2003AN con 400 mA: {pot['p_uln_w']} W, unos {pot['t_uln_c']} °C. El decodificador garantiza una sola salida activa.
- Consumo en reposo: unos {pot['i_reposo_ma']} mA. Con 650 mAh rinde cerca de {pot['horas_reposo']} h en reposo o {pot['horas_bomba']} h de bomba continua, si la batería entrega su capacidad nominal.

**Batería BAT-CB2734.** CRCibernética publica 8,4 V, 650 mAh y carga por USB C, pero no publica química, tensión de corte ni corriente máxima.
Esos datos sugieren Li-ion de dos celdas, que estaría en 8,4 V recién cargada y cerca de 7,4 V la mayor parte de la descarga; no está confirmado.
Antes de la demostración hay que comprobar que entrega el arranque de una bomba sin que su protección corte.
Admite sin cambios un adaptador de 9 V: el LM1117 disiparía {pot['p_reg_9v_w']} W.

**Separación entre cargas y lógica.** Son ramas separadas, no aisladas: cada una tiene su regulador (LM1117 y MCP1702), D2 y C3 impiden que una caída
de la batería por el arranque de un motor llegue a la lógica, y el retorno de las cargas va por una pista propia de 1 mm hasta J1. Pero comparten batería y GND:
no hay aislamiento galvánico, y el ruido de los motores todavía puede llegar por el plano de GND. Hay que medirlo en banco.

## Filtros y reset

- Entrada de sensor: {filtros['nivel_cerrado_v']} V con el contacto cerrado, por debajo de VT- mínimo (0,9 V). Detecta el cierre en {filtros['detecta_cierre_us']} µs y la apertura en {filtros['detecta_apertura_ms']} ms.
- Reset de encendido: de {rep['mas_corto_ms']} a {rep['mas_largo_ms']} ms después de estabilizarse el riel, según el umbral real del SN74HC14.

## Pendiente de banco

Medir la corriente que entrega la batería, el arranque y el bloqueo de bombas y motor, la temperatura del LM1117 y del ULN2003, el ruido sobre el reloj al arrancar
cada motor, el periodo real del reloj y la polaridad de cada flotador. No se afirma funcionamiento físico hasta hacerlo.

Las simulaciones usan modelos funcionales: no cubren metaestabilidad, ruido ni el comportamiento real de las bombas.
Mapas de pines: `tools/devices.py`, cotejados con las hojas de datos en `datasheets/revB/`.
El DRC no tiene exclusiones. Sí se ajustó una regla: `min_resolved_spokes` = 1, porque en esta densidad algunos pads de GND solo admiten un rayo de alivio térmico.
""")
    # Coma decimal en los valores calculados, sin tocar referencias como SW1.8
    (ROOT / 'docs/VALIDACION.md').write_text(re.sub(r'(?<![A-Za-z\d.])(\d+)\.(\d+)', r'\1,\2', texto), encoding='utf8')
    print('Resumen: ERC/DRC/abiertos/paridad = 0; hardware sin medir')


if __name__ == '__main__':
    main()

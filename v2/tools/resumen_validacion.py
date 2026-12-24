#!/usr/bin/env python3
"""Genera validacion/README.md con los resultados guardados por el build."""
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
    jlc = (ROOT / 'PCB/fabricacion/jlcpcb.txt').read_text().strip().splitlines()[-1]
    lay = leer('build/physical/layout.json')
    assert not lay['fallos'], 'Layout con hallazgos'
    num = lambda x: str(x).replace('.', ',')
    n_ic = sum(1 for p in D.PIEZAS if p['fp'].startswith('Package_DIP'))
    w, h = D.PLACA
    tabla = '\n'.join(f"| {f['bateria_v']} V | {f['vload_v']} V | {f['bomba_350ma_v']} V | {f['motor_250ma_v']} V | {f['logica_v']} V |" for f in pot['tabla'])
    filtros = ana['entradas'][0]
    rep = ana['reset']
    rel = ana['reloj']
    esp = ana['esp32']
    total = f"{bom['total_crc']:,.2f}".replace(',', ' ').replace('.', ',')
    MUTACIONES = 24
    texto = (f"""# Validación — revisión {D.REVISION}

**CAD comprobado; hardware sin medir.** Placa de {str(w).replace('.0', '')} × {str(h).replace('.', ',')} mm, dos capas, THT, {n_ic} CI en DIP más dos reguladores.
Se reconstruye todo con [`build.sh`](../build.sh); los resultados de abajo los escribe ese mismo proceso.

## Resultados

| Comprobación | Resultado |
|---|---|
| Ecuaciones originales y Logisim contra el diagrama del enunciado | 2048 combinaciones, 0 diferencias |
| Circuito físico, pin a pin desde el netlist de KiCad, contra ese diagrama | {fis['combinaciones']} combinaciones, 0 fallos |
| Ciclos completos con 2 y 3 ingredientes y todos los valores de D | {fis['ciclos']} ciclos, 0 fallos |
| STOP asíncrono desde cada estado | {fis['stop_estados']} estados, pasa |
| Estados inválidos: alarma, cargas apagadas, retención hasta STOP | {fis['alarma_casos']} casos, pasa |
| Contador: carga, cuenta regresiva y TZ para cada valor | {fis['contador_valores']} valores, 0 fallos |
| Ecuaciones de la máquina de estados, impresas en la cara inferior, contra el circuito | {fis['ecuaciones_casos']} casos, 0 fallos |
| Display: cableado por pines y cifra mostrada, dentro y fuera de Mix | {fis['display_casos']} casos, 0 fallos |
| Zócalos de la ESP32: selector, divisor, señal de los 16 canales y OLED | {fis['lectura_casos']} lecturas, 0 fallos |
| XSPICE con retardos, desde el netlist | 2 y 3 ingredientes, STOP en mezcla: pasa |
| ERC / DRC eléctrico / sin conectar / paridad | **0 / 0 / 0 / 0** ({silk} avisos de serigrafía) |
| Redes de diseño, netlist y pads de la PCB | 0 diferencias |
| Lo que el DRC no ve: clase y ancho de las {len(lay['clases'])} redes de potencia, desacople, cobre bajo los tornillos | 0 fallos; 100 nF a ≤ {num(lay['desacople_max_mm'])} mm del VCC, cobre a ≥ {num(lay['agujero_min_mm'])} mm del centro de cada agujero |
| Medidas contra los límites de fabricación | {jlc} ([detalle](../PCB/fabricacion/jlcpcb.txt)) |
| BOM con cantidades y stock de Mouser | {bom['mpn']} MPN, ₡{total} |

También se probó que estas pruebas detectan errores: {MUTACIONES} cableados equivocados a propósito (entradas cruzadas, TZ desconectado,
carga del contador al aire, bits de tiempo y de cuenta cruzados, segmentos y canales de lectura intercambiados, divisor ausente, VIN de la ESP32 conectado, entre otros) hicieron fallar la validación todos. Esa prueba se corrió una vez y no forma parte del build.

## Comportamiento que conviene tener presente

- **MX dura D + 1 periodos de reloj,** de 1 a 16 s. MX es salida Moore del estado Mix, como en [`EQUATIONS.txt`](../../v1/simulacion/EQUATIONS.txt).
- **El display muestra D fuera de Mix y cuenta de D a 0 durante Mix.** De 10 a 15 el CD4511 lo deja en blanco, según su hoja de datos: con D = 15 no se ve nada los primeros 6 s.
  El 6 se muestra sin el trazo superior y el 9 sin el inferior, también según esa hoja.
- **Lectura con la ESP32:** un divisor de 10 kΩ y 18 kΩ deja el nivel alto de Z1 y Z2 en {esp['z_alto_v']} V, entre {esp['z_alto_min_v']} y {esp['z_alto_max_v']} V con las tolerancias. La ESP32 pide al menos {esp['vih_v']} V y admite hasta {esp['vmax_v']} V. Sus selectores llegan a los 4051 con {esp['sel_alto_v']} V, sobre los 2 V que piden.
- **La ESP32 y la placa se encienden por separado.** Con la placa apagada, cada selector en alto entra por los diodos de protección con {esp['i_sel_apagada_ma']} mA como máximo, gracias a la serie de 1 kΩ. Con la ESP32 apagada, Z1 y Z2 le entregan {esp['i_z_apagada_ma']} mA como máximo.
- **Separación entre filas de la ESP32:** cambia según el fabricante, y las fuentes consultadas dan 25,4 o 22,86 mm. La fila izquierda tiene dos columnas unidas: se suelda el zócalo en la que corresponda, midiendo antes la placa.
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
- Display: unos {ana['display']['i_segmento_ma']} mA por segmento y {ana['display']['i_cifra_8_ma']} mA mostrando un 8. El brillo hay que comprobarlo en banco; se puede subir cambiando R18 a R24, sin tocar la placa.
- Consumo en reposo: de unos {pot['i_reposo_ma']} mA con el display en blanco a {pot['i_reposo_8_ma']} mA mostrando un 8. Con 650 mAh rinde de {pot['horas_reposo']} a {pot['horas_reposo_blanco']} h en reposo o {pot['horas_bomba']} h de bomba continua, si la batería entrega su capacidad nominal.
- La ESP32 y el OLED no consumen de la batería: se alimentan por el USB de la computadora.

**Batería BAT-CB2734.** CRCibernética publica 8,4 V, 650 mAh y carga por USB C, pero no publica química, tensión de corte ni corriente máxima.
Esos datos sugieren Li-ion de dos celdas, que estaría en 8,4 V recién cargada y cerca de 7,4 V la mayor parte de la descarga; no está confirmado.
Antes de la demostración hay que comprobar que entrega el arranque de una bomba sin que su protección corte.
Admite sin cambios un adaptador de 9 V: el LM1117 disiparía {pot['p_reg_9v_w']} W.

**ESP32 y computadora.** Los zócalos unen el GND de la placa con el de la ESP32 y, por su USB, con el de la computadora. Con la batería no se forma ningún lazo, pero el ruido de los motores puede llegar a la ESP32 por ese GND. Hay que probarlo en banco.

**Separación entre cargas y lógica.** Son ramas separadas, no aisladas: cada una tiene su regulador (LM1117 y MCP1702), D2 y C3 impiden que una caída
de la batería por el arranque de un motor llegue a la lógica, y el retorno de las cargas va por una pista propia de 1 mm hasta J1. Pero comparten batería y GND:
no hay aislamiento galvánico, y el ruido de los motores todavía puede llegar por el plano de GND. Hay que medirlo en banco.

## Filtros y reset

- Entrada de sensor: {filtros['nivel_cerrado_v']} V con el contacto cerrado, por debajo de VT- mínimo (0,9 V). Detecta el cierre en {filtros['detecta_cierre_us']} µs y la apertura en {filtros['detecta_apertura_ms']} ms.
- Reset de encendido: de {rep['mas_corto_ms']} a {rep['mas_largo_ms']} ms después de estabilizarse el riel, según el umbral real del SN74HC14.

## Pendiente de banco

Medir la corriente que entrega la batería, el arranque y el bloqueo de bombas y motor, la temperatura del LM1117 y del ULN2003, el ruido sobre el reloj al arrancar
cada motor, el periodo real del reloj, el brillo del display y la polaridad de cada flotador. Probar la ESP32 en sus zócalos: lectura de los canales, el OLED y si se reinicia al arrancar un motor. No se afirma funcionamiento físico hasta hacerlo.

Las simulaciones usan modelos funcionales: no cubren metaestabilidad, ruido ni el comportamiento real de las bombas.
Mapas de pines: [`devices.py`](../tools/devices.py), cotejados con las hojas de datos de cada fabricante.
El DRC no tiene exclusiones. Sí se ajustó una regla: `min_resolved_spokes` = 1, porque en esta densidad algunos pads de GND solo admiten un rayo de alivio térmico.
""")
    # Coma decimal en los valores calculados, sin tocar referencias como SW1.8
    (ROOT / 'validacion/README.md').write_text(re.sub(r'(?<![A-Za-z\d.])(\d+)\.(\d+)', r'\1,\2', texto), encoding='utf8')
    print('Resumen: ERC/DRC/abiertos/paridad = 0; hardware sin medir')


if __name__ == '__main__':
    main()

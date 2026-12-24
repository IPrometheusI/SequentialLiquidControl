# Validación — revisión B

**CAD comprobado; hardware sin medir.** Placa de 99,8 × 99,9 mm, dos capas, THT, 14 CI en DIP más dos reguladores.
Se reconstruye todo con [`build.sh`](../build.sh); los resultados de abajo los escribe ese mismo proceso.

## Resultados

| Comprobación | Resultado |
|---|---|
| Ecuaciones originales y Logisim contra el diagrama del enunciado | 2048 combinaciones, 0 diferencias |
| Circuito físico, pin a pin desde el netlist de KiCad, contra ese diagrama | 1152 combinaciones, 0 fallos |
| Ciclos completos con 2 y 3 ingredientes y todos los valores de D | 32 ciclos, 0 fallos |
| STOP asíncrono desde cada estado | 8 estados, pasa |
| Estados inválidos: alarma, cargas apagadas, retención hasta STOP | 128 casos, pasa |
| Contador: carga, cuenta regresiva y TZ para cada valor | 16 valores, 0 fallos |
| Ecuaciones de la máquina de estados, impresas en la cara inferior, contra el circuito | 2048 casos, 0 fallos |
| Display: cableado por pines y cifra mostrada, dentro y fuera de Mix | 32 casos, 0 fallos |
| Zócalos de la ESP32: selector, divisor, señal de los 16 canales y OLED | 7168 lecturas, 0 fallos |
| XSPICE con retardos, desde el netlist | 2 y 3 ingredientes, STOP en mezcla: pasa |
| ERC / DRC eléctrico / sin conectar / paridad | **0 / 0 / 0 / 0** (0 avisos de serigrafía) |
| Redes de diseño, netlist y pads de la PCB | 0 diferencias |
| Lo que el DRC no ve: clase y ancho de las 11 redes de potencia, desacople, cobre bajo los tornillos | 0 fallos; 100 nF a ≤ 6,0 mm del VCC, cobre a ≥ 3,19 mm del centro de cada agujero |
| Medidas contra los límites de fabricación | Fallos: 1 de 25 (1 de serigrafía, no bloquean) ([detalle](../PCB/fabricacion/jlcpcb.txt)) |
| BOM con cantidades y stock de Mouser | 35 MPN, ₡16 527,53 |

También se probó que estas pruebas detectan errores: 24 cableados equivocados a propósito (entradas cruzadas, TZ desconectado,
carga del contador al aire, bits de tiempo y de cuenta cruzados, segmentos y canales de lectura intercambiados, divisor ausente, VIN de la ESP32 conectado, entre otros) hicieron fallar la validación todos. Esa prueba se corrió una vez y no forma parte del build.

## Comportamiento que conviene tener presente

- **MX dura D + 1 periodos de reloj,** de 1 a 16 s. MX es salida Moore del estado Mix, como en [`EQUATIONS.txt`](../../v1/simulacion/EQUATIONS.txt).
- **El display muestra D fuera de Mix y cuenta de D a 0 durante Mix.** De 10 a 15 el CD4511 lo deja en blanco, según su hoja de datos: con D = 15 no se ve nada los primeros 6 s.
  El 6 se muestra sin el trazo superior y el 9 sin el inferior, también según esa hoja.
- **Lectura con la ESP32:** un divisor de 10 kΩ y 18 kΩ deja el nivel alto de Z1 y Z2 en 3,2 V, entre 2,65 y 3,39 V con las tolerancias. La ESP32 pide al menos 2,47 V y admite hasta 3,6 V. Sus selectores llegan a los 4051 con 3,0 V, sobre los 2 V que piden.
- **La ESP32 y la placa se encienden por separado.** Con la placa apagada, cada selector en alto entra por los diodos de protección con 2,7 mA como máximo, gracias a la serie de 1 kΩ. Con la ESP32 apagada, Z1 y Z2 le entregan 0,4 mA como máximo.
- **Separación entre filas de la ESP32:** cambia según el fabricante, y las fuentes consultadas dan 25,4 o 22,86 mm. La fila izquierda tiene dos columnas unidas: se suelda el zócalo en la que corresponda, midiendo antes la placa.
- **Reloj fijo, sin calibrar.** Periodo nominal de 1,006 s. Con las tolerancias queda entre 0,897 y 1,154 s; casi todo viene de C (±10 %).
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
| 8,4 V | 5,96 V | 4,76 V | 4,86 V | 5,0 V |
| 7,8 V | 5,96 V | 4,76 V | 4,86 V | 5,0 V |
| 7,4 V | 5,8 V | 4,6 V | 4,7 V | 5,0 V |
| 7,0 V | 5,4 V | 4,2 V | 4,3 V | 5,0 V |
| 6,5 V | 4,9 V | 3,7 V | 3,8 V | 5,0 V |

El motor pide 4,5–6 V y las bombas 2,5–6 V. VLOAD se mantiene regulado con la batería por encima de 7,6 V; por debajo baja con ella.
En el peor caso de tolerancias del ULN2003 la carga recibe hasta 0,4 V menos.

- LM1117 con la batería llena y 400 mA: 0,8 W, unos 73 °C en la unión a 25 °C de ambiente, sin disipador. Limita la corriente a 0,8 A como mínimo.
- ULN2003AN con 400 mA: 0,56 W, unos 62 °C. El decodificador garantiza una sola salida activa.
- Display: unos 2,59 mA por segmento y 18,2 mA mostrando un 8. El brillo hay que comprobarlo en banco; se puede subir cambiando R18 a R24, sin tocar la placa.
- Consumo en reposo: de unos 10,2 mA con el display en blanco a 28,4 mA mostrando un 8. Con 650 mAh rinde de 23 a 64 h en reposo o 1,7 h de bomba continua, si la batería entrega su capacidad nominal.
- La ESP32 y el OLED no consumen de la batería: se alimentan por el USB de la computadora.

**Batería BAT-CB2734.** CRCibernética publica 8,4 V, 650 mAh y carga por USB C, pero no publica química, tensión de corte ni corriente máxima.
Esos datos sugieren Li-ion de dos celdas, que estaría en 8,4 V recién cargada y cerca de 7,4 V la mayor parte de la descarga; no está confirmado.
Antes de la demostración hay que comprobar que entrega el arranque de una bomba sin que su protección corte.
Admite sin cambios un adaptador de 9 V: el LM1117 disiparía 1,04 W.

**ESP32 y computadora.** Los zócalos unen el GND de la placa con el de la ESP32 y, por su USB, con el de la computadora. Con la batería no se forma ningún lazo, pero el ruido de los motores puede llegar a la ESP32 por ese GND. Hay que probarlo en banco.

**Separación entre cargas y lógica.** Son ramas separadas, no aisladas: cada una tiene su regulador (LM1117 y MCP1702), D2 y C3 impiden que una caída
de la batería por el arranque de un motor llegue a la lógica, y el retorno de las cargas va por una pista propia de 1 mm hasta J1. Pero comparten batería y GND:
no hay aislamiento galvánico, y el ruido de los motores todavía puede llegar por el plano de GND. Hay que medirlo en banco.

## Filtros y reset

- Entrada de sensor: 0,477 V con el contacto cerrado, por debajo de VT- mínimo (0,9 V). Detecta el cierre en 118,9 µs y la apertura en 0,65 ms.
- Reset de encendido: de 9,75 a 25,17 ms después de estabilizarse el riel, según el umbral real del SN74HC14.

## Pendiente de banco

Medir la corriente que entrega la batería, el arranque y el bloqueo de bombas y motor, la temperatura del LM1117 y del ULN2003, el ruido sobre el reloj al arrancar
cada motor, el periodo real del reloj, el brillo del display y la polaridad de cada flotador. Probar la ESP32 en sus zócalos: lectura de los canales, el OLED y si se reinicia al arrancar un motor. No se afirma funcionamiento físico hasta hacerlo.

Las simulaciones usan modelos funcionales: no cubren metaestabilidad, ruido ni el comportamiento real de las bombas.
Mapas de pines: [`devices.py`](../tools/devices.py), cotejados con las hojas de datos de cada fabricante.
El DRC no tiene exclusiones. Sí se ajustó una regla: `min_resolved_spokes` = 1, porque en esta densidad algunos pads de GND solo admiten un rayo de alivio térmico.

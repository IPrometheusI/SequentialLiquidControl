# Montaje y uso — revisión B

PCB THT de 97,8 × 77,5 mm, dos capas, FR-4 de 1,6 mm y cobre de 1 oz.

## Alimentación

Batería recargable de 8,4 V ([BAT-CB2734](https://crcibernetica.com/9v-rechargeable-battery-650mah/)) por J1, con el adaptador
[PRT-09518](https://crcibernetica.com/9v-to-barrel-jack-adapter/). J1 es un conector de barril de 5,5 × 2,1 mm con centro positivo.
También sirve un adaptador de pared de 9 V y al menos 1 A. No usar más de 12 V: el MCP1702 admite hasta 13,2 V y el LM1117 se calienta demasiado.

- D1 protege contra la polaridad invertida.
- **+5 V** (MCP1702): alimenta solo la lógica.
- **VLOAD ≈ 5,96 V** (LM1117): alimenta bombas y motor. La placa no lleva interruptor general: se apaga quitando el plug.

Las dos ramas están separadas pero comparten batería y GND: no hay aislamiento galvánico. Los detalles están en [Validación](VALIDACION.md).

## Conexiones

Todas son borneras de tornillo de 3,5 mm (cable 24–18 AWG, pelar 5–6 mm). La serigrafía indica la función de cada pin.

| Conector | Serigrafía | Función |
|---|---|---|
| J2 | L0 VACIO / L0 GND | Sensor de tanque vacío |
| J3 | L1 NIVEL / L1 GND | Sensor del nivel 1 |
| J4 | L2 NIVEL / L2 GND | Sensor del nivel 2 |
| J5 | L3 NIVEL / L3 GND | Sensor del nivel 3 |
| J6 | BOMBA1 + / BOMBA1 - | Bomba del ingrediente 1 (V1) |
| J7 | BOMBA2 + / BOMBA2 - | Bomba del ingrediente 2 (V2) |
| J8 | BOMBA3 + / BOMBA3 - | Bomba del ingrediente 3 (V3) |
| J9 | MOTOR + / MOTOR - | Motor mezclador (MX) |
| J10 | SALIDA + / SALIDA - | Bomba de vaciado (V0) |

**Nunca unir un pin `-` de J6…J10 a GND:** es la salida del ULN2003.

Sensores: los contactos son secos, sin fuente externa. Invertir el flotador para escoger normalmente abierto o cerrado:
L1, L2 y L3 deben **cerrarse** al alcanzar su nivel; L0 debe **cerrarse** con el tanque vacío.
Para probar sin agua, puentear con un cable los dos pines del sensor que se quiera simular.

## Interruptores

Un solo DIP de 8 posiciones, SW1, con ON hacia arriba en la placa.

| Posición | En la placa | Función en ON |
|---:|---|---|
| 1 | NI | NI = 1: tres ingredientes; OFF: dos |
| 2 | ST | START |
| 3 | SP | STOP: apaga todo de inmediato y mantiene Init |
| 4 | TS | TEST: desde Init, fuerza un estado inválido |
| 5 a 8 | 1, 2, 4, 8 | Tiempo de mezcla D, en binario |

El motor funciona **D + 1 segundos**, de 1 a 16 s. Ejemplo: 2 y 8 en ON dan D = 10, unos 11 s de mezcla. Ajustar NI y D antes de START.

## Secuencia

Init → V1 hasta L1 → V2 hasta L2 → (si NI = 1) V3 hasta L3 → MX durante D → V0 hasta L0 → Init.

- **START** se muestrea con el reloj: dejarlo en ON al menos 1 s y luego volver a OFF. Si queda en ON, al terminar arranca otro ciclo.
- **STOP** actúa sin esperar al reloj y apaga todas las salidas. Con START en OFF, al soltarlo queda en Init.
- **Alarma:** si la máquina cae en un estado inválido (100 o 101) enciende el LED ALARMA, mantiene las cargas apagadas y solo sale con STOP.
  Para demostrarla: en Init, poner TS en ON un segundo, volver a OFF y comprobar el LED; STOP la borra.

Cada salida tiene su LED, que indica que el ULN2003 está conduciendo, no que la carga gire. El LED CLK parpadea a 1 Hz y también indica que hay alimentación.
El reloj no necesita calibración: su periodo real puede variar alrededor de un ±12 % según las piezas.

## Soldadura y puesta en marcha

1. Soldar de menor a mayor altura: resistencias, diodos, CI o zócalos, condensadores, LED, redes RN1 y RN2, SW1, borneras, reguladores y J1.
2. Revisar la polaridad: banda de D1 y D2, `+` de electrolíticos, LED (pata larga al ánodo), muesca de los CI, punto de pin 1 de RN1 y RN2.
3. MCP1702-5002E/TO: abrir las patas de 1,27 a 2,54 mm. 1 = GND, 2 = entrada, 3 = salida, con la cara plana como marca la serigrafía.
4. LM1117T: 1 = ADJ, 2 = salida, 3 = entrada; **su pestaña está conectada a VLOAD,** no debe tocar nada metálico.
5. Las borneras encajan entre sí: unir J2…J5 y J6…J10 en una tira antes de soldarlas.
6. Sin CI ni cargas, alimentar con límite de corriente si es posible y medir: +5 V en C4 y unos 6 V en C2.
7. Colocar los CI con STOP en ON y START en OFF. Comprobar que el LED CLK parpadea a cerca de 1 Hz.
8. Soltar STOP y probar la secuencia con los LED, puenteando J2…J5 para simular los sensores.
9. Conectar una carga cada vez. Medir corriente de arranque, caída de VLOAD y temperatura del LM1117 y del ULN2003, y comprobar que la protección de la batería no corta.
10. Conectar los sensores y comprobar la polaridad de cada uno antes de un ciclo con agua.

Mantener los cables de motor cortos y lejos de los de los sensores. Si hay inestabilidad al arrancar un motor, soldar además un cerámico de 100 nF directamente en sus terminales.
Prototipo de laboratorio: no incluye protección independiente contra desborde ni marcha en seco.

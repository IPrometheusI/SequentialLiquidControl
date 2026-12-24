# Placa del mezclador · revisión B

Placa de dos capas, 99,8 × 99,9 mm, con todas las piezas de inserción. KiCad 10.

![Placa](docs/render_3d.png)

| Archivo | Contenido |
| --- | --- |
| [`SequentialLiquidControl.kicad_sch`](SequentialLiquidControl.kicad_sch) · [PDF](docs/esquematico.pdf) | Esquemático, en seis hojas |
| [`SequentialLiquidControl.kicad_pcb`](SequentialLiquidControl.kicad_pcb) | Placa |
| [`BOM/`](BOM/README.md) | Lista de compra con enlaces, existencias y precios |
| [`fabricacion/`](fabricacion/README.md) | Gerbers y comparación con los límites de JLCPCB |
| `ruteo/`, `logo/` | Ruteo guardado y logos de la serigrafía |

Los sensores se conectan a la izquierda y las cargas a la derecha. El display queda sobre los
interruptores de tiempo, y la ESP32 ocupa la esquina inferior derecha, con el USB hacia el borde. La cara
de abajo lleva impresas las ecuaciones de la máquina de estados.

| Vista superior | Vista inferior | Pistas |
| :---: | :---: | :---: |
| ![Vista superior](docs/render_3d_top.png) | ![Vista inferior](docs/render_3d_bottom.png) | ![Pistas](docs/pistas.png) |

La revisión eléctrica (ERC), las reglas de diseño (DRC) y la paridad entre esquemático y placa dan 0
errores. Las demás pruebas están en la [validación](../validacion/README.md).

> El esquemático, la placa y la lista de compra se generan con [`tools/`](../tools/). Un cambio hecho a
> mano en KiCad se pierde al [regenerar](../README.md#regenerar-la-placa).

## Alimentación

Batería recargable de 8,4 V ([BAT-CB2734](https://crcibernetica.com/9v-rechargeable-battery-650mah/)) por J1, con el adaptador
[PRT-09518](https://crcibernetica.com/9v-to-barrel-jack-adapter/). J1 es un conector de barril de 5,5 × 2,1 mm con centro positivo.
También sirve un adaptador de pared de 9 V y al menos 1 A. No usar más de 12 V: el MCP1702 admite hasta 13,2 V y el LM1117 se calienta demasiado.

- D1 protege contra la polaridad invertida.
- **+5 V** (MCP1702): alimenta solo la lógica.
- **VLOAD ≈ 5,96 V** (LM1117): alimenta bombas y motor. La placa no lleva interruptor general: se apaga quitando el plug.
- La ESP32 y el OLED no consumen de la batería: se alimentan por el USB de la computadora.

Las dos ramas están separadas pero comparten batería y GND: no hay aislamiento galvánico. Los detalles están en la [validación](../validacion/README.md).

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
| J11, J12 | Filas de la ESP32 | Zócalos hembra de 15 pines |
| J13 | GND 3V3 SCL SDA | Header macho de 4 pines para el OLED |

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

## Display

DS1 muestra el tiempo D fuera de Mix y cuenta hacia abajo durante Mix, hasta 0. De 10 a 15 queda **en blanco**, porque el CD4511 solo decodifica de 0 a 9:
con D = 15, el display se enciende a partir del 9, a los 6 s de empezar la mezcla. El 6 aparece sin el trazo superior y el 9 sin el inferior.

## ESP32 y OLED

La ESP32 solo lee: la máquina de estados funciona igual sin ella. Se calza en J11 y J12 con el USB hacia el borde inferior de la placa, y se alimenta por ese USB desde la computadora. Con la batería no se forma ningún lazo de GND, porque la batería no está unida a tierra.

**Antes de soldar los zócalos,** medir la distancia entre las dos filas de pines de la ESP32, porque cambia según el fabricante:

| Separación | Columna de J11 donde se suelda el zócalo izquierdo |
|---:|---|
| 25,4 mm | La externa, la más alejada de J12 |
| 22,86 mm | La interna, la más cercana a J12 |

Comprobar también que los nombres impresos en la ESP32 coinciden con esta tabla: EN arriba a la izquierda y D23 arriba a la derecha, con el USB abajo. Las placas de otros fabricantes pueden cambiar el orden.

| Señal | Pin de la ESP32 | Modo del pin |
|---|---|---|
| S0, S1, S2 | D25, D26, D27 | Salida |
| Z1, Z2 | D34, D35 | Entrada |
| SCL, SDA | D22, D21 | I2C |
| GND | Los dos GND | |
| 3V3 | 3V3 | Solo alimenta el OLED |
| VIN | VIN | Sin conectar |

S2 S1 S0 eligen un canal de 0 a 7, y Z1 y Z2 entregan a la vez la señal de ese canal en cada multiplexor:

| Canal | S2 S1 S0 | Z1 (U14) | Z2 (U15) |
|---:|---|---|---|
| 0 | 000 | V1 | L0 |
| 1 | 001 | V2 | L1 |
| 2 | 010 | V3 | L2 |
| 3 | 011 | MX | L3 |
| 4 | 100 | V0 | Q0 |
| 5 | 101 | /ALARMA | Q1 |
| 6 | 110 | START | Q2 |
| 7 | 111 | /RESET (bajo con STOP o al encender) | Q3 |

/ALARMA y /RESET están activas en bajo; las demás, en alto. Q3…Q0 es la cuenta del display en binario. V1…V0 y MX son el nivel lógico de cada salida, no si la carga gira.

- **Niveles:** un divisor en la placa deja el nivel alto de Z1 y Z2 en unos 3,2 V, y los selectores aceptan los 3,3 V de la ESP32. No hacen falta componentes externos.
- **Se encienden por separado:** la ESP32 puede estar encendida con la placa apagada, y al revés. La serie de 1 kΩ de los selectores y el divisor de Z1 y Z2 limitan esa corriente.
- **Sin ESP32,** RN4 mantiene el selector en 0 y la placa funciona igual.
- **Zona bajo la ESP32:** el NE555 y las resistencias de lectura quedan debajo. Si se usan zócalos para los CI, comprobar que U1 no toque la ESP32.
- **Wi-Fi:** la antena queda sobre el plano de GND de la placa, lo que puede reducir su alcance.

**OLED:** se une a J13 con cuatro cables hembra-hembra. El header lleva GND, 3V3, SCL y SDA, en el mismo orden que el OLED LCD-CB0088 de CRCibernética; otros modelos pueden traer VCC y GND al revés, así que hay que comparar con lo impreso en el módulo. Normalmente los módulos traen sus propias resistencias de pull-up de I2C; la placa no agrega otras. En la consola de la [maqueta](../3D/README.md) no caben los conectores Dupont de pie: ahí los cables van soldados.

## Armado

1. Soldar de menor a mayor altura: resistencias acostadas, diodos, CI o zócalos, condensadores, LED, redes RN1, RN2 y RN3, SW1, DS1, J13, zócalos de la ESP32, borneras, reguladores y J1.
2. Revisar la polaridad: banda de D1 y D2, `+` de electrolíticos, LED (pata larga al ánodo), muesca de los CI, punto de pin 1 de RN1 a RN4, y orientación de DS1 (punto decimal abajo a la derecha). U16 y RN3 van girados 180° respecto a los demás: guiarse por la serigrafía.
3. MCP1702-5002E/TO: abrir las patas de 1,27 a 2,54 mm. 1 = GND, 2 = entrada, 3 = salida, con la cara plana como marca la serigrafía.
4. LM1117T: 1 = ADJ, 2 = salida, 3 = entrada; **su pestaña está conectada a VLOAD,** no debe tocar nada metálico. En la maqueta asoma 0,4 mm por la tapa: cubrirla con cinta Kapton.
5. Las borneras encajan entre sí: unir J2…J5 y J6…J10 en una tira antes de soldarlas.

## Primer encendido

1. Sin CI ni cargas, alimentar con límite de corriente si es posible y medir: +5 V en C4 y unos 6 V en C2.
2. Colocar los CI con STOP en ON y START en OFF. Comprobar que el LED CLK parpadea a cerca de 1 Hz y que DS1 muestra el valor de 1, 2, 4 y 8 en SW1.
3. Soltar STOP y probar la secuencia con los LED, puenteando J2…J5 para simular los sensores. Durante Mix, DS1 debe contar hacia abajo.
4. Conectar una carga cada vez. Medir corriente de arranque, caída de VLOAD y temperatura del LM1117 y del ULN2003, y comprobar que la protección de la batería no corta. Repetirlo con la ESP32 en sus zócalos y comprobar si se reinicia al arrancar un motor.
5. Conectar los sensores y comprobar la polaridad de cada uno antes de un ciclo con agua.

Mantener los cables de motor cortos y lejos de los de los sensores. Si hay inestabilidad al arrancar un motor, soldar además un cerámico de 100 nF directamente en sus terminales.
Es un prototipo de laboratorio, sin protecciones independientes.

## Lista de compra

La [lista](BOM/README.md) enlaza cada producto, y el [CSV](BOM/BOM.csv) sirve para importarla. Precios del 7
de noviembre de 2026 para una placa, sin envío ni la fabricación de la PCB:

| Proveedor | Compra | Costo |
| --- | --- | --- |
| Mouser | Componentes de la placa: 35 líneas, 107 piezas | **₡16 528**, sin impuestos |
| [CRCibernética](https://crcibernetica.com/) | Batería, adaptador, display, OLED, motor, 4 bombas y 4 sensores | **$64,41** + IVA ($72,78 con el 13 %) |

Aparte van la ESP32, los cuatro cables del OLED y lo que pide la [maqueta](../3D/README.md#lo-que-falta-comprar).

## Cambios desde la revisión A

La revisión A no está en el repositorio. La B se rehízo para que fuera compacta y barata:

| | Revisión A | Revisión B |
| --- | --- | --- |
| Placa | 190 × 180 mm | **99,8 × 99,9 mm** |
| Componentes en Mouser | ₡35 922 | **₡16 528** |
| Integrados en DIP | 23 | **14** |
| Alimentación | 5 V regulados externos | **Batería de 8,4 V** |
| Potencia | 5 MOSFET, 5 Schottky y 15 pasivos | **Un ULN2003** |
| Temporizador | 2 contadores de 4 bits y una NAND de 8 | **Un contador de 4 bits**, con display |
| Reloj | TLC555 con trimmer de calibración | **NE555 fijo** |
| Interruptores | 2 DIP de 8 y 4 puentes | **1 DIP de 8** |

A cambio, las entradas no pasan por una doble sincronización y ya no hay interruptores para simular
los sensores: se puentean los dos pines de J2…J5.

<div align="center">

<img src="logo/logo.png" alt="Logo de Sequential Liquid Control" width="220">

# Sequential Liquid Control

Mezclador secuencial de líquidos con flip-flops y compuertas 74HC: máquina de
estados, temporizador de mezcla y salida de potencia, diseño de PCB en KiCad y
simulación de comportamiento en ngspice.

![KiCad](https://img.shields.io/badge/KiCad-10-314CB0?logo=kicad&logoColor=white)
![Logisim](https://img.shields.io/badge/Logisim-circuito_original-008080)
![Lógica](https://img.shields.io/badge/l%C3%B3gica-74HC-1f6feb)
![Simulación](https://img.shields.io/badge/simulaci%C3%B3n-ngspice-6f42c1)
![Estado](https://img.shields.io/badge/estado-en_desarrollo-orange)

<img src="docs/images/pcb_iso.png" alt="Vista 3D de la PCB, revisión B" width="820">

<sub>Vista 3D de la revisión B: 97,8 × 77,5 mm, dos capas y componentes de orificio pasante.</sub>

**[Abrir el proyecto KiCad](kicad/SequentialLiquidControl.kicad_pro)** ·
**[Esquemático](docs/esquematico.pdf)** ·
**[Validación](docs/VALIDACION.md)** ·
**[Montaje y uso](docs/MONTAJE_Y_USO.md)** ·
**[Lista de materiales](bom/COMPRAS.md)** ·
**[Gerbers](fab/SequentialLiquidControl_gerbers.zip)**

</div>

## Descripción

Este proyecto implementa un mezclador automático de líquidos gobernado por una
máquina de estados, sin microcontrolador. Llena un tanque con dos o tres
ingredientes, los mezcla durante un tiempo programable y vacía el tanque, guiado
por cuatro sensores de nivel.

El diseño parte del [enunciado del curso](docs/2-L%C3%B3gica%20secuencial.pdf) y
de los [circuitos originales](simulations/), y los traslada a una PCB de dos capas
con componentes de orificio pasante. Tres flip-flops guardan el estado y las
transiciones se calculan con compuertas 74HC.

La revisión B se alimenta con una
[**batería recargable de 8,4 V**](https://crcibernetica.com/9v-rechargeable-battery-650mah/)
por conector de barril. Maneja cuatro
[bombas](https://crcibernetica.com/mini-submersible-water-pump-3-6vdc/) y un
[motor](https://crcibernetica.com/small-dc-motor-4-5-6v/) con un ULN2003, y lee
cuatro [sensores de nivel](https://crcibernetica.com/side-mounted-liquid-level-switch/)
de contacto seco. [Pasa ERC y DRC](docs/VALIDACION.md) sin violaciones.

> **Esta revisión no se ha fabricado ni montado.** Se validó solo con hojas de
> datos, reglas de diseño y simulación. Ningún valor de este documento es una
> medición: la primera prueba física será la propia placa.

## Características principales

- Seis estados, con dos o tres ingredientes según el interruptor `NI`.
- Mezcla programable de 1 a 16 s, con un contador SN74HC161 de 4 bits y un reloj NE555 de 1 Hz.
- `STOP` asíncrono: apaga todas las salidas sin esperar al reloj.
- Alarma de estado inválido: los estados 100 y 101 mantienen las cargas apagadas hasta `STOP`.
- Cuatro bombas y un motor por un solo ULN2003, con un LED por salida.
- Reguladores separados para la lógica (MCP1702, 5 V) y las cargas (LM1117, unos 5,96 V).
- Borneras de 3,5 mm con la función de cada pin en la serigrafía y un solo DIP de 8 posiciones.
- Esquema jerárquico, PCB, compras, gerbers y validaciones generados desde [`tools/design.py`](tools/design.py).
- Lista de materiales con precios y existencias de Mouser y CRCibernética.

## Qué cambió desde la revisión A

La revisión B rehízo el diseño para que fuera compacto y barato, y volvió a las
ecuaciones originales de la máquina:

| Magnitud | Revisión A | Revisión B |
| --- | --- | --- |
| Placa | 190 × 180 mm | **97,8 × 77,5 mm**, un 78 % menos de área |
| Componentes de la PCB en Mouser | ₡35 922 | **₡13 289** |
| Integrados en DIP | 23 | **11** |
| Alimentación | 5 V regulados externos | **Batería de 8,4 V** con conector de barril |
| Borneras | 5 mm | **3,5 mm**, rotuladas pin a pin |
| Potencia | 5 MOSFET, 5 Schottky y 15 pasivos | **Un ULN2003** |
| Temporizador | 2 contadores de 4 bits y NAND de 8 | **Un contador de 4 bits** |
| Reloj | TLC555 con trimmer de calibración | **NE555 fijo**, sin calibrar |
| Interruptores | 2 DIP de 8 y 4 puentes de selección | **1 DIP de 8** |

A cambio, las entradas no pasan por una doble sincronización y los sensores ya no
se simulan con interruptores: para probar sin agua se puentean los dos pines de
J2…J5. Lo que esto implica está en [Validación](docs/VALIDACION.md).

## Diseño y construcción

Los integrados se reparten en dos filas, con las borneras de los sensores a la
izquierda y las de las cargas a la derecha. La placa tiene esquinas redondeadas de
3 mm y cuatro agujeros de montaje. El retorno de las cargas va por una pista propia
de 1 mm en la cara inferior.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/pcb_iso.png" alt="Vista isométrica de la PCB, revisión B" width="390"><br>
      <sub>Revisión B: vista isométrica</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/pcb_superior.png" alt="Vista superior de la PCB, revisión B" width="390"><br>
      <sub>Revisión B: vista superior</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/pcb_inferior.png" alt="Vista inferior de la PCB, revisión B" width="390"><br>
      <sub>Revisión B: vista inferior</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/pcb_cobre.png" alt="Vista de las pistas de cobre de la PCB, revisión B" width="390"><br>
      <sub>Revisión B: pistas de cobre</sub>
    </td>
  </tr>
</table>

### Funcionamiento

| Estado | Código `ABC` | Salida activa | Bornera | Avanza a |
| --- | --- | --- | --- | --- |
| Init | `000` | Ninguna | — | Fill_1, con `START` |
| Fill_1 | `001` | Bomba V1 | J6 | Fill_2, con `L1` |
| Fill_2 | `011` | Bomba V2 | J7 | Con `L2`: Mix si `NI = 0`, Fill_3 si `NI = 1` |
| Fill_3 | `010` | Bomba V3 | J8 | Mix, con `L3` |
| Mix | `110` | Motor MX | J9 | Empty, después de D + 1 s |
| Empty | `111` | Bomba de vaciado V0 | J10 | Init, con `L0` |
| Inválidos | `100`, `101` | LED de alarma, sin cargas | — | Init, solo con `STOP` |

Todo se configura en SW1, con ON hacia arriba:

| Posición | Serigrafía | Función en ON |
| --- | --- | --- |
| 1 | `NI` | Tres ingredientes; en OFF, dos |
| 2 | `ST` | `START`, muestreado con el reloj |
| 3 | `SP` | `STOP`: apaga todo de inmediato y mantiene Init |
| 4 | `TS` | `TEST`: desde Init, fuerza un estado inválido para demostrar la alarma |
| 5 a 8 | `1`, `2`, `4`, `8` | Tiempo de mezcla D, en binario |

El motor funciona D + 1 segundos: con `2` y `8` en ON, D vale 10 y la mezcla dura
unos 11 s. Los sensores `L1`, `L2` y `L3` (J3…J5) deben cerrarse al alcanzar su
nivel, y `L0` (J2) debe cerrarse con el tanque vacío. Las conexiones y la puesta en
marcha están en [Montaje y uso](docs/MONTAJE_Y_USO.md).

## Banco de simulación

La validación lee el netlist exportado de KiCad, evalúa el circuito físico pin a pin
con los [mapas de los integrados](tools/devices.py) y lo compara con el diagrama del
enunciado. El [informe](docs/VALIDACION.md) lo escribe el mismo proceso que genera
la placa:

| Comprobación | Alcance | Resultado |
| --- | --- | --- |
| Ecuaciones y Logisim originales contra el enunciado | 2048 combinaciones | 0 diferencias |
| Circuito físico, pin a pin desde el netlist | 1152 combinaciones | 0 fallos |
| Ciclos completos con 2 y 3 ingredientes y todos los valores de D | 32 ciclos | 0 fallos |
| `STOP` asíncrono desde cada estado | 8 estados | Pasa |
| Alarma, cargas apagadas y retención hasta `STOP` | 128 casos | Pasa |
| Carga, cuenta y `TZ` del contador | 16 valores | 0 fallos |
| XSPICE con retardos: 2 y 3 ingredientes, `STOP` en mezcla | 3 casos | Pasa |
| ERC, DRC eléctrico, sin conectar y paridad | Toda la placa | 0, 0, 0 y 0 |

También se probó que estas pruebas detectan errores: doce cableados equivocados a
propósito hicieron fallar la validación los doce. Esa prueba se corrió una vez y no
forma parte de la reconstrucción.

Los modelos son funcionales: no cubren metaestabilidad, ruido ni el comportamiento
real de las bombas. Con las tolerancias de las piezas, el periodo calculado del
reloj queda entre 0,897 y 1,154 s, alrededor de un nominal de 1,006 s.

## Alimentación y consumo

Son cálculos con hojas de datos y piezas típicas, no mediciones:

| Batería | VLOAD | Bomba a 350 mA | Motor a 250 mA | Lógica |
| --- | --- | --- | --- | --- |
| 8,4 V | 5,96 V | 4,76 V | 4,86 V | 5,0 V |
| 7,8 V | 5,96 V | 4,76 V | 4,86 V | 5,0 V |
| 7,4 V | 5,8 V | 4,6 V | 4,7 V | 5,0 V |
| 7,0 V | 5,4 V | 4,2 V | 4,3 V | 5,0 V |
| 6,5 V | 4,9 V | 3,7 V | 3,8 V | 5,0 V |

VLOAD se mantiene regulado con la batería por encima de 7,6 V. El motor pide de 4,5
a 6 V, así que es la primera carga que queda fuera de rango cuando la batería baja.

Las cargas y la lógica son **ramas separadas, no aisladas**: cada una tiene su
regulador, y D2 y C3 sostienen la lógica si el arranque de un motor hace caer la
batería. Comparten batería y GND, de modo que el ruido de los motores todavía puede
llegar por el plano de GND.

<details>
<summary>Ver la disipación y la autonomía estimadas</summary>

| Magnitud | Condición | Valor |
| --- | --- | --- |
| LM1117 | Batería llena, 400 mA, sin disipador, 25 °C de ambiente | 0,8 W, unos 73 °C en la unión |
| ULN2003AN | 400 mA | 0,56 W, unos 62 °C |
| Consumo en reposo | — | Unos 10,2 mA |
| Autonomía en reposo | 650 mAh nominales | Cerca de 64 h |
| Autonomía con bomba continua | 650 mAh nominales | Cerca de 1,8 h |

</details>

## Límites conocidos

- **Batería:** la tienda no publica su química, tensión de corte ni corriente máxima.
  Hay que comprobar que entrega el arranque de una bomba sin que su protección corte.
- **C21:** no se pudo leer la hoja de datos del FG18X5R1E475KRT06. La huella asume
  patas a 5 mm; hay que confirmarlo al comprar.
- **Bombas:** se apagan hasta 1 s después de que el sensor actúa, porque la máquina
  solo avanza con el reloj.
- **`START`:** funciona por nivel; si queda en ON, al terminar el vaciado arranca otro ciclo.
- **Entradas:** sin doble sincronización, un cambio de `L2` o `L0` justo en el flanco
  del reloj podría dejar el registro en un estado equivocado. Es muy improbable.
- **Seguridad:** es un prototipo de laboratorio, sin protección independiente contra
  desborde ni marcha en seco.

En banco falta medir la corriente de la batería, el arranque y el bloqueo de las
cargas, la temperatura del LM1117 y del ULN2003, el ruido sobre el reloj, su periodo
real y la polaridad de cada flotador.

## Lista de materiales

La [lista de materiales](bom/SequentialLiquidControl_bom.csv) sale de la definición
del circuito con [`export_bom.py`](tools/export_bom.py), y el
[detalle de compras](bom/COMPRAS.md) enlaza cada producto. Precios del 6 de noviembre
de 2026 para una placa, sin envío; no incluyen la fabricación de la PCB:

| Proveedor | Compra | Costo |
| --- | --- | --- |
| Mouser | 29 líneas, 80 piezas | **₡13 289**, sin impuestos |
| [CRCibernética](https://crcibernetica.com/) | Batería, adaptador, motor, 4 bombas y 4 sensores | **$53,91** + IVA ($60,92 con el 13 %) |

El pedido a Mouser lleva 1 pieza más de las 79 necesarias, porque comprar 10 borneras
sale más barato que comprar las 9 justas. La línea con menos existencias es
SN74HC10N, con 653 unidades.

Al montar, las patas del MCP1702 se abren de 1,27 a 2,54 mm para entrar en su huella.
La pestaña del LM1117 está conectada a VLOAD y no debe tocar nada metálico. Los 74HC
son CMOS: conviene manipularlos con cuidado frente a descargas electrostáticas.

## Fabricación

La placa se midió contra los
[límites publicados por JLCPCB](https://jlcpcb.com/capabilities/pcb-capabilities)
para 2 capas, FR-4, 1,6 mm y 1 oz, y cumple 24 de los 25 puntos de la
[medición](docs/jlcpcb.txt):

| Medida | Placa | Límite |
| --- | --- | --- |
| Pista mínima | 0,25 mm | 0,10 mm |
| Vía, taladro y diámetro | 0,40 y 0,80 mm | 0,15 y 0,25 mm |
| Anillo mínimo de agujero metalizado | 0,25 mm | 0,18 mm |
| Pista más cercana al borde | 0,77 mm | 0,20 mm |
| Línea de serigrafía | 0,15 mm | 0,15 mm |
| Alto de texto | 1,0 mm | 1,0 mm |
| Serigrafía a pad | **0,075 mm** | 0,15 mm, **no cumple** |

El punto que falla es de serigrafía, no eléctrico: 33 pares de texto y pad quedan por
debajo del límite. Esta medición es propia y no sustituye la revisión que hace JLCPCB
al subir los [gerbers](fab/SequentialLiquidControl_gerbers.zip).

## Reconstruir

```sh
zsh build.sh                 # todo, incluido el autorruteo
zsh build.sh --reuse-route   # conserva el ruteo si no cambiaron posiciones ni pines
```

Requiere KiCad 10, ngspice y Freerouting. Con KiCad abierto en este proyecto, el
proceso se detiene para no pisar cambios. Lo intermedio queda en `build/`, que se
puede borrar. Para actualizar precios y existencias se usa
[`mouser_snapshot.py`](tools/mouser_snapshot.py), con `MOUSER_SEARCH_API_KEY` en el
entorno.

## Estructura del repositorio

| Carpeta | Contenido |
| --- | --- |
| [`kicad`](kicad/) | Proyecto KiCad, bibliotecas locales y ruteo reutilizable de la revisión B. |
| [`tools`](tools/) | Definición del circuito, generación de esquema y PCB, validaciones y compras. |
| [`bom`](bom/) | Lista de materiales, detalle de compras y precios consultados en Mouser. |
| [`fab`](fab/) | Gerbers y taladros. |
| [`docs`](docs/) | Esquemático en PDF, montaje y uso, validación, medición de fabricación y enunciado. |
| [`docs/images`](docs/images/) | Vistas de la PCB. |
| [`simulations`](simulations/) | Circuitos originales del curso en Logisim y Multisim, sin cambios. |
| [`datasheets/revB`](datasheets/revB/) | Hojas de datos de las piezas. |
| [`logo`](logo/) | Logo del proyecto y trazados para la serigrafía. |

## Autores

- Maickol Fernández — Escuela de Ingeniería Electrónica, Tecnológico de Costa Rica.
- Jordi Pérez — Escuela de Ingeniería Electrónica, Tecnológico de Costa Rica.

Proyecto del curso **EL-3307 Diseño Lógico**.

## Licencia

Repositorio privado del proyecto académico. No se ha definido una licencia de
distribución.

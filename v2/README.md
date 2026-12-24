# Versión 2 · mezclador en una sola placa

La máquina de estados del curso en una PCB que maneja bombas, motor y sensores reales, con una
maqueta para probarla.

| Carpeta | Contenido |
| --- | --- |
| [`PCB/`](PCB/README.md) | Proyecto de KiCad, conexiones, armado, lista de compra y gerbers |
| [`3D/`](3D/README.md) | Maqueta para imprimir y guía de montaje |
| [`validacion/`](validacion/README.md) | Resultados de las pruebas del circuito y de la placa |
| [`paper/`](paper/SequentialLiquidControl.pdf) | Artículo en formato IEEE |
| [`tools/`](tools/) | Programas que generan y validan la placa |

## Cómo funciona

| Estado | Código `ABC` | Qué se enciende | Avanza a |
| --- | --- | --- | --- |
| Init | `000` | Nada | Fill_1, con `START` |
| Fill_1 | `001` | Bomba 1 (V1) | Fill_2, con `L1` |
| Fill_2 | `011` | Bomba 2 (V2) | Con `L2`: Fill_3 si `NI` está en ON; si no, Mix |
| Fill_3 | `010` | Bomba 3 (V3) | Mix, con `L3` |
| Mix | `110` | Motor (MX) | Empty, al terminar el tiempo |
| Empty | `111` | Bomba de vaciado (V0) | Init, con `L0` |
| Inválidos | `100`, `101` | Alarma, sin cargas | Init, solo con `STOP` |

1. **Memoria.** Un SN74HC175 guarda el estado y avanza con un reloj NE555 de 1 Hz.
2. **Decisión.** Un CD74HC238 decodifica el estado y unas pocas compuertas NAND calculan el siguiente.
3. **Tiempo.** Un SN74HC191 cuenta hacia abajo durante la mezcla y un display muestra la cuenta.
4. **Potencia.** Un ULN2003 enciende las bombas y el motor, con un LED por salida.
5. **Alimentación.** Un regulador para la lógica (5 V) y otro para las cargas (unos 6 V).
6. **Lectura opcional.** Dos multiplexores entregan 16 señales a una ESP32.

## Lo que conviene saber

- `START` funciona por nivel: si queda en ON, al terminar el vaciado empieza otro ciclo.
- Las bombas se apagan hasta 1 s después de que actúa el sensor, porque la máquina avanza con el reloj.
- El display queda en blanco de 10 a 15, porque su decodificador solo muestra cifras de 0 a 9.
- Las entradas no tienen doble sincronización. Un sensor que cambie justo en el flanco del reloj podría
  llevar a un estado equivocado; es muy improbable.
- Es un prototipo de laboratorio, sin protecciones independientes.

## Por comprobar

Nada se ha fabricado ni medido. En el banco falta revisar:

- que la batería entregue el arranque de las bombas sin cortarse, porque la tienda no publica su
  corriente máxima;
- la temperatura de los reguladores y del ULN2003;
- el ruido de los motores sobre el reloj y la ESP32, el periodo real del reloj y el brillo del display;
- la separación de patas de C21 y la distancia entre filas de la ESP32, antes de soldar.

El detalle está en la [validación](validacion/README.md).

## Regenerar la placa

El esquemático, la PCB, la lista de compra, los gerbers y el informe de validación salen de
[`tools/design.py`](tools/design.py). Desde esta carpeta:

```sh
zsh build.sh                 # todo, incluido el ruteo automático
zsh build.sh --reuse-route   # conserva el ruteo si no cambiaron posiciones ni pines
```

Requiere KiCad 10, ngspice y Freerouting. Hay que cerrar el proyecto en KiCad antes de empezar. Lo
intermedio queda en `build/`, que se puede borrar. Los precios se actualizan aparte con
[`mouser_snapshot.py`](tools/mouser_snapshot.py), que necesita `MOUSER_SEARCH_API_KEY` en el entorno.

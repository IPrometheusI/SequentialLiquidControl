<div align="center">

<img src="v2/PCB/logo/logo.png" alt="Logo de Sequential Liquid Control" width="170">

# Mezclador secuencial de líquidos

Llena un tanque con dos o tres ingredientes, los mezcla y lo vacía, todo con flip-flops y
compuertas, sin microcontrolador. El repositorio reúne dos versiones del proyecto.

![KiCad](https://img.shields.io/badge/KiCad-PCB%20rev.%20B-314CB0?logo=kicad&logoColor=white)
![Logisim](https://img.shields.io/badge/Logisim-circuito%20original-008080)
![ngspice](https://img.shields.io/badge/ngspice-simulaci%C3%B3n-e16737)
![Autodesk Fusion](https://img.shields.io/badge/Fusion-maqueta%203D-0696D7?logo=autodesk&logoColor=white)
![Estado](https://img.shields.io/badge/estado-v2%20simulada-yellow)
![Licencia](https://img.shields.io/badge/licencia-CC%20BY%204.0-lightgrey)

<table>
  <tr>
    <th align="center" width="50%">Versión 1</th>
    <th align="center" width="50%">Versión 2 (actual)</th>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/v1_maquina_estados.png" alt="Máquina de estados de la versión 1 en Logisim" width="420"><br>
      <sub>Diseño del curso, con compuertas en Logisim</sub>
    </td>
    <td align="center" width="50%">
      <img src="v2/3D/docs/vistas.png" alt="Modelo 3D de la maqueta de la versión 2" width="420"><br>
      <sub>Una sola placa, con maqueta para imprimir en 3D</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="#versión-1-diseño-del-curso"><b>Ver versión 1</b></a> ·
      <a href="v1/README.md">Archivos originales</a>
    </td>
    <td align="center" width="50%">
      <a href="#versión-2-mezclador-en-una-placa"><b>Ver versión 2</b></a> ·
      <a href="v2/paper/SequentialLiquidControl.pdf">Paper</a> ·
      <a href="v2/PCB/README.md">PCB</a> ·
      <a href="v2/3D/README.md">Maqueta</a> ·
      <a href="v2/validacion/README.md">Validación</a>
    </td>
  </tr>
</table>

</div>

## Principio de funcionamiento

1. Con `START`, una bomba llena el tanque con el primer ingrediente hasta que un sensor avisa que
   llegó a su nivel.
2. Lo mismo ocurre con el segundo y, si se eligieron tres, con el tercero.
3. Un motor mezcla durante el tiempo programado.
4. Otra bomba vacía el tanque y el sistema queda listo para otro ciclo.

`STOP` lo detiene todo en cualquier momento. Quien recuerda en qué paso va el proceso es una
**máquina de estados** de tres flip-flops:

<p align="center">
  <img src="docs/images/diagrama_estados.png" alt="Diagrama de estados del mezclador" width="520"><br>
  <sub>Cada círculo es un paso; cada flecha, la señal que lo hace avanzar. <code>NI</code> elige dos o tres ingredientes y <code>TZ</code> avisa que terminó la mezcla.</sub>
</p>

## Diferencias entre versiones

| | Versión 1 | Versión 2 |
| --- | --- | --- |
| Construcción | Circuitos en Logisim y Multisim | **PCB de 99,8 × 99,9 mm** y maqueta para imprimir en 3D |
| Máquina de estados | 3 flip-flops y 69 compuertas | 3 flip-flops, un decodificador y compuertas NAND |
| Temporizador | Contador de 7 bits | Contador de 4 bits: de 1 a 16 s |
| Tiempo restante | No se muestra | En un display de siete segmentos |
| `STOP` | Actúa en el siguiente pulso del reloj | **Actúa de inmediato** |
| Estado inválido | Sin aviso | Alarma con LED y salidas apagadas |
| Salidas | Señales lógicas | Cuatro bombas y un motor |
| Lectura externa | No | ESP32 opcional, con pantalla OLED |

## Versión 1: diseño del curso

Se hizo para el curso EL-3307 Diseño Lógico. Son dos circuitos en Logisim: la máquina de estados,
que aparece en la portada, y el temporizador de la mezcla.

<p align="center">
  <img src="docs/images/v1_temporizador.png" alt="Temporizador de la versión 1 en Logisim" width="420"><br>
  <sub>Temporizador: carga un número de 7 bits y cuenta hacia abajo hasta cero.</sub>
</p>

Los archivos y sus ecuaciones están en [`v1/`](v1/README.md).

## Versión 2: mezclador en una placa

- Mezcla de dos o tres ingredientes, con duración ajustable.
- Display que muestra el tiempo programado y la cuenta regresiva.
- Todos los ajustes en un solo grupo de ocho interruptores.
- Borneras rotuladas para cuatro bombas, un motor y cuatro sensores.
- Alimentación con una batería recargable de 8,4 V.
- Zócalos para una ESP32 que solo observa: la máquina funciona igual sin ella.

| Placa | Maqueta |
| :---: | :---: |
| ![Placa](v2/PCB/docs/render_3d.png) | ![Maqueta, con el recorrido de los cables](v2/3D/docs/cables.png) |

La [maqueta](v2/3D/README.md) trae los tres depósitos, el tanque de mezcla, el recipiente de
producto y la consola de la placa, con canaletas para llevar los cables.

Así se ve un ciclo completo en la simulación:

<p align="center">
  <img src="docs/images/v2_ciclo.png" alt="Simulación de un ciclo con tres ingredientes" width="820"><br>
  <sub>En naranja, <code>START</code> y los sensores; en azul, las bombas y el motor; en verde, la cuenta regresiva.</sub>
</p>

Los estados, los límites conocidos y cómo regenerar la placa están en [`v2/`](v2/README.md).

## Validación

Un programa toma las conexiones del esquemático de KiCad y las compara con el diagrama de estados del
curso en todas las combinaciones de entrada. También simula ciclos completos en ngspice y revisa la
placa con las reglas de fabricación. [Todas las pruebas eléctricas pasan](v2/validacion/README.md).

**Falta armar la placa y medirla, e imprimir la maqueta.** Hasta entonces, los resultados son una
predicción.

## Construirlo

1. Pedir la placa con los [gerbers](v2/PCB/fabricacion/README.md).
2. Comprar las piezas de la [lista de compra](v2/PCB/BOM/README.md), en Mouser y CRCibernética.
3. Seguir el [orden de armado y el primer encendido](v2/PCB/README.md#armado).
4. Imprimir y montar la [maqueta](v2/3D/README.md).

## Paper

[Mezclador Secuencial de Líquidos con Flip-Flops y Compuertas 74HC en una Sola Placa](v2/paper/SequentialLiquidControl.pdf),
en formato IEEE. Se compila con [`compilar.sh`](v2/paper/compilar.sh).

## Estructura

```
v1/   circuitos y ecuaciones originales del curso
v2/   PCB/  3D/  validacion/  paper/  tools/
docs/ imágenes de este README
```

## Autores

- Maickol A. Fernández Obando
- Jordi Pérez Barquero

Escuela de Ingeniería Electrónica, Tecnológico de Costa Rica.

## Licencia

[CC BY 4.0](LICENSE). Las hojas de datos y el enunciado del curso pertenecen a sus autores y no se
incluyen.

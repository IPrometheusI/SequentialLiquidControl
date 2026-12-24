# Versión 1 · diseño del curso

Circuitos originales del proyecto de EL-3307 Diseño Lógico, sin modificar. Se abren con
Logisim 2.7.1 y Multisim.

| Archivo | Contenido |
| --- | --- |
| [`STATE_MACHINE_V5.circ`](simulacion/STATE_MACHINE_V5.circ) | Máquina de estados en Logisim |
| [`Temporizador.circ`](simulacion/Temporizador.circ) | Temporizador de la mezcla en Logisim |
| [`Temporizador.ms14`](simulacion/Temporizador.ms14) | Temporizador en Multisim |
| [`EQUATIONS.txt`](simulacion/EQUATIONS.txt) | Ecuaciones de la máquina de estados |
| [`TEMPO_EQUATIONS.txt`](simulacion/TEMPO_EQUATIONS.txt) | Ecuaciones de otra versión del temporizador, con un flip-flop por estado |
| `enunciado/` | Enunciado del curso. No se incluye en el repositorio por derechos de autor |

## Máquina de estados

Tres flip-flops guardan el paso actual, `ABC`, y 69 compuertas calculan el siguiente y las salidas.

![Máquina de estados en Logisim](../docs/images/v1_maquina_estados.png)

La imagen se dibujó a partir del archivo de Logisim y está cortada en dos columnas: los cables que
salen por abajo a la izquierda siguen arriba a la derecha.

| Entradas | | Salidas | |
| --- | --- | --- | --- |
| `L0` | Tanque vacío | `V1`, `V2`, `V3` | Llenado de cada ingrediente |
| `L1`, `L2`, `L3` | Nivel de cada ingrediente | `MX` | Mezcla |
| `NI` | Tres ingredientes, o dos | `V0` | Vaciado |
| `START`, `STOP` | Inicio y parada | `PST` | Carga del temporizador |
| `TZ` | El temporizador llegó a cero | `TM` | Cuenta del temporizador |

## Temporizador

Con `LOAD` carga un número de 7 bits y con `COUNT` cuenta hacia abajo hasta quedarse en cero.

<p align="center">
  <img src="../docs/images/v1_temporizador.png" alt="Temporizador en Logisim" width="520">
</p>

La [versión 2](../v2/README.md) conserva la misma secuencia y la lleva a una placa.

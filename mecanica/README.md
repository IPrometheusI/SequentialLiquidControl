# Maqueta — revisión B

Planta completa para usar la placa con agua: tres depósitos con bomba, tanque de mezcla con
agitador y cuatro sensores, recipiente de producto y consola para la PCB. Ocupa 335 × 210 mm.

<img src="vista.png" alt="Maqueta de Sequential Liquid Control en Fusion" width="820">

> Diseño sin imprimir ni probar con agua. Los volúmenes, corrientes y holguras son cálculos.

**[STL para imprimir](stl/)** · **[Ensamble en STEP](maqueta.step)** · **[Generador para Fusion](maqueta.py)**

## Piezas impresas

Los [STL](stl/) ya vienen en la orientación de impresión. Están pensados para la Creality K1C con boquilla de 0,4 mm y no necesitan soportes; el puente más largo es de 32 mm.
Con PLA, 3 perímetros y 15 % de relleno son **unos 1,15 kg** (estimado), sin contar fallos.

| Pieza | Cant. | Medidas (mm) | Orientación |
|---|---:|---|---|
| Base húmeda, con la bajante de cables | 1 | 200 × 210 × 107 | Normal |
| Base de la consola | 1 | 135 × 210 × 56 | Normal |
| Tanque de mezcla | 1 | 130 × 96 × 118 | Normal, 4 perímetros |
| Tapa del tanque, con las canaletas | 1 | 173 × 112 × 51 | **Volteada**, cara superior en la cama |
| Depósito de ingrediente | 3 | 62 × 90 × 103 | Normal, 4 perímetros |
| Tapa de depósito 1, 2 y 3 | 1 de cada | 62 × 90 × 7 | **Volteada** |
| Recipiente de producto | 1 | 121 × 89 × 112 | Normal, 4 perímetros |
| Caja de la PCB | 1 | 129 × 108 × 26 | Normal |
| Tapa de la consola | 1 | 129 × 108 × 18 | **Volteada** |
| Brida del OLED | 1 | 46 × 8 × 5 | Tacos hacia arriba |
| Capuchón del motor | 1 | 25 × 36 × 34 | Orejas en la cama |
| Agitador | 1 | Ø14 × 80 | Vertical, con borde de adherencia |
| Gancho de la manguera | 1 | 23 × 15 × 16 | Normal |

Una pieza impresa puede filtrar: probar cada recipiente con agua antes de montarlo y, si hace falta,
sellarlo por dentro con epoxi.

## Tornillería

| Dónde | Inserto | Tornillo |
|---|---|---|
| PCB a la caja | 4 ruthex RX-M3x5.7 | 4 M3 × 6 botón |
| Tapa a la caja | 4 ruthex RX-M3x5.7 | 4 M3 × 8 botón |
| Capuchón del motor a la tapa del tanque | 2 ruthex RX-M3x5.7 | 2 M3 × 10 botón |
| Brida del OLED a la tapa | 2 Ktehloy M2.5 × 4 | 2 M2.5 × 6 Allen |
| Unión de las dos bases | — | 2 M3 × 12 botón con tuerca |

Los agujeros para inserto miden Ø4 × 7 mm (M3) y Ø3,2 mm (M2.5).

## Lo que falta comprar

- Manguera cristal de 1/4" (6,35 mm interior, 9,5 mm exterior): 1,5 m. Entra a presión en la boquilla de 7,45 mm; ayuda calentarla en agua.
- Cable de dos hilos, de hasta 3,3 mm: 2,5 m para el motor y las prolongaciones.

Bombas, sensores, motor, batería y OLED son los de la [lista de compras](../bom/COMPRAS.md).

## Montaje

1. Sensores, con la cola hacia afuera, el empaque por dentro y la tuerca por fuera:

   | Sensor | Pared del tanque | Altura del eje | Flotador |
   |---|---|---:|---|
   | L0 | Derecha, adelante | 21 mm | **Invertido:** sube al mojarse y descansa cerrado en vacío |
   | L1 | Derecha, atrás | 46 mm | Cuelga en vacío y cierra al subir |
   | L2 | Izquierda, atrás | 66 mm | Igual que L1 |
   | L3 | Izquierda, adelante | 86 mm | Igual que L1 |

2. Una bomba en el nido del tanque, con la toma hacia la derecha, y una en cada depósito, con la toma hacia adelante. Sujetar cada cable a su manguera con una brida, lejos del agitador.
3. Motor sobre la tapa del tanque, bajo el capuchón. El agitador entra por debajo, a presión en el eje de 2 mm. Debe girar libre en el tubo guía.
4. Pasar las mangueras por las tapas. Las de llenado terminan al ras de sus guías, y la de salida, en el gancho del recipiente de producto.
5. Tender los cables como se indica abajo.
6. Recortar las patas de los componentes: hay 5 mm entre la PCB y el piso. La caja descansa en el atril sin tornillos.
7. OLED: apoyarlo contra la tapa y apretar la brida. Soldar sus cuatro cables al módulo y a `J13`, porque los conectores Dupont de pie no caben bajo la tapa.
8. Aislar con cinta Kapton la aleta de `U12`, que asoma 0,4 mm por la tapa y está conectada a VLOAD, unos 6 V.
9. La batería entra por el costado derecho de la base, y el plug, por el costado derecho de la tapa.

## Recorrido de los cables

<img src="cables.png" alt="Vista trasera con los cables en sus canaletas, sin depósitos ni caja" width="820">

Azul, sensores; naranja, motor y bombas. Van en carriles separados hasta la bajante.

| Cable | Recorrido | Bornera | Largo |
|---|---|---|---:|
| L0 y L1 | Aberturas propias en la pared izquierda del atril | `J2`, `J3` | 14 y 8 cm |
| L2 y L3 | Canaleta izquierda, carril delantero y bajante | `J4`, `J5` | 40 y 46 cm |
| Bombas 1, 2 y 3 | Agujero y surco en la tapa del depósito, muesca y carril trasero | `J6`, `J7`, `J8` | 51, 45 y 39 cm |
| Motor | Esquina del capuchón, surco en la tapa y carril trasero | `J9` | 43 cm |
| Bomba de vaciado | Junto a su manguera, surco en la tapa y carril trasero | `J10` | 48 cm |

- La bajante lleva siete cables al atril. Allí los sensores van a la ranura izquierda de la caja, y las cargas pasan por detrás de la batería hasta la derecha.
- Las canaletas abren hacia arriba y la bajante tiene una ranura lateral. Con unos 5 cm de cable de sobra, la tapa del tanque se levanta sin soltar las borneras.
- Las bombas traen 20 cm de cable y los sensores 40: hay que prolongar las cuatro bombas, L3 y, por margen, L2. Dejar los empalmes en la canaleta, nunca dentro del agua.

## Números de diseño

| Magnitud | Valor |
|---|---|
| Ingredientes 1, 2 y 3 por ciclo | 242, 212 y 211 mL |
| Residuo que queda con L0 cerrado | 63 mL |
| Primer llenado, con el tanque seco | 305 mL del ingrediente 1 |
| Volumen de cada depósito, lleno a 1 cm del borde | Unos 345 mL aprovechables: alcanza para un ciclo |
| Exceso mientras llega el flanco del reloj | Hasta 32 mL, 3 mm de nivel |
| Motor con las palas en agua | De 230 a 340 mA y de 3500 a 5700 rpm |

- **Sin sifón:** todas las mangueras descargan por encima del nivel más alto del recipiente de origen, así que el agua se detiene al apagar la bomba, también con `STOP`.
- **Desborde:** si un sensor de nivel no cierra, se vacía un solo depósito. En el peor caso el tanque llega a 941 mL y le caben 1032.
- **Sin protección contra marcha en seco:** con `START` en ON arranca otro ciclo, y los depósitos no alcanzan para dos.
- **Un lote por vez:** el recipiente de producto admite 1 L y un lote de tres ingredientes son unos 700 mL.

## Medir antes de imprimir

- **OLED:** se asumió un módulo de 27,3 × 27,8 × 2,8 mm (`oled_a`, `oled_e`). La brida no usa sus agujeros.
- **ESP32:** se usaron las cotas del modelo 3D de la DevKit V1 de 30 pines. Sobre su zócalo llega a 14,2 mm y la tapa deja 16.
- **Motor:** 27,5 × 20 × 15 mm según la tienda. Probar primero el capuchón y el agitador, que se imprimen rápido.
- **Sensor:** la brida y la tuerca se estimaron en 20 mm, porque su plano no las acota. El ángulo al que conmuta tampoco se publica, y los niveles reales pueden variar unos milímetros.

## Cambiar o regenerar el modelo

Las medidas están en Fusion, en *Modificar → Parámetros*. Lo que mueve piezas del ensamble se cambia en
`PARAMETROS`, dentro de [`maqueta.py`](maqueta.py), y se vuelve a ejecutar el script en Fusion. Para que incluya
la placa como referencia, exportarla antes desde la raíz del repositorio:

```sh
kicad-cli pcb export step --subst-models -f --user-origin 59.95x149.95mm \
  -o build/slc_pcb.step kicad/SequentialLiquidControl.kicad_pcb
```

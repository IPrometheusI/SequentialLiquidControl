# Archivos de fabricación · revisión B

[`SequentialLiquidControl_gerbers.zip`](SequentialLiquidControl_gerbers.zip) contiene los gerbers y
taladros de la [placa](../README.md). Para pedirla en JLCPCB, subir el ZIP y elegir 2 capas, FR-4,
1,6 mm y cobre de 1 oz. Mide 99,8 × 99,9 mm, dentro de la categoría más barata.

La placa se comparó con los [límites publicados](https://jlcpcb.com/capabilities/pcb-capabilities) y
cumple 24 de los 25 puntos de la [medición](jlcpcb.txt):

| Medida | Placa | Límite |
| --- | --- | --- |
| Pista mínima | 0,25 mm | 0,10 mm |
| Vía, taladro y diámetro | 0,40 y 0,80 mm | 0,15 y 0,25 mm |
| Anillo mínimo de agujero metalizado | 0,25 mm | 0,18 mm |
| Cobre más cercano al borde | 0,37 mm | 0,20 mm |
| Línea de serigrafía | 0,15 mm | 0,15 mm |
| Alto de texto | 1,0 mm | 1,0 mm |
| Serigrafía a pad | **0,075 mm** | 0,15 mm, **no cumple** |

El punto que falla es estético: algunos textos quedan muy cerca de un pad y podrían salir recortados.
Esta medición es propia y no sustituye la revisión que hace JLCPCB al recibir los archivos.

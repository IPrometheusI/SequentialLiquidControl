#!/usr/bin/env python3
"""Clases de red y reglas del proyecto KiCad, sin exclusiones de ninguna regla."""
import copy
import json
from pathlib import Path

import design as D

p = Path(__file__).resolve().parents[1] / 'kicad' / (D.PROYECTO + '.kicad_pro')
d = json.loads(p.read_text())
classes = d['net_settings']['classes']
base = copy.deepcopy(classes[0])
result = []
# HighCurrent a 0,6 mm: con 0,8 mm Freerouting no cierra la placa. 0,6 mm en 1 oz soporta unos 1,7 A con 10 °C de aumento,
# y cada canal del ULN2003 da como máximo 0,5 A.
for name, width, via, drill, priority in [('Default', .25, .8, .4, 3), ('Power', .3, .8, .4, 2), ('HighCurrent', .6, 1.0, .5, 1), ('Ground', .3, .8, .4, 0)]:
    c = copy.deepcopy(base)
    c.update(name=name, track_width=width, via_diameter=via, via_drill=drill, priority=priority)
    result.append(c)
d['net_settings']['classes'] = result
# Las redes locales de una hoja se llaman /Hoja/RED, así que cada nombre lleva también el patrón */RED.
# Sin él, VIN, VBAT y OUT_* quedaban en Default y se ruteaban a 0,25 mm. tools/validar_layout.py lo vigila.
patrones = lambda clase, nombres: [{'netclass': clase, 'pattern': p} for n in sorted(nombres) for p in (n, '*/' + n)]
d['net_settings']['netclass_patterns'] = patrones('Power', D.POWER_LOGIC) + patrones('Ground', {'GND'}) + patrones('HighCurrent', D.HIGH_CURRENT)
d['meta']['filename'] = D.PROYECTO + '.kicad_pro'
# Un rayo de 0,5 mm basta en estos pads lógicos, que además llevan pista de GND
d['board']['design_settings']['rules']['min_resolved_spokes'] = 1
p.write_text(json.dumps(d, indent=2) + '\n')

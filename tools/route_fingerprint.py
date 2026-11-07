#!/usr/bin/env python3
"""Permite reutilizar el SES solo si no cambiaron la geometría ni los pines de ninguna pieza."""
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D  # noqa: E402

p = Path('kicad/ruteo/geometry.json')
data = dict(board=D.PLACA, parts=[{k: c[k] for k in ('ref', 'fp', 'pcb', 'pines')} for c in D.PIEZAS], pre=D.PRE_RUTEO, senal=D.PRE_SENAL)
digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
ses = Path('kicad/ruteo/SequentialLiquidControl.ses')
ses_hash = hashlib.sha256(ses.read_bytes()).hexdigest()
if sys.argv[1] == 'capture':
    p.write_text(json.dumps(dict(geometry=digest, ses=ses_hash), indent=2) + '\n')
else:
    assert json.loads(p.read_text()) == dict(geometry=digest, ses=ses_hash), 'Cambió la geometría o el SES: correr el build completo'
print('Huella de geometría y SES:', digest[:12])

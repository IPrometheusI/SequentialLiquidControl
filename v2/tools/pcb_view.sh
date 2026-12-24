#!/bin/bash
# PNG de la placa sin rellenos de zona, que tapan las pistas. No modifica la placa original.
# Uso: tools/pcb_view.sh <placa.kicad_pcb> <salida.png> [ancho_px] [capas]
set -u
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source "$HERE/kicad_env.sh"
B=$1; PNG=$2; W=${3:-1800}; L=${4:-B.Cu,F.Cu,F.SilkS,Edge.Cuts}
T=$(mktemp -d)
cp "$B" "$T/v.kicad_pcb"
cp "${B%.kicad_pcb}.kicad_pro" "$T/v.kicad_pro" 2>/dev/null
"$KPY" - "$T/v.kicad_pcb" <<'PY' 2>/dev/null
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
for z in b.Zones():
    if not z.GetIsRuleArea():
        z.UnFill()
b.Save(sys.argv[1])
PY
"$CLI" pcb export svg --mode-single --layers "$L" --page-size-mode 2 --exclude-drawing-sheet --output "$T/v.svg" "$T/v.kicad_pcb" >/dev/null 2>&1
rsvg-convert -w "$W" -b '#1b1b1b' "$T/v.svg" -o "$PNG" && echo "$PNG"

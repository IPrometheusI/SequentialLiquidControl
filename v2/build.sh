#!/bin/zsh
# Reconstruye todo desde tools/design.py. Con --reuse-route conserva el ruteo si la geometría no cambió.
# Lo intermedio va a build/, que se puede borrar sin perder nada.
set -e -o pipefail
cd "${0:A:h}"
if (( $# > 1 )) || { (( $# == 1 )) && [[ "$1" != --reuse-route ]]; }; then
  echo 'Uso: zsh build.sh [--reuse-route]'; exit 2
fi
source tools/kicad_env.sh
B=PCB/SequentialLiquidControl
N=build/SequentialLiquidControl.net
R=build/routing/SequentialLiquidControl
mkdir -p build/physical build/routing build/sources build/gerbers PCB/BOM PCB/docs PCB/fabricacion PCB/ruteo validacion
if [[ -n "$(find PCB -maxdepth 1 -name '~*.lck')" ]]; then
  echo 'KiCad tiene el proyecto abierto: cerrarlo antes de regenerar.'; exit 1
fi
if (( $# )); then python3 tools/route_fingerprint.py check; fi
# Los archivos originales del curso no se tocan
python3 - <<'PY'
import hashlib,json
from pathlib import Path
n=0
for name,item in json.load(open('tools/originales.json')).items():
    if '/enunciado/' in name and not Path(name).exists():
        print('El enunciado no está en el repositorio: se omite');continue
    assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==item['sha256'],name+' cambió'
    n+=1
print(f'Archivos originales: {n} sin cambios')
PY
# Diseño original y circuito nuevo contra el diagrama del enunciado
python3 tools/validar_logica.py
python3 tools/validar_timer.py
python3 tools/validar_fisico.py > build/physical/fisico_design.log
python3 tools/trazar_logo_slc.py 2>/dev/null
# Esquemático y netlist
python3 tools/gen_schematic.py
python3 tools/configure_project.py
bash tools/kicad_check.sh PCB --erc-only
"$CLI" sch export netlist --format kicadsexpr -o "$N" "$B.kicad_sch" > build/physical/export_net.log 2>&1
python3 tools/comparar_redes.py "$N"
python3 tools/validar_fisico.py "$N" | cut -c1-160
python3 tools/validar_spice.py "$N"
python3 tools/validar_analogico.py "$N"
# PCB. El ruteo vive en PCB/ruteo/ para poder reutilizarlo.
"$KPY" tools/gen_pcb.py dsn "$R.dsn" > build/routing/placement.log 2>&1
if (( $# == 0 )); then
  bash tools/rutear.sh "$R.dsn" "$R.ses"
  cp "$R.ses" PCB/ruteo/SequentialLiquidControl.ses
  python3 tools/route_fingerprint.py capture
fi
"$KPY" tools/gen_pcb.py finish PCB/ruteo/SequentialLiquidControl.ses 2>&1 | tee build/routing/finish.log | grep -a -E 'Vías|Pistas'
bash tools/kicad_check.sh PCB
# Lo que el DRC no ve: clases de red, anchos, desacople y cobre bajo los tornillos
"$KPY" tools/validar_layout.py "$B.kicad_pcb"
"$KPY" tools/comparar_redes.py "$N" --pcb "$B.kicad_pcb" 2>/dev/null | tail -2
"$KPY" tools/medir_jlc.py "$B.kicad_pcb" > PCB/fabricacion/jlcpcb.txt 2> build/physical/dfm_stderr.log
tail -1 PCB/fabricacion/jlcpcb.txt
# Compras: PCB/BOM/mouser_snapshot.json se actualiza aparte con tools/mouser_snapshot.py
python3 tools/export_bom.py
# Documentos y vistas
"$CLI" sch export pdf -o PCB/docs/esquematico.pdf "$B.kicad_sch" > build/physical/export_pdf.log 2>&1
bash tools/pcb_view.sh "$B.kicad_pcb" PCB/docs/pistas.png 1800 > build/physical/view.log 2>&1
"$CLI" pcb render --side top --width 1600 --height 1300 --background opaque --quality basic -o PCB/docs/render_3d_top.png "$B.kicad_pcb" > build/physical/render.log 2>&1
"$CLI" pcb render --side top --rotate '-35,0,25' --zoom 0.85 --width 1600 --height 1200 --background opaque --quality high --floor -o PCB/docs/render_3d.png "$B.kicad_pcb" >> build/physical/render.log 2>&1
"$CLI" pcb render --side bottom --width 1600 --height 1300 --background opaque --quality basic -o PCB/docs/render_3d_bottom.png "$B.kicad_pcb" >> build/physical/render.log 2>&1
# Archivos de fabricación
python3 - <<'PY'
from pathlib import Path
for p in Path('build/gerbers').glob('SequentialLiquidControl*'):
    if p.is_file():p.unlink()
PY
"$CLI" pcb export gerbers --layers 'F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts' --subtract-soldermask -o build/gerbers/ "$B.kicad_pcb" > build/physical/gerber_export.log 2>&1
"$CLI" pcb export drill --excellon-separate-th --generate-map --map-format gerberx2 -o build/gerbers/ "$B.kicad_pcb" > build/physical/drill_export.log 2>&1
python3 - <<'PY'
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
with ZipFile('PCB/fabricacion/SequentialLiquidControl_gerbers.zip','w',ZIP_DEFLATED) as z:
    for p in sorted(Path('build/gerbers').iterdir()):
        if p.is_file() and 'drl_map' not in p.name:z.write(p,p.name)
PY
python3 tools/resumen_validacion.py
echo 'Archivos generados. El hardware aún no se ha medido.'

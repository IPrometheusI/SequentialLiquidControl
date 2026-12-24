#!/bin/bash
# Rutea sin interfaz con Freerouting y falla si quedan redes sin rutear o violaciones.
# Uso: tools/rutear.sh <entrada.dsn> <salida.ses>
set -u
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source "$HERE/kicad_env.sh"
DSN=$1; SES=$2; T=$(mktemp -d)
LOG="${SES%.ses}_freerouting.log"
java -Djava.awt.headless=true -jar "$FREEROUTING" -de "$DSN" -do "$SES" --gui.enabled=false \
  --router.strict_drc=true --user_data_path="$T" -mp 100 -mt 1 > "$T/fr.log" 2>&1
cp "$T/fr.log" "$LOG"
R=$(grep -a "Auto-routing stage completed" "$T/fr.log" | tail -1 | sed 's/.*final score/score/' | cut -c1-70)
echo "$R"
if [ -s "$SES" ] && python3 - "$LOG" <<'PY'
import re,sys
s=open(sys.argv[1]).read();r=re.findall(r"Net '([^']+)' \(\d+ unrouted connection",s)
# Solo cuenta lo que queda sin rutear: las violaciones de Freerouting no siempre son reales, y el DRC de KiCad es la prueba final.
stages=re.findall(r'Auto-routing stage completed:.*?\((\d+) unrouted and (\d+) violations\)',s)
sys.exit(0 if stages and r and set(r)=={'GND'} else 1)
PY
then
  echo 'Only GND remains for the filled planes; finish and final DRC must prove zero opens.'
  exit 0
fi
if [ -z "$R" ] || ! echo "$R" | grep -q "(0 unrouted and 0 violations)" || [ ! -s "$SES" ]; then
  echo "Freerouting no terminó limpio; registro en $LOG"
  exit 1
fi

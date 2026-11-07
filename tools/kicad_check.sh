#!/bin/bash
# ERC y, si ya hay PCB, DRC con paridad. Resume y sale con 1 si hay algo que bloquee.
# La serigrafía se cuenta pero no bloquea. Uso: tools/kicad_check.sh <carpeta_kicad>
set -u
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source "$HERE/kicad_env.sh"
DIR=$1
NAME=$(basename "$(ls "$DIR"/*.kicad_pro | head -1)" .kicad_pro)
OUT=$(cd "$HERE/../build/physical" && pwd)
cd "$DIR" || exit 1
"$CLI" sch erc --format json --severity-all --output "$OUT/erc.json" "$NAME.kicad_sch" >/dev/null 2>&1
[ -s "$OUT/erc.json" ] || { echo "kicad-cli no generó el informe de ERC"; exit 1; }
if [ -f "$NAME.kicad_pcb" ] && [ "${2:-}" != --erc-only ]; then
  bash "$HERE/run_drc.sh" --schematic-parity --severity-all --format json --output "$OUT/drc.json" "$NAME.kicad_pcb" >/dev/null 2>&1
  [ -s "$OUT/drc.json" ] || { echo "kicad-cli no generó el informe de DRC"; exit 1; }
fi
python3 - "$OUT" "${2:-}" <<'PY'
import collections, json, os, sys
o = sys.argv[1]
fallas = 0
ev = [v for s in json.load(open(o + "/erc.json"))["sheets"] for v in s["violations"]]
print("ERC:", len(ev))
fallas += len(ev)
for v in ev[:30]:
    print("   ", v["severity"], v["type"], "|", v["description"])
if os.path.exists(o + "/drc.json") and sys.argv[2]!='--erc-only':
    d = json.load(open(o + "/drc.json"))
    for clave in ("violations", "unconnected_items", "schematic_parity"):
        items = d.get(clave, [])
        print(f"DRC {clave}:", len(items), dict(collections.Counter(x["type"] for x in items)))
        for x in items:
            if x["type"].startswith("silk") or x["type"].startswith("text_"):
                continue
            fallas += 1
            if fallas <= 30:
                pos = [(i.get("description"), round(i["pos"]["x"], 2), round(i["pos"]["y"], 2)) for i in x["items"]]
                print("   ", x["severity"], x["type"], "|", x["description"], "|", pos)
print("RESULTADO:", "OK" if not fallas else f"{fallas} problemas")
sys.exit(1 if fallas else 0)
PY

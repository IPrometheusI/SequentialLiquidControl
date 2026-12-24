#!/bin/bash
# Native KiCad rules, with a cursor-only workaround for the macOS 10.0.1 CLI.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
source "$HERE/kicad_env.sh"
if [[ $(uname -s) == Darwin ]]; then
  LIB="$HERE/../build/entorno/kicad_headless.dylib"
  if [[ ! -f "$LIB" || "$HERE/kicad_headless.cpp" -nt "$LIB" ]]; then
    mkdir -p "$(dirname "$LIB")"
    clang++ -dynamiclib -Wl,-undefined,dynamic_lookup "$HERE/kicad_headless.cpp" -o "$LIB"
  fi
  DYLD_INSERT_LIBRARIES="$LIB" "$CLI" pcb drc "$@"
else
  "$CLI" pcb drc "$@"
fi

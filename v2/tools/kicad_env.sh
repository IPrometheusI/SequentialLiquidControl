# Prepara KiCad para correr sin interfaz. Uso: source tools/kicad_env.sh
# Con la configuración normal, kicad-cli puede abortar (código 134). Con una carpeta vacía,
# el DRC aborta y el ERC da avisos falsos. Por eso la carpeta temporal lleva solo las dos tablas.
_kicad=/Applications/KiCad/KiCad.app/Contents
export CLI="$_kicad/MacOS/kicad-cli"
export KPY="$_kicad/Frameworks/Python.framework/Versions/Current/bin/python3"
export FREEROUTING="${FREEROUTING:-$HOME/.kicad-mcp/freerouting.jar}"
export KICAD_CONFIG_HOME="$(mktemp -d)"
_ver="$("$CLI" version 2>/dev/null | cut -d. -f1,2)"
mkdir -p "$KICAD_CONFIG_HOME/$_ver"
for _tabla in sym-lib-table fp-lib-table; do
  if [ -f "$HOME/Library/Preferences/kicad/$_ver/$_tabla" ]; then
    cp "$HOME/Library/Preferences/kicad/$_ver/$_tabla" "$KICAD_CONFIG_HOME/$_ver/"
  else
    cp "$_kicad/SharedSupport/template/$_tabla" "$KICAD_CONFIG_HOME/$_ver/"
  fi
done
unset _kicad _ver _tabla

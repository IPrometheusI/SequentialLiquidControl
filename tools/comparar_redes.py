#!/usr/bin/env python3
"""Compara las redes de design.py contra el netlist exportado y, con --pcb, contra los pads de la placa.

ERC, DRC y paridad pueden dar 0 con el circuito mal conectado: cada mitad de una red partida es una
red válida. Aquí cada red del diseño debe caer en exactamente una red real, sin pines de más.

Uso: python3 tools/comparar_redes.py <netlist.net>
     $KPY tools/comparar_redes.py <netlist.net> --pcb <placa.kicad_pcb>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D  # noqa: E402
from sexp import parse  # noqa: E402


def tag(x, t):
    return [y for y in x if isinstance(y, list) and y and y[0] == t]


def corto(nombre):
    return nombre.rsplit("/", 1)[-1]


def redes_diseno():
    redes = {}
    for p in D.PIEZAS:
        for pin, red in p["pines"].items():
            redes.setdefault(red, set()).add((p["ref"], str(pin)))
    return redes


def redes_netlist(ruta):
    with open(ruta, encoding="utf8") as fh:
        d = parse(fh.read())[0]
    redes = {}
    for n in tag(tag(d, "nets")[0], "net"):
        pines = {(str(tag(x, "ref")[0][1]), str(tag(x, "pin")[0][1])) for x in tag(n, "node")}
        redes[str(tag(n, "name")[0][1])] = {q for q in pines if not q[0].startswith("#")}
    return redes


def redes_pcb(ruta):
    import pcbnew
    b = pcbnew.LoadBoard(ruta)
    redes = {}
    for fp in b.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname():
                redes.setdefault(pad.GetNetname(), set()).add((fp.GetReference(), str(pad.GetNumber())))
    return redes


def comparar(diseno, real, origen):
    errores = 0

    def error(texto):
        nonlocal errores
        errores += 1
        print(f"  ERROR [{origen}] {texto}")

    pin_a_red = {q: n for n, pines in real.items() for q in pines}
    usadas = set()
    for red, pines in sorted(diseno.items()):
        reales = {pin_a_red.get(q) for q in pines}
        for q in sorted(pines):
            if q not in pin_a_red:
                error(f"{red}: {q[0]}.{q[1]} no está en ninguna red")
        reales.discard(None)
        usadas |= reales
        if len(reales) > 1:
            error(f"{red}: red partida en {sorted(reales)}")
        for n in reales:
            sobran = real[n] - pines
            if sobran:
                error(f"{red}: {n} tiene pines de más: {sorted(sobran)}")
            if corto(n) != red and not n.startswith("unconnected-"):
                error(f"{red}: se llama {n} en el archivo")
    for n, pines in sorted(real.items()):
        if n not in usadas and len(pines) > 1:
            error(f"{n}: red que no está en el diseño, con {sorted(pines)}")
    print(f"{origen}: {len(diseno)} redes, {sum(map(len, diseno.values()))} pines, {errores} errores")
    return errores


def main():
    if len(sys.argv) not in (2, 4) or (len(sys.argv) == 4 and sys.argv[2] != "--pcb"):
        sys.exit(__doc__)
    diseno = redes_diseno()
    errores = comparar(diseno, redes_netlist(sys.argv[1]), "netlist")
    if len(sys.argv) == 4:
        errores += comparar(diseno, redes_pcb(sys.argv[3]), "pcb")
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()

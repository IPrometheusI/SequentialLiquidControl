#!/usr/bin/env python3
"""Genera la PCB con el Python de KiCad desde design.py y el netlist exportado.

Uso: $KPY tools/gen_pcb.py dsn <salida.dsn>     placa sin rutear, lista para Freerouting
     $KPY tools/gen_pcb.py finish <entrada.ses>  importa el ruteo, agrega planos de GND y rellena
"""
import json
import math
import os
import sys

import pcbnew
from pcbnew import B_Cu, B_SilkS, Edge_Cuts, F_Cu, F_SilkS

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design as D  # noqa: E402
from sexp import parse  # noqa: E402

RAIZ = os.path.dirname(HERE)
BASE = os.path.join(RAIZ, 'PCB', D.PROYECTO)
PCB, NET = BASE + '.kicad_pcb', os.path.join(RAIZ, 'build', D.PROYECTO + '.net')
FPDIR = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/'
OX, OY = 60.0, 50.0    # esquina de la placa dentro de la hoja
SILK_MIN = 0.15        # las huellas de KiCad traen 0,12 mm; los fabricantes piden al menos 0,15 mm
mm = pcbnew.FromMM

# Nombre, x, y y ancho de los logos en serigrafía (mm desde la esquina de la placa)
LOGO_SLC = (4.3, 72.0, 10.9)
LOGO_TEC = (7.6, 1.1, 34.0)
# Zonas sin vías de unión: bajo los logos, textos y leyendas de serigrafía
ZONAS_SIN_VIAS = [(6.5, 0, 43.0, 14.6), (4.0, 71.6, 15.4, 82.0), (7.3, 15.0, 14.2, 44.0), (87.85, 16.5, 92.7, 52.5), (31.8, 89.0, 43.0, 99.0),
                  (58.0, 85.8, 71.0, 96.0), (87.9, 67.0, 96.6, 76.0), (76.5, 69.4, 78.3, 86.3), (21.0, 81.2, 28.0, 83.0), (51.0, 90.4, 57.8, 91.6), (51.0, 95.6, 57.8, 97.0)]


def pt(x, y):
    return pcbnew.VECTOR2I(mm(x + OX), mm(y + OY))


def tag(x, t):
    return [y for y in x if isinstance(y, list) and y and y[0] == t]


def leer_netlist():
    with open(NET, encoding='utf8') as fh:
        d = parse(fh.read())[0]
    piezas = {}
    for c in tag(tag(d, 'components')[0], 'comp'):
        ruta = tag(c, 'sheetpath')[0]
        props = {str(tag(p, 'name')[0][1]): (str(tag(p, 'value')[0][1]) if tag(p, 'value') else '') for p in tag(c, 'property')}
        desc, hoja_datos = tag(c, 'description'), tag(c, 'datasheet')
        piezas[str(tag(c, 'ref')[0][1])] = dict(
            valor=str(tag(c, 'value')[0][1]), fp=str(tag(c, 'footprint')[0][1]),
            desc=str(desc[0][1]) if desc else '', ds=str(hoja_datos[0][1]) if hoja_datos else '',
            hoja=str(tag(ruta, 'tstamps')[0][1]), sello=str(tag(c, 'tstamps')[0][1]),
            nombre_hoja=props.get('Sheetname', ''), archivo_hoja=props.get('Sheetfile', ''), props=props)
    pines, nombres = {}, []
    for n in tag(tag(d, 'nets')[0], 'net'):
        nombre = str(tag(n, 'name')[0][1])
        nombres.append(nombre)
        for x in tag(n, 'node'):
            pines[(str(tag(x, 'ref')[0][1]), str(tag(x, 'pin')[0][1]))] = nombre
    return piezas, pines, nombres


def contorno(b):
    """Contorno con esquinas redondeadas."""
    w, h = D.PLACA
    r = D.RADIO_ESQUINA

    def linea(x1, y1, x2, y2):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pt(x1, y1))
        s.SetEnd(pt(x2, y2))
        s.SetLayer(Edge_Cuts)
        s.SetWidth(mm(0.1))
        b.Add(s)

    def arco(cx, cy, sx, sy):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(pt(cx, cy))
        s.SetStart(pt(sx, sy))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), True)
        s.SetLayer(Edge_Cuts)
        s.SetWidth(mm(0.1))
        b.Add(s)

    linea(r, 0, w - r, 0)
    linea(w, r, w, h - r)
    linea(w - r, h, r, h)
    linea(0, h - r, 0, r)
    arco(r, r, 0, r)
    arco(w - r, r, w - r, 0)
    arco(w - r, h - r, w, h - r)
    arco(r, h - r, r, h)


def logo(b, archivo, nombre, x0, y0, ancho):
    """Dibuja un logo como polígonos rellenos en F.SilkS, agrupados. Devuelve su alto."""
    with open(os.path.join(RAIZ, 'PCB', 'logo', archivo), encoding='utf8') as fh:
        data = json.load(fh)
    k = ancho / data['ancho_mm']
    grupo = pcbnew.PCB_GROUP(b)
    grupo.SetName(nombre)
    b.Add(grupo)
    for q in data['poligonos']:
        exterior, huecos = (q['exterior'], q['huecos']) if isinstance(q, dict) else (q, [])
        shape = pcbnew.PCB_SHAPE(b)
        shape.SetShape(pcbnew.SHAPE_T_POLY)
        shape.SetLayer(F_SilkS)
        shape.SetFilled(True)
        shape.SetWidth(0)
        poly = shape.GetPolyShape()
        poly.NewOutline()
        for x, y in exterior:
            poly.Append(mm(x0 + x * k + OX), mm(y0 + y * k + OY))
        for hueco in huecos:
            h = poly.NewHole()
            for x, y in hueco:
                poly.Append(mm(x0 + x * k + OX), mm(y0 + y * k + OY), -1, h)
        if huecos:
            poly.Fracture()
        b.Add(shape)
        grupo.AddItem(shape)
    return data['alto_mm'] * k


def texto(b, s, x, y, h=1.0, w=0.8, angle=0, justify=None, negrita=False, capa=F_SilkS):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s)
    t.SetPosition(pt(x, y))
    t.SetLayer(capa)
    t.SetTextSize(pcbnew.VECTOR2I(mm(w), mm(h)))
    t.SetTextThickness(mm(0.18 if negrita else 0.15))
    t.SetTextAngleDegrees(angle)
    if capa == B_SilkS:
        t.SetMirrored(True)
    if justify == 'left':
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    elif justify == 'right':
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    b.Add(t)
    return t


def serigrafia(b):
    # Logos y datos del proyecto
    logo(b, 'logo_slc.json', 'Logo SLC', *LOGO_SLC)
    alto = logo(b, 'logo_tec.json', 'Logo TEC', *LOGO_TEC)
    xc = LOGO_TEC[0] + LOGO_TEC[2] / 2
    y = LOGO_TEC[1] + alto + 1.4
    texto(b, 'Autores: ' + D.AUTORES, xc, y, 1.0, 0.72)
    texto(b, 'EL-3307 Diseño Lógico   Rev ' + D.REVISION, xc, y + 1.9, 1.0, 0.72)
    texto(b, 'Sequential Liquid Control', xc, y + 3.8, 1.0, 0.72)
    # Cara inferior, detrás de los logos, donde no hay pads: ecuaciones de la máquina de estados
    for k, ln in enumerate(D.ECUACIONES):
        texto(b, ln, 42.0, 5.0 + 2.3 * k, 1.1, 0.8, justify='left', capa=B_SilkS)
    # Función de cada pin de las borneras
    for x, y, t, j in D.BORNES:
        texto(b, t, x, y, 1.0, 0.56, justify=j)
    # Nombre de cada indicador
    for p in D.PIEZAS:
        if p['fp'] == D.FP_LED and p.get('etiqueta'):
            x, y, a = p['pcb']
            if p['ref'] in ('D3', 'D9'):       # sus referencias van junto al nombre, debajo del LED
                texto(b, p['etiqueta'], x - 1.27, y + 2.85, 1.0, 0.7)
            elif a == 180:
                texto(b, p['etiqueta'], x - 1.27, y - 2.8, 1.0, 0.7)
    texto(b, '9 V', 92.3, 5.4, 1.0, 0.8)
    texto(b, 'CUENTA', 24.5, 82.0, 1.0, 0.7)
    # Interruptores: leyenda sobre la fila superior y guía en el lado libre
    for k, s in enumerate(['NI', 'ST', 'SP', 'TS', '1', '2', '4', '8']):
        texto(b, s, D.XSW + 2.54 * k, D.YSW - 9.65, 1.0, 0.62)
    for k, ln in enumerate(('SW1, ON hacia arriba', 'NI: 3 ingredientes', 'ST: START  SP: STOP', 'TS: prueba de alarma', '1 a 8: tiempo en s')):
        texto(b, ln, 32.4, 89.9 + 1.9 * k, 1.0, 0.56, justify='left')
    # Señales que lee la ESP32, y orientación de sus zócalos
    for k, ln in enumerate(('S2 S1 S0: canal 0 a 7', 'Z1: V1 V2 V3 MX', 'V0 AL ST SP', 'Z2: L0 L1 L2 L3', 'Q0 Q1 Q2 Q3')):
        texto(b, ln, 58.2, 86.7 + 1.7 * k, 1.0, 0.56, justify='left')
    for k, ln in enumerate(('ESP32 DevKit V1', 'USB hacia abajo', 'Fila izq. externa', '25,4 mm; interna', '22,86 mm')):
        texto(b, ln, 88.1, 67.5 + 1.9 * k, 1.0, 0.56, justify='left')


def construir():
    b = pcbnew.NewBoard(PCB)
    piezas, pines, nombres = leer_netlist()
    redes = {}
    for n in nombres:
        ni = pcbnew.NETINFO_ITEM(b, n)
        b.Add(ni)
        redes[n] = ni

    tb = b.GetTitleBlock()
    tb.SetTitle(D.TITULO)
    tb.SetDate(D.FECHA)
    tb.SetRevision(D.REVISION)
    tb.SetCompany(D.COMPANIA)
    tb.SetComment(0, 'Autores: ' + D.AUTORES)

    contorno(b)
    huellas = {}
    for p in D.PIEZAS:
        ref = p['ref']
        c = piezas[ref]
        lib, nombre = c['fp'].split(':')
        libdir = os.path.join(RAIZ, 'PCB', lib + '.pretty') if lib == 'LiquidMixer' else FPDIR + lib + '.pretty'
        fp = pcbnew.FootprintLoad(libdir, nombre)
        if fp is None:
            raise RuntimeError('Falta la huella ' + c['fp'])
        fp.SetFPID(pcbnew.LIB_ID(lib, nombre))
        fp.SetReference(ref)
        fp.SetValue(c['valor'])
        fp.SetPath(pcbnew.KIID_PATH(c['hoja'] + c['sello']))
        if c['nombre_hoja']:
            fp.SetSheetname(c['nombre_hoja'])
        if c['archivo_hoja']:
            fp.SetSheetfile(c['archivo_hoja'])
        for g in list(fp.GraphicalItems()):
            if g.GetLayer() in (F_SilkS, B_SilkS) and g.GetClass() == 'PCB_SHAPE' and 0 < g.GetWidth() < mm(SILK_MIN):
                g.SetWidth(mm(SILK_MIN))
            elif g.GetClass() == 'PCB_TEXT' and g.GetText() == 'K':     # la banda ya marca el cátodo
                fp.Remove(g)
        b.Add(fp)
        fp.GetField(pcbnew.FIELD_T_DESCRIPTION).SetText(c['desc'])
        fp.GetField(pcbnew.FIELD_T_DATASHEET).SetText(c['ds'])
        for key in ('MPN', 'Manufacturer', 'Mouser', 'BOM Comments'):
            if key in c.get('props', {}):
                fp.SetField(key, c['props'][key])
                fp.GetField(key).SetVisible(False)
                fp.GetField(key).SetLayer(pcbnew.F_Fab)
        x, y, angulo = p['pcb']
        fp.SetOrientationDegrees(angulo)
        fp.SetPosition(pt(x, y))
        fp.Value().SetVisible(False)
        rotulo(fp, p)
        for pad in fp.Pads():
            red = pines.get((ref, pad.GetNumber()))
            if red:
                pad.SetNet(redes[red])
        huellas[ref] = fp

    # Clases de red: también van en el proyecto (configure_project.py)
    for name, width, via, drill in [('Power', .3, .8, .4), ('HighCurrent', .6, 1.0, .5), ('Ground', .3, .8, .4)]:
        nc = pcbnew.NETCLASS(name)
        nc.SetClearance(mm(.2))
        nc.SetTrackWidth(mm(width))
        nc.SetViaDiameter(mm(via))
        nc.SetViaDrill(mm(drill))
        b.GetNetClasses()[name] = nc
        for n, net in redes.items():
            short = n.rsplit('/', 1)[-1]
            if (name == 'HighCurrent' and short in D.HIGH_CURRENT) or (name == 'Power' and short in D.POWER_LOGIC) or (name == 'Ground' and short == 'GND'):
                net.SetNetClass(nc)
    # Retorno de las cargas, fijo: Freerouting no lo mueve
    for x1, y1, x2, y2 in D.PRE_RUTEO:
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pt(x1, y1))
        t.SetEnd(pt(x2, y2))
        t.SetLayer(B_Cu)
        t.SetWidth(mm(D.ANCHO_RETORNO))
        t.SetNet(redes['GND'])
        t.SetLocked(True)
        b.Add(t)
    # Redes de señal trazadas a mano
    for nombre, capa, puntos in D.PRE_SENAL:
        red = next(n for k, n in redes.items() if k.rsplit('/', 1)[-1] == nombre)
        for (x1, y1), (x2, y2) in zip(puntos, puntos[1:]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(pt(x1, y1))
            t.SetEnd(pt(x2, y2))
            t.SetLayer(F_Cu if capa == 'F.Cu' else B_Cu)
            t.SetWidth(mm(0.25))
            t.SetNet(red)
            t.SetLocked(True)
            b.Add(t)
    # Zona sin pistas ni vías bajo la cabeza del tornillo; el plano de GND sí puede llegar
    capas = pcbnew.LSET()
    capas.AddLayer(F_Cu)
    capas.AddLayer(B_Cu)
    for p in D.PIEZAS:
        if p['ref'].startswith('H'):
            x, y, _ = p['pcb']
            r = D.RADIO_LIBRE_AGUJERO / math.cos(math.pi / 16)     # el polígono de 16 lados contiene al círculo
            z = pcbnew.ZONE(b)
            z.SetIsRuleArea(True)
            z.SetZoneName('libre_' + p['ref'])
            z.SetLayerSet(capas)
            z.SetDoNotAllowTracks(True)
            z.SetDoNotAllowVias(True)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            z.SetDoNotAllowZoneFills(False)
            o = z.Outline()
            o.NewOutline()
            for k in range(16):
                a = 2 * math.pi * (k + .5) / 16
                o.Append(mm(x + OX + r * math.cos(a)), mm(y + OY + r * math.sin(a)))
            b.Add(z)
    serigrafia(b)
    b.BuildConnectivity()
    return b, redes


def rotulo(fp, p):
    """Referencia de cada pieza en un sitio legible; los CI la llevan al centro del cuerpo."""
    ref = fp.Reference()
    ref.SetTextSize(pcbnew.VECTOR2I(mm(0.72), mm(1.0)))
    ref.SetTextThickness(mm(0.15))
    ref.SetKeepUpright(False)
    x, y, a = p['pcb']
    r = p['ref']
    if r.startswith('H'):
        ref.SetVisible(False)
        return
    if p['fp'].startswith('Package_DIP'):
        ref.SetTextAngleDegrees(0)
        ref.SetPosition(pt(*(D.ROTULOS[r][:2] if r in D.ROTULOS else (x + 0.15, y - 3.25))))
        val = fp.Value()
        val.SetVisible(True)
        val.SetLayer(F_SilkS)
        val.SetTextSize(pcbnew.VECTOR2I(mm(0.7), mm(1.0)))
        val.SetTextThickness(mm(0.15))
        val.SetTextAngleDegrees(90)
        val.SetKeepUpright(False)
        n = len(fp.Pads())
        largo = 2.54 * (n // 2 - 1)
        val.SetPosition(pt(x + 3.81 if a == 0 else x - 3.81, y + largo / 2 if a == 0 else y - largo / 2))
        return
    pos = D.ROTULOS.get(r)
    if pos is None:
        ref.SetVisible(False)     # filtros de los sensores, C15 a C18: no hay sitio junto a U5
        return
    ref.SetTextAngleDegrees(pos[2] if len(pos) > 2 else 0)
    ref.SetPosition(pt(pos[0], pos[1]))


def planos(b, red_gnd):
    w, h = D.PLACA
    m = 0.4
    r = D.RADIO_ESQUINA - m
    for capa in (F_Cu, B_Cu):
        z = pcbnew.ZONE(b)
        z.SetLayer(capa)
        z.SetNet(red_gnd)
        z.SetLocalClearance(mm(0.3))
        z.SetMinThickness(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.5))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
        o = z.Outline()
        o.NewOutline()
        # Contorno de la zona que sigue las esquinas redondeadas
        pts = []
        for cx, cy, a0 in ((w - m - r, m + r, -90), (w - m - r, h - m - r, 0), (m + r, h - m - r, 90), (m + r, m + r, 180)):
            for k in range(7):
                a = math.radians(a0 + 15 * k)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        for x, y in pts:
            o.Append(mm(x + OX), mm(y + OY))
        z.SetAssignedPriority(0)
        b.Add(z)


def stitching(b, red):
    """Vías de unión entre planos, solo donde conecten con GND real y con un disco libre en ambas caras.

    Una vía se coloca si al menos una de sus dos islas ya está viva (tiene pista o vía de GND);
    así no quedan pares de islas flotantes.
    """
    gnd = red.GetNetCode()
    zonas = {(B_Cu if z.IsOnLayer(B_Cu) else F_Cu): z for z in b.Zones() if not z.GetIsRuleArea()}
    polys = {capa: z.GetFilledPolysList(capa) for capa, z in zonas.items()}

    def isla(capa, p):
        for i in range(polys[capa].OutlineCount()):
            if polys[capa].Contains(p, i):
                return i
        return None

    vivas = {capa: set() for capa in polys}
    for t in b.GetTracks():
        if t.GetNetCode() != gnd:
            continue
        if t.GetClass() == 'PCB_VIA':
            for capa in polys:
                i = isla(capa, t.GetPosition())
                if i is not None:
                    vivas[capa].add(i)
        else:
            for p in (t.GetStart(), t.GetEnd()):
                i = isla(t.GetLayer(), p)
                if i is not None:
                    vivas[t.GetLayer()].add(i)
    pads = [p for f in b.GetFootprints() for p in f.Pads()]
    candidatas = []
    for x in range(4, int(D.PLACA[0]) - 2, 6):
        for y in range(4, int(D.PLACA[1]) - 2, 6):
            p = pt(x, y)
            if any(x1 <= x <= x2 and y1 <= y <= y2 for x1, y1, x2, y2 in ZONAS_SIN_VIAS):
                continue
            if any((p - q.GetPosition()).EuclideanNorm() < mm(2.0) for q in pads):
                continue
            aro = [p] + [pt(x + .75 * math.cos(a * math.pi / 4), y + .75 * math.sin(a * math.pi / 4)) for a in range(8)]
            if all(z.HitTestFilledArea(capa, q) for capa, z in zonas.items() for q in aro):
                candidatas.append((x, y, isla(F_Cu, p), isla(B_Cu, p)))
    puestas = []
    cambio = True
    while cambio:
        cambio = False
        for c in candidatas:
            if c not in puestas and (c[2] in vivas[F_Cu] or c[3] in vivas[B_Cu]):
                puestas.append(c)
                vivas[F_Cu].add(c[2])
                vivas[B_Cu].add(c[3])
                cambio = True
    for x, y, _, _ in puestas:
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pt(x, y))
        v.SetWidth(mm(.8))
        v.SetDrill(mm(.4))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(F_Cu, B_Cu)
        v.SetNet(red)
        b.Add(v)
    for z in zonas.values():
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    print('Vías de unión de GND:', len(puestas), 'de', len(candidatas), 'candidatas')


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    modo, ruta = sys.argv[1:]
    if modo == 'dsn':
        b, _ = construir()
        pcbnew.SaveBoard(PCB, b)
        pcbnew.SaveBoard(ruta.rsplit('.', 1)[0] + '_pre.kicad_pcb', b)
        if not pcbnew.ExportSpecctraDSN(b, ruta):
            sys.exit('No se pudo exportar el DSN')
        print('DSN listo')
    elif modo == 'finish':
        b, redes = construir()
        if not pcbnew.ImportSpecctraSES(b, ruta):
            sys.exit('No se pudo importar el SES')
        b.BuildConnectivity()
        planos(b, redes['GND'])
        pcbnew.SaveBoard(PCB, b)
        # Hay que recargar: en una placa de NewBoard el relleno ignora los agujeros sin metalizar
        b = pcbnew.LoadBoard(PCB)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        stitching(b, b.FindNet('GND'))
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.BuildConnectivity()
        pcbnew.SaveBoard(PCB, b)
        sueltas = b.GetConnectivity().GetUnconnectedCount(False)
        print('Pistas y vías:', len(b.GetTracks()), 'sin conectar:', sueltas)
        if sueltas:
            sys.exit(1)
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    _pro = BASE + '.kicad_pro'
    _saved = open(_pro, 'rb').read() if os.path.exists(_pro) else None
    try:
        main()
    finally:
        if _saved is not None:
            open(_pro, 'wb').write(_saved)

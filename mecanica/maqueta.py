"""Maqueta de Sequential Liquid Control en Fusion.

Se ejecuta dentro de Fusion. Cada pieza es un componente con bocetos acotados por
parámetros de usuario, así que las medidas se ajustan en Modificar > Parámetros.
Las posiciones del ensamble y de los rótulos se calculan al generar: si cambia una
medida exterior, conviene editar PARAMETROS aquí y volver a generar.

Medidas en mm. Las de la bomba, el sensor y el motor son las que publica
CRCibernética; las de la PCB salen de kicad/SequentialLiquidControl.kicad_pcb.
"""
import math
import os

import adsk.core
import adsk.fusion

P3 = adsk.core.Point3D.create
OP = adsk.fusion.FeatureOperations
NUEVO, UNIR, CORTAR = (OP.NewBodyFeatureOperation, OP.JoinFeatureOperation,
                       OP.CutFeatureOperation)

PARAMETROS = [
    # nombre, valor, unidad, descripción
    ('pared', 3, 'mm', 'Pared de los recipientes; el sensor M12 admite hasta 4 mm'),
    ('holgura', 0.4, 'mm', 'Holgura de encaje entre piezas impresas'),
    ('radio_ext', 5, 'mm', 'Empalme de las esquinas de los recipientes'),
    ('d_m3_paso', 3.4, 'mm', 'Agujero pasante M3'),
    ('d_inserto', 4, 'mm', 'Agujero del inserto ruthex RX-M3x5.7'),
    ('h_inserto', 7, 'mm', 'Profundidad del agujero del inserto'),
    ('d_poste', 7.6, 'mm', 'Diámetro de los postes con inserto: pared de 1,8 mm'),
    ('d_inserto_25', 3.2, 'mm', 'Agujero del inserto Ktehloy M2.5x4'),
    ('d_manguera', 10, 'mm', 'Paso para manguera cristal de 1/4 (9,5 mm exterior)'),
    ('d_cable', 5, 'mm', 'Paso para el cable de la bomba'),
    # Bomba COM-CB0833
    ('bomba_l', 42.6, 'mm', 'Largo de la bomba'),
    ('bomba_d', 23.9, 'mm', 'Alto de la bomba sin boquilla'),
    ('bomba_boq', 4.6, 'mm', 'Del frente de la bomba al centro de la boquilla'),
    ('bomba_libre', 18, 'mm', 'De la pared al frente de la bomba, con la toma incluida'),
    # Tanque de mezcla
    ('tq_x', 124, 'mm', 'Ancho interior del tanque; con menos, los flotadores L1 y L2 se rozan'),
    ('tq_y', 90, 'mm', 'Fondo interior del tanque'),
    ('tq_h', 118, 'mm', 'Alto exterior del tanque'),
    ('pozo_x', 66, 'mm', 'Ancho del pozo de la bomba de vaciado'),
    ('pozo_z', 8, 'mm', 'Altura del piso del pozo'),
    ('nido_z', 3, 'mm', 'Altura del fondo del nido de la bomba'),
    ('piso_z', 24, 'mm', 'Altura del piso principal, junto al pozo'),
    ('d_sensor', 12.5, 'mm', 'Agujero para la rosca M12 del sensor'),
    ('sensor_y', 14, 'mm', 'De la pared interior al eje del sensor'),
    ('nivel_0', 21, 'mm', 'Eje de L0, tanque vacío'),
    ('nivel_1', 46, 'mm', 'Eje de L1'),
    ('nivel_2', 66, 'mm', 'Eje de L2'),
    ('nivel_3', 86, 'mm', 'Eje de L3'),
    # Motor ROB-CB0244 y agitador
    ('motor_x', 43, 'mm', 'Eje del motor en el tanque, X'),
    ('motor_y', 48, 'mm', 'Eje del motor en el tanque, Y'),
    ('motor_a', 20, 'mm', 'Ancho del motor'),
    ('motor_b', 15, 'mm', 'Grueso del motor'),
    ('motor_h', 27.5, 'mm', 'Largo del cuerpo del motor'),
    ('eje_d', 1.95, 'mm', 'Agujero para el eje de 2 mm, a presión'),
    ('agit_d', 6, 'mm', 'Diámetro de la varilla del agitador'),
    ('agit_l', 80, 'mm', 'Largo del agitador'),
    ('pala_r', 7, 'mm', 'Alcance de cada pala desde el eje'),
    ('guia_l', 48, 'mm', 'Largo del tubo guía del agitador'),
    # Depósitos
    ('dep_x', 62, 'mm', 'Ancho exterior del depósito'),
    ('dep_y', 90, 'mm', 'Fondo exterior del depósito'),
    ('dep_h', 103, 'mm', 'Alto exterior del depósito; menor que la salida de las mangueras'),
    ('prod_x', 121, 'mm', 'Ancho exterior del recipiente de producto'),
    ('prod_y', 89, 'mm', 'Fondo exterior del recipiente de producto'),
    ('prod_h', 112, 'mm', 'Alto exterior del recipiente de producto'),
    # Bases
    ('base_e', 3, 'mm', 'Piso de las bases'),
    ('borde_h', 12, 'mm', 'Borde antiderrame'),
    ('hum_x', 200, 'mm', 'Ancho de la base húmeda'),
    ('sec_x', 135, 'mm', 'Ancho de la base de la consola'),
    ('base_y', 210, 'mm', 'Fondo de las dos bases'),
    # Consola
    ('ang', 15, 'deg', 'Inclinación de la consola'),
    ('cj_p', 2.4, 'mm', 'Pared de la caja'),
    ('pcb_x', 99.9, 'mm', 'Ancho de la PCB'),
    ('pcb_y', 100, 'mm', 'Alto de la PCB'),
    ('canal', 12, 'mm', 'Canal de cables a cada lado de la PCB'),
    ('cj_sep', 5, 'mm', 'Separación entre el piso de la caja y la PCB'),
    ('pcb_e', 1.6, 'mm', 'Espesor de la PCB'),
    ('cj_libre', 16, 'mm', 'Altura libre sobre la PCB; la ESP32 en su zócalo llega a 14,2'),
    ('cj_tras', 2.5, 'mm', 'Holgura detrás de la PCB'),
    ('oled_a', 27.8, 'mm', 'Ancho del hueco del OLED: medir el módulo'),
    ('oled_e', 2.8, 'mm', 'Espesor del OLED, vidrio y placa: medir el módulo'),
]
ENV = {n: float(v) for n, v, _, _ in PARAMETROS}
ENV.update(cos=lambda a: math.cos(math.radians(a)), sin=lambda a: math.sin(math.radians(a)),
           tan=lambda a: math.tan(math.radians(a)))


class Exp(str):
    """Expresión para Fusion que ya trae su valor en mm."""

    def __new__(cls, texto, valor):
        o = str.__new__(cls, texto)
        o.valor = valor
        return o


def ev(e):
    """Valor en mm de un número o de una expresión con parámetros."""
    if isinstance(e, Exp):
        return e.valor
    return float(eval(e, {'__builtins__': {}}, ENV)) if isinstance(e, str) else float(e)


def tx(e):
    return e if isinstance(e, str) else f'{e:.6f} mm'


def vi(e):
    return adsk.core.ValueInput.createByString(tx(e))


def matriz(x=0, y=0, z=0, giro_x=0, giro_z=0, giro_y=0):
    m = adsk.core.Matrix3D.create()
    for ang, eje in ((giro_x, (1, 0, 0)), (giro_y, (0, 1, 0)), (giro_z, (0, 0, 1))):
        if ang:
            r = adsk.core.Matrix3D.create()
            r.setToRotation(math.radians(ang), adsk.core.Vector3D.create(*eje), P3(0, 0, 0))
            m.transformBy(r)
    t = adsk.core.Matrix3D.create()
    t.translation = adsk.core.Vector3D.create(x / 10, y / 10, z / 10)
    m.transformBy(t)
    return m


class Pieza:
    """Componente con atajos: contornos acotados, extrusiones y empalmes."""

    def __init__(self, padre, nombre, m=None):
        self.occ = padre.occurrences.addNewComponent(m or matriz())
        self.c = self.occ.component
        self.c.name = nombre
        self.planos = {'XY': self.c.xYConstructionPlane, 'XZ': self.c.xZConstructionPlane,
                       'YZ': self.c.yZConstructionPlane}

    # --- bocetos -----------------------------------------------------------
    def _boceto(self, plano, nombre):
        sk = self.c.sketches.add(self.planos[plano])
        sk.name = nombre
        sk.isVisible = False
        mm = {'XY': lambda u, v: P3(u, v, 0), 'XZ': lambda u, v: P3(u, 0, v),
              'YZ': lambda u, v: P3(0, u, v)}[plano]
        eje_u = sk.modelToSketchSpace(mm(1, 0))
        return sk, (lambda u, v: sk.modelToSketchSpace(mm(u / 10, v / 10))), abs(eje_u.x) > .5

    def _acotar(self, sk, punto, u, v, u_horizontal, vistos):
        """Acota el punto desde el origen. Las cotas repetidas se alinean con la primera."""
        H = adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation
        V = adsk.fusion.DimensionOrientations.VerticalDimensionOrientation
        gc = sk.geometricConstraints
        for e, horizontal in ((u, u_horizontal), (v, not u_horizontal)):
            val = ev(e)
            alinear = gc.addVerticalPoints if horizontal else gc.addHorizontalPoints
            clave = (horizontal, round(val, 6))
            if abs(val) < 1e-9:
                alinear(punto, sk.originPoint)
            elif clave in vistos:
                alinear(punto, vistos[clave])
            else:
                d = sk.sketchDimensions.addDistanceDimension(
                    sk.originPoint, punto, H if horizontal else V, P3(0, 0, 0), True)
                d.parameter.expression = tx(e) if val > 0 else (
                    f'-({e})' if isinstance(e, str) else tx(-e))
                vistos[clave] = punto

    def contorno(self, plano, nombre, *poligonos):
        """Uno o varios polígonos cerrados, dados como listas de puntos (u, v)."""
        sk, pt, uh = self._boceto(plano, nombre)
        vistos = {}
        for pts in poligonos:
            L = sk.sketchCurves.sketchLines
            q = [pt(ev(u), ev(v)) for u, v in pts]
            lineas = [L.addByTwoPoints(q[0], q[1])]
            for p in q[2:]:
                lineas.append(L.addByTwoPoints(lineas[-1].endSketchPoint, p))
            L.addByTwoPoints(lineas[-1].endSketchPoint, lineas[0].startSketchPoint)
            vert = [lineas[0].startSketchPoint] + [l.endSketchPoint for l in lineas]
            for p, (u, v) in zip(vert, pts):
                self._acotar(sk, p, u, v, uh, vistos)
        return sk

    def rect(self, plano, nombre, *rects):
        """Rectángulos (u0, v0, u1, v1)."""
        return self.contorno(plano, nombre, *[
            [(a, b), (c, b), (c, d), (a, d)] for a, b, c, d in rects])

    def circ(self, plano, nombre, *circulos):
        """Círculos (u, v, diámetro)."""
        sk, pt, uh = self._boceto(plano, nombre)
        vistos = {}
        for u, v, d in circulos:
            c = sk.sketchCurves.sketchCircles.addByCenterRadius(pt(ev(u), ev(v)), ev(d) / 20)
            self._acotar(sk, c.centerSketchPoint, u, v, uh, vistos)
            o, r = c.centerSketchPoint.geometry, c.radius * 1.5
            sk.sketchDimensions.addDiameterDimension(
                c, P3(o.x + r, o.y + r, 0), True).parameter.expression = tx(d)
        return sk

    # --- operaciones -------------------------------------------------------
    def ext(self, sk, a, b, op=UNIR, cuerpo=None, nombre=None, perfiles=None):
        """Extruye de la cota a hasta la b, medidas sobre la normal positiva del plano."""
        ps = adsk.core.ObjectCollection.create()
        for p in (perfiles or sk.profiles):
            ps.add(p)
        assert ps.count, f'{self.c.name}/{sk.name}: sin perfiles'
        fe = self.c.features.extrudeFeatures
        i = fe.createInput(ps, op)
        i.startExtent = adsk.fusion.OffsetStartDefinition.create(vi(a))
        i.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(
            vi(f'({tx(b)}) - ({tx(a)})')), adsk.fusion.ExtentDirections.PositiveExtentDirection)
        if op != NUEVO:
            i.participantBodies = [cuerpo or self.c.bRepBodies.item(0)]
        f = fe.add(i)
        f.name = nombre or sk.name
        if op == NUEVO:
            f.bodies.item(0).name = nombre or self.c.name
        return f

    def caja(self, nombre, x0, y0, z0, x1, y1, z1, op=UNIR, cuerpo=None):
        return self.ext(self.rect('XY', nombre, (x0, y0, x1, y1)), z0, z1, op, cuerpo)

    def cil(self, nombre, circulos, z0, z1, op=UNIR, cuerpo=None, plano='XY'):
        return self.ext(self.circ(plano, nombre, *circulos), z0, z1, op, cuerpo)

    def empalme(self, radio, puntos, nombre='Empalme', cuerpo=None):
        """Empalma las aristas verticales que pasan por los puntos (x, y) dados."""
        b = cuerpo or self.c.bRepBodies.item(0)
        sel = adsk.core.ObjectCollection.create()
        for x, y in puntos:
            for e in b.edges:
                g = e.geometry
                if not isinstance(g, adsk.core.Line3D):
                    continue
                s, t = g.startPoint, g.endPoint
                if (math.hypot(s.x - t.x, s.y - t.y) < 1e-6 and
                        math.hypot(s.x - ev(x) / 10, s.y - ev(y) / 10) < 1e-4):
                    sel.add(e)
        assert sel.count >= len(puntos), f'{self.c.name}/{nombre}: faltan aristas'
        i = self.c.features.filletFeatures.createInput()
        i.edgeSetInputs.addConstantRadiusEdgeSet(sel, vi(radio), False)
        f = self.c.features.filletFeatures.add(i)
        f.name = nombre
        return f

    def texto(self, plano, nombre, cadena, u0, v0, u1, v1, alto, a, b, op=CORTAR, espejo=False,
              negrita=True):
        """Texto centrado en el rectángulo dado, extruido de a hasta b."""
        sk, pt, _ = self._boceto(plano, nombre)
        i = sk.sketchTexts.createInput2(cadena, alto / 10)
        A = adsk.core.HorizontalAlignments.CenterHorizontalAlignment
        B = adsk.core.VerticalAlignments.MiddleVerticalAlignment
        i.setAsMultiLine(pt(u0, v0), pt(u1, v1), A, B, 0)
        i.fontName = 'Arial'
        if negrita:
            i.textStyle = adsk.fusion.TextStyles.TextStyleBold
        i.isVerticalFlip = espejo
        t = sk.sketchTexts.add(i)
        return self.ext(sk, a, b, op, perfiles=[t])

    def pintar(self, app_, opacidad=1.0):
        for b in self.c.bRepBodies:
            if app_:
                b.appearance = app_
            b.opacity = opacidad


# ---------------------------------------------------------------------------
# Piezas impresas. Cada una con su origen en la esquina o el eje que se indica.
# ---------------------------------------------------------------------------

def tanque(raiz, m):
    """Origen: esquina exterior frontal izquierda, sobre el piso de la base."""
    t = Pieza(raiz, 'Tanque de mezcla', m)
    X, Y = '2*pared + tq_x', '2*pared + tq_y'
    t.caja('Cuerpo', 0, 0, 0, X, Y, 'tq_h', NUEVO)
    t.empalme('radio_ext', [(0, 0), (X, 0), (X, Y), (0, Y)], 'Esquinas')
    xi, xd = 'pared', 'pared + tq_x'
    xp = 'pared + tq_x - pozo_x'
    # El piso principal cae 3 mm hacia el pozo, donde están la bomba de vaciado y L0.
    t.ext(t.contorno('XZ', 'Interior', [
        (xi, 'tq_h + 1'), (xi, 'piso_z + 3'), (xp, 'piso_z'), (xp, 'pozo_z'),
        (xd, 'pozo_z'), (xd, 'tq_h + 1')]), 'pared', 'pared + tq_y', CORTAR)
    t.caja('Nido de la bomba', 'pared + tq_x - bomba_libre - bomba_l - 0.7',
           'pared + tq_y/2 - 12.7', 'nido_z', 'pared + tq_x - bomba_libre + 0.7',
           'pared + tq_y/2 + 12.7', 'pozo_z + 1', CORTAR)
    ya, yb = 'pared + sensor_y', 'pared + tq_y - sensor_y'
    t.cil('Sensores L0 y L1', [(ya, 'nivel_0', 'd_sensor'), (yb, 'nivel_1', 'd_sensor')],
          'pared + tq_x - 1', '2*pared + tq_x + 1', CORTAR, plano='YZ')
    t.cil('Sensores L3 y L2', [(ya, 'nivel_3', 'd_sensor'), (yb, 'nivel_2', 'd_sensor')],
          -1, 'pared + 1', CORTAR, plano='YZ')
    marcas = [(50, f'nivel_{n} - 0.5', 70, f'nivel_{n} + 0.5') for n in (1, 2, 3)]
    t.ext(t.rect('XZ', 'Marcas de nivel', *marcas), -1, 0.6, CORTAR)
    for n in (1, 2, 3):
        z = ev(f'nivel_{n}')
        t.texto('XZ', f'Rótulo L{n}', f'L{n}', 71, z - 5, 85, z + 5, 7, -1, 0.6, espejo=True)
    return t


def tapa_tanque(raiz, m):
    """Origen: esquina exterior frontal izquierda, z = 0 en el borde del tanque."""
    t = Pieza(raiz, 'Tapa del tanque', m)
    X, Y = '2*pared + tq_x', '2*pared + tq_y'
    t.caja('Placa', 0, 0, 0, X, Y, 3, NUEVO)
    t.empalme('radio_ext', [(0, 0), (X, 0)], 'Esquinas')
    # Canaleta trasera con dos carriles, sensores adelante y cargas atrás. Sigue 34 mm más allá de
    # la tapa y descarga en la bajante de la base. Todo abre hacia arriba para tender los cables.
    c0, c1 = -8, f'{X} + 34.5'
    t.ext(t.contorno('YZ', 'Canaleta', [
        (f'{Y} - 1', 0), (f'{Y} + 0.5', 0), (f'{Y} + 0.5', -13.5), (f'{Y} + 15.5', -13.5),
        (f'{Y} + 15.5', 3), (f'{Y} + 13.9', 3), (f'{Y} + 13.9', -11.9), (f'{Y} + 7.5', -11.9),
        (f'{Y} + 7.5', 3), (f'{Y} + 6.3', 3), (f'{Y} + 6.3', -11.9), (f'{Y} + 2.1', -11.9),
        (f'{Y} + 2.1', 3), (f'{Y} - 1', 3)]), 3, f'{X} - 3', UNIR)
    perfil = [(f'{Y} + 0.5', -13.5), (f'{Y} + 15.5', -13.5), (f'{Y} + 15.5', 3), (f'{Y} + 13.9', 3),
              (f'{Y} + 13.9', -11.9), (f'{Y} + 7.5', -11.9), (f'{Y} + 7.5', 3), (f'{Y} + 6.3', 3),
              (f'{Y} + 6.3', -11.9), (f'{Y} + 2.1', -11.9), (f'{Y} + 2.1', 3), (f'{Y} + 0.5', 3)]
    t.ext(t.contorno('YZ', 'Canaleta hacia L2 y L3', perfil), c0, 4)
    t.ext(t.contorno('YZ', 'Canaleta hacia la bajante', perfil), f'{X} - 4', c1)
    # Canaleta izquierda: recoge los cables de L2 y L3.
    t.ext(t.contorno('XZ', 'Canaleta izquierda', [
        (1, 0), (-0.5, 0), (-0.5, -13.5), (-8, -13.5), (-8, 3), (-6.4, 3), (-6.4, -11.9),
        (-2.1, -11.9), (-2.1, 3), (1, 3)]), 8, f'{Y} + 0.6')
    t.caja('Unión de las canaletas', -6.4, f'{Y} - 1', -11.9, -2.1, f'{Y} + 2.2', 4, CORTAR)
    ym = 'pared + sensor_y', 'pared + tq_y - sensor_y'
    t.ext(t.rect('XY', 'Entradas de L3 y L2', *[(-9, f'{y} - 3', -6, f'{y} + 5') for y in ym]),
          -9, 4, CORTAR)
    t.ext(t.rect('XY', 'Entradas de las bombas 1, 2 y 3', *[
        (x + DEP_CABLE - TQ[0] - 3, f'{Y} + 13.5', x + DEP_CABLE - TQ[0] + 3, f'{Y} + 16')
        for x, _ in DEP]), -11.9, 4, CORTAR)
    t.caja('Caída a la bajante', BAJ[0] + 0.8 - TQ[0], f'{Y} + 2.1', -14, 170, f'{Y} + 13.9', 4, CORTAR)
    h = '(pared + holgura)'
    t.caja('Pestaña', h, h, -4, f'{X} - {h}', f'{Y} - {h}', 0)
    t.caja('Vaciado de la pestaña', f'{h} + 2', f'{h} + 2', -5, f'{X} - {h} - 2', f'{Y} - {h} - 2',
           0, CORTAR)
    llenado = [(22, 60), (64, 60), (82, 60)]
    t.cil('Guías de manguera', [(x, y, 'd_manguera + 4') for x, y in llenado], -8, 0)
    t.cil('Tubo guía del agitador', [('motor_x', 'motor_y', 12)], '-guia_l', 0)
    t.cil('Bases de los tornillos del motor',
          [('motor_x', 'motor_y - 14.2', 'd_poste'), ('motor_x', 'motor_y + 14.2', 'd_poste')], -6, 0)
    t.cil('Paso de mangueras', [(x, y, 'd_manguera') for x, y in llenado], -9, 4, CORTAR)
    xb = 'pared + tq_x - bomba_libre - bomba_boq'
    t.cil('Salida de la bomba de vaciado', [(xb, 'pared + tq_y/2', 'd_manguera')], -5, 4, CORTAR)
    t.cil('Cable de la bomba de vaciado', [(xb, 'pared + tq_y/2 + 6.5', 'd_cable')], -5, 4, CORTAR)
    t.cil('Holgura del agitador', [('motor_x', 'motor_y', 'agit_d + 2')], '-guia_l + 8', 4, CORTAR)
    t.cil('Buje del agitador', [('motor_x', 'motor_y', 'agit_d + holgura')], '-guia_l - 1',
          '-guia_l + 9', CORTAR)
    t.cil('Insertos del motor',
          [('motor_x', 'motor_y - 14.2', 'd_inserto'), ('motor_x', 'motor_y + 14.2', 'd_inserto')],
          '3 - h_inserto', 4, CORTAR)
    # Surcos del motor y de la bomba de vaciado hasta el carril de cargas.
    t.ext(t.rect('XY', 'Surcos de cables', ('motor_x + 6.4', 'motor_y + 5', 'motor_x + 10.4', f'{Y} + 2.2'),
                 (f'{xb} - 2', 'pared + tq_y/2 + 6.5', f'{xb} + 2', f'{Y} + 2.2')), 1.5, 4, CORTAR)
    t.ext(t.rect('XY', 'Cruces del carril', ('motor_x + 5.9', f'{Y} + 6', 'motor_x + 10.9', f'{Y} + 7.8'),
                 (f'{xb} - 2.5', f'{Y} + 6', f'{xb} + 2.5', f'{Y} + 7.8')), -4, 4, CORTAR)
    return t


def capuchon(raiz, m):
    """Origen: eje del motor, sobre la tapa del tanque."""
    t = Pieza(raiz, 'Capuchón del motor', m)
    a, b = 'motor_a/2 + 0.3', 'motor_b/2 + 0.3'
    t.caja('Cuerpo', f'-({a} + 2.4)', f'-({b} + 2.4)', 0, f'{a} + 2.4', f'{b} + 2.4',
           'motor_h + 6.4', NUEVO)
    t.caja('Orejas', -6, -18.2, 0, 6, 18.2, 4)
    t.caja('Alojamiento del motor', f'-({a})', f'-({b})', -1, a, b, 'motor_h + 4', CORTAR)
    # Los hilos bajan por una esquina y salen a ras de la tapa, en línea con su surco.
    t.caja('Bajada de los hilos', 'motor_a/2 - 3.6', 'motor_b/2 - 1', -1, a, f'{b} + 1.2', 'motor_h + 4', CORTAR)
    t.caja('Salida de los hilos', 'motor_a/2 - 3.6', 'motor_b/2 - 1', -1, a, f'{b} + 3', 2.5, CORTAR)
    t.cil('Tornillos', [(0, -14.2, 'd_m3_paso'), (0, 14.2, 'd_m3_paso')], -1, 5, CORTAR)
    return t


def agitador(raiz, m):
    """Origen: eje, en el extremo inferior de las palas."""
    t = Pieza(raiz, 'Agitador', m)
    t.cil('Varilla', [(0, 0, 'agit_d')], 0, 'agit_l', NUEVO)
    f = t.ext(t.contorno('YZ', 'Pala a 45°', [(-4.5, 0), (-2.5, 0), (4.5, 7), (2.5, 7)]),
              1, 'pala_r')
    ents = adsk.core.ObjectCollection.create()
    ents.add(f)
    cp = t.c.features.circularPatternFeatures
    i = cp.createInput(ents, t.c.zConstructionAxis)
    i.quantity = adsk.core.ValueInput.createByReal(4)
    cp.add(i).name = 'Cuatro palas'
    t.cil('Eje del motor', [(0, 0, 'eje_d')], 'agit_l - 9', 'agit_l + 1', CORTAR)
    return t


def deposito(raiz, m):
    """Origen: esquina exterior frontal izquierda."""
    t = Pieza(raiz, 'Depósito de ingrediente', m)
    t.caja('Cuerpo', 0, 0, 0, 'dep_x', 'dep_y', 'dep_h', NUEVO)
    t.empalme('radio_ext', [(0, 0), ('dep_x', 0), ('dep_x', 'dep_y'), (0, 'dep_y')], 'Esquinas')
    t.caja('Interior', 'pared', 'pared', 'pared', 'dep_x - pared', 'dep_y - pared', 'dep_h + 1', CORTAR)
    c, y0 = 'dep_x/2', 'pared + bomba_libre'
    t.ext(t.rect('XY', 'Guías de la bomba',
                 (f'{c} - 14.7', f'{y0} + 6', f'{c} - 12.7', f'{y0} + 34'),
                 (f'{c} + 12.7', f'{y0} + 6', f'{c} + 14.7', f'{y0} + 34'),
                 (f'{c} - 11', f'{y0} + bomba_l + 0.7', f'{c} - 6', f'{y0} + bomba_l + 2.7'),
                 (f'{c} + 6', f'{y0} + bomba_l + 0.7', f'{c} + 11', f'{y0} + bomba_l + 2.7')),
          'pared - 0.5', 'pared + 5')
    return t


def tapa_deposito(raiz, m, n):
    """Origen: esquina exterior frontal izquierda, z = 0 en el borde del depósito."""
    t = Pieza(raiz, f'Tapa del depósito {n}', m)
    t.caja('Placa', 0, 0, 0, 'dep_x', 'dep_y', 3, NUEVO)
    t.empalme('radio_ext', [(0, 0), ('dep_x', 0), ('dep_x', 'dep_y'), (0, 'dep_y')], 'Esquinas')
    h = '(pared + holgura)'
    t.caja('Pestaña', h, h, -4, f'dep_x - {h}', f'dep_y - {h}', 0)
    t.caja('Vaciado de la pestaña', f'{h} + 2', f'{h} + 2', -5, f'dep_x - {h} - 2', f'dep_y - {h} - 2',
           0, CORTAR)
    yb = 'pared + bomba_libre + bomba_boq'
    t.cil('Manguera, cable y llenado', [('dep_x/2', yb, 'd_manguera'), (DEP_CABLE, 8.5, 'd_cable'),
                                        ('dep_x/2', 62, 32)], -5, 4, CORTAR)
    t.caja('Surco del cable', DEP_CABLE - 2, -1, 1.5, DEP_CABLE + 2, 8.5, 4, CORTAR)
    t.texto('XY', 'Número', str(n), 6, 14, 22, 34, 13, 2.4, 4)
    return t


def producto(raiz, m):
    t = Pieza(raiz, 'Recipiente de producto', m)
    t.caja('Cuerpo', 0, 0, 0, 'prod_x', 'prod_y', 'prod_h', NUEVO)
    t.empalme('radio_ext', [(0, 0), ('prod_x', 0), ('prod_x', 'prod_y'), (0, 'prod_y')], 'Esquinas')
    t.caja('Interior', 'pared', 'pared', 'pared', 'prod_x - pared', 'prod_y - pared', 'prod_h + 1', CORTAR)
    return t


def gancho(raiz, m):
    """Origen: cara exterior de la pared, en su borde superior."""
    t = Pieza(raiz, 'Gancho de la manguera', m)
    t.caja('Cuerpo', -2.4, 0, -14, 'pared + 17.7', 15, 2.4, NUEVO)
    t.caja('Ranura para la pared', 0, -1, -15, 'pared + 0.3', 16, 0, CORTAR)
    t.cil('Manguera', [('pared + 10', 7.5, 'd_manguera - 0.2')], -15, 3, CORTAR)
    return t


# Posiciones en la base húmeda
TQ = (35, 4)
DEP = ((3.5, 116.5), (67.5, 116.5), (131.5, 116.5))
DEP_CABLE = 45  # X del paso de cable en la tapa de cada depósito
BAJ = (185, 96, 199.6, 116, 106.5)  # bajante de cables: x0, y0, x1, y1, alto


def base_humeda(raiz, m):
    t = Pieza(raiz, 'Base húmeda', m)
    t.caja('Bandeja', 0, 0, 0, 'hum_x', 'base_y', 'borde_h', NUEVO)
    t.empalme('radio_ext', [(0, 0), (0, 'base_y')], 'Esquinas')
    t.caja('Interior', 3, 3, 'base_e', 'hum_x - 3', 'base_y - 3', 'borde_h + 1', CORTAR)
    x0, y0 = TQ
    x1, y1 = x0 + ev('2*pared + tq_x'), y0 + ev('2*pared + tq_y')
    topes = [(x0 - 2.5, y0 + 36, x0 - .5, y0 + 60), (x1 + .5, y0 + 36, x1 + 2.5, y0 + 60),
             (x0 + 20, y1 + .5, x0 + 40, y1 + 2.5), (x1 - 40, y1 + .5, x1 - 20, y1 + 2.5)]
    for x, y in DEP:
        topes.append((x + 21, y - 2.5, x + 42, y - .5))
    for x, y in DEP[1:]:
        topes.append((x - 1.6, y + 30, x - .4, y + 60))
    t.ext(t.rect('XY', 'Topes', *topes), 'base_e - 0.5', 'base_e + 6')
    # Bajante: los cables caen por dentro desde la canaleta y pasan al atril. La ranura lateral
    # permite sacarlos para levantar la tapa del tanque sin desconectarlos.
    bx0, by0, bx1, by1, bz = BAJ
    t.caja('Bajante', bx0, by0, 'base_e - 0.5', bx1, by1, bz)
    t.caja('Interior de la bajante', bx0 + 1.8, by0 + 1.8, 14, bx1 - 1.8, by1 - 1.8, bz + 1, CORTAR)
    t.caja('Ranura de la bajante', bx0 - 1, by0 + 5, 14, bx0 + 2.5, by0 + 12, bz + 1, CORTAR)
    t.caja('Paso de la bajante al atril', bx1 - 3, by0 + 1.8, 14, 'hum_x + 1', 110, 35, CORTAR)
    t.cil('Unión con la consola', [(30, 8, 'd_m3_paso'), (196, 8, 'd_m3_paso')],
          'hum_x - 4', 'hum_x + 1', CORTAR, plano='YZ')
    return t


# Atril: la caja se apoya en un escalón inclinado y sale hacia arriba, sin tornillos.
AT_Y0, AT_Z0, AT_FIN = 4, 22, 112.5


def base_consola(raiz, m):
    t = Pieza(raiz, 'Base de la consola', m)
    t.caja('Bandeja', 0, 0, 0, 'sec_x', 'base_y', 'borde_h', NUEVO)
    t.empalme('radio_ext', [('sec_x', 'base_y')], 'Esquina')
    t.caja('Zona del producto', 3, AT_FIN, 'base_e', 'sec_x - 3', 'base_y - 3', 'borde_h + 1', CORTAR)
    borde = lambda y: Exp(f'{AT_Z0} mm + ({y - AT_Y0} mm)*tan(ang) + 5 mm/cos(ang)',
                          AT_Z0 + (y - AT_Y0) * ENV['tan'](ENV['ang']) + 5 / ENV['cos'](ENV['ang']))
    t.ext(t.contorno('YZ', 'Cuña', [(0, 0), (0, borde(0)), (AT_FIN, borde(AT_FIN)), (AT_FIN, 0)]),
          0, 'sec_x')
    t.caja('Hueco de cables y batería', 6, 7, 'base_e', 'sec_x - 6', 104, 80, CORTAR)
    # Alojamiento de la caja: rectángulo inclinado apoyado en (AT_Y0, AT_Z0).
    L = '(pcb_y + 1 mm + cj_tras + 2*cj_p + 2*holgura)'
    Lv = ev('pcb_y + 1 + cj_tras + 2*cj_p + 2*holgura')
    a = math.radians(ev('ang'))
    C, S = math.cos(a), math.sin(a)
    pts = []
    for l, n in ((0, 0), (1, 0), (1, 40), (0, 40)):
        pts.append((Exp(f'{AT_Y0} mm + {l}*{L}*cos(ang) - {n} mm*sin(ang)', AT_Y0 + l * Lv * C - n * S),
                    Exp(f'{AT_Z0} mm + {l}*{L}*sin(ang) + {n} mm*cos(ang)', AT_Z0 + l * Lv * S + n * C)))
    an = 'pcb_x + 2*canal + 2*cj_p + 2*holgura'
    t.ext(t.contorno('YZ', 'Alojamiento de la caja', pts), f'(sec_x - ({an}))/2',
          f'(sec_x + ({an}))/2', CORTAR)
    t.ext(t.rect('XY', 'Soporte de la batería', (66, 62, 'sec_x - 5', 64), (66, 91.5, 'sec_x - 5', 93.5),
                 (64, 62, 66, 72), (64, 83.5, 66, 93.5)), 'base_e - 0.5', 18)
    t.ext(t.rect('YZ', 'Entrada de la batería', (64, 7, 91.5, 27)), 'sec_x - 7', 'sec_x + 1', CORTAR)
    # Entradas de cables: una frente a cada sensor derecho y otra para la bajante.
    t.ext(t.rect('YZ', 'Entradas de L0 y L1', (14, 13.5, 28, 21.5), (74, 16, 90, 34)), -1, 7, CORTAR)
    t.caja('Entrada de la bajante', -1, BAJ[1] + 1.8, 14, 32, 110, 35, CORTAR)
    t.cil('Unión con la base húmeda', [(30, 8, 'd_m3_paso'), (196, 8, 'd_m3_paso')], -1, 7, CORTAR,
          plano='YZ')
    t.texto('XZ', 'Rótulo', 'SEQUENTIAL LIQUID CONTROL', 3, 6, 132, 18, 5.6, -1, 0.7, espejo=True)
    return t


OLED = (30, 14)  # centro del OLED sobre la PCB: ahí va el logo y no hay componentes altos


# Caja: X e Y de la PCB dentro de la caja, con Y hacia arriba.
def bx(x):
    return f'cj_p + canal + {x}'


def by(y_desde_arriba):
    return f'cj_p + 1 + pcb_y - {y_desde_arriba}'


CJ_X, CJ_Y = 'pcb_x + 2*canal + 2*cj_p', 'pcb_y + 1 + cj_tras + 2*cj_p'
Z_PCB = '3 + cj_sep + pcb_e'
Z_TAPA = '3 + cj_sep + pcb_e + cj_libre'
AGUJEROS = [(3.86, 3.86), (96.04, 3.86), (3.86, 96.14), (92.65, 96.14)]
POSTES = [(6.6, 6.6), (f'{CJ_X} - 6.6', 6.6), (6.6, f'{CJ_Y} - 6.6'), (f'{CJ_X} - 6.6', f'{CJ_Y} - 6.6')]


def caja_base(raiz, m=None):
    t = Pieza(raiz, 'Caja de la PCB', m)
    esq = [(0, 0), (CJ_X, 0), (CJ_X, CJ_Y), (0, CJ_Y)]
    t.caja('Cuerpo', 0, 0, 0, CJ_X, CJ_Y, Z_PCB, NUEVO)
    t.empalme(3, esq, 'Esquinas')
    t.caja('Interior', 'cj_p', 'cj_p', 3, f'{CJ_X} - cj_p', f'{CJ_Y} - cj_p', 40, CORTAR)
    t.cil('Separadores de la PCB', [(bx(x), by(y), 'd_poste') for x, y in AGUJEROS], 2.5, '3 + cj_sep')
    t.cil('Postes de la tapa', [(x, y, 'd_poste') for x, y in POSTES], 2.5, Z_TAPA)
    t.ext(t.rect('XY', 'Refuerzos de los postes', (2, 2, 6.6, 6.6), (f'{CJ_X} - 6.6', 2, f'{CJ_X} - 2', 6.6),
                 (2, f'{CJ_Y} - 6.6', 6.6, f'{CJ_Y} - 2'),
                 (f'{CJ_X} - 6.6', f'{CJ_Y} - 6.6', f'{CJ_X} - 2', f'{CJ_Y} - 2')), 2.5, Z_PCB)
    t.cil('Insertos de la PCB', [(bx(x), by(y), 'd_inserto') for x, y in AGUJEROS],
          '3 + cj_sep - h_inserto', 40, CORTAR)
    t.cil('Insertos de la tapa', [(x, y, 'd_inserto') for x, y in POSTES], f'{Z_TAPA} - h_inserto', 60, CORTAR)
    # Los cables bajan por el piso, junto a las borneras, y corren ocultos por el atril.
    t.ext(t.rect('XY', 'Bajada de cables', ('cj_p + 1.5', by(47), 'cj_p + canal - 1.5', by(14)),
                 (f'{CJ_X} - cj_p - canal + 1.5', by(53), f'{CJ_X} - cj_p - 1.5', by(17.5))),
          -1, 4, CORTAR)
    return t


def caja_tapa(raiz, m=None):
    t = Pieza(raiz, 'Tapa de la consola', m)
    esq = [(0, 0), (CJ_X, 0), (CJ_X, CJ_Y), (0, CJ_Y)]
    t.caja('Cuerpo', 0, 0, Z_PCB, CJ_X, CJ_Y, f'{Z_TAPA} + cj_p', NUEVO)
    t.empalme(3, esq, 'Esquinas')
    t.caja('Interior', 'cj_p', 'cj_p', 0, f'{CJ_X} - cj_p', f'{CJ_Y} - cj_p', Z_TAPA, CORTAR)
    z0, z1 = f'{Z_TAPA} - 1', f'{Z_TAPA} + cj_p + 1'
    # El OLED se apoya contra la tapa entre topes y lo sujeta una brida: no depende de sus agujeros.
    ox, oy = bx(OLED[0]), by(OLED[1])
    postes_oled = [(f'{ox} - 19', oy, 7), (f'{ox} + 19', oy, 7)]
    t.cil('Postes del OLED', postes_oled, f'{Z_TAPA} - 5', f'{Z_TAPA} + 0.5')
    t.ext(t.rect('XY', 'Topes del OLED',
                 *[(f'{ox} {s} 9 - 3', f'{oy} - oled_a/2 - 1.8', f'{ox} {s} 9 + 3', f'{oy} - oled_a/2 - 0.3')
                   for s in '+-']), f'{Z_TAPA} - 2.5', f'{Z_TAPA} + 0.5')
    t.cil('Tornillos de la tapa', [(x, y, 'd_m3_paso') for x, y in POSTES], z0, z1, CORTAR)
    t.ext(t.rect('XY', 'Ventanas',
                 (bx(5), by(98.5), bx(59), by(60)),     # interruptores, display y LED de reloj y alarma
                 (bx(80.5), by(52), bx(90.5), by(17)),  # LED de las salidas
                 (f'{ox} - 13', f'{oy} - 8', f'{ox} + 13', f'{oy} + 8'),  # OLED
                 (bx(72), by(6.4), bx(84.2), by(-0.6))), z0, z1, CORTAR)  # el LM1117 asoma al ras
    t.ext(t.rect('XY', 'Ventilación del ULN2003',
                 *[(bx(59 + 4.5 * k), by(58), bx(61 + 4.5 * k), by(41)) for k in range(3)]), z0, z1, CORTAR)
    t.cil('Insertos del OLED', [(x, y, 'd_inserto_25') for x, y, _ in postes_oled],
          f'{Z_TAPA} - 6', f'{Z_TAPA} - 0.2', CORTAR)
    t.ext(t.rect('XZ', 'USB de la ESP32', (bx(69.6), 0, bx(101.2), Z_TAPA)), -1, 'cj_p + 0.5', CORTAR)
    t.ext(t.rect('YZ', 'Conector de la batería', (by(18.2), 0, by(6.2), f'{Z_PCB} + 13.5')),
          f'{CJ_X} - cj_p - 0.5', f'{CJ_X} + 1', CORTAR)
    za, zb = f'{Z_TAPA} + cj_p - 0.6', f'{Z_TAPA} + cj_p + 1'
    X = lambda x: ev(bx(x))
    Y = lambda y: ev(by(y))
    t.texto('XY', 'Rótulo SLC', 'SLC', X(3), Y(55), X(57), Y(35), 15, za, zb)
    for n, s in enumerate(('V1', 'V2', 'V3', 'MX', 'V0')):
        yc = Y(20.55 + 7 * n)
        t.texto('XY', f'Rótulo {s}', s, X(72.5), yc - 3, X(79.5), yc + 3, 3.6, za, zb)
    return t


def brida_oled(raiz, m=None):
    """Origen: centro del OLED, en la cara de los postes. Se imprime con los tacos hacia arriba."""
    t = Pieza(raiz, 'Brida del OLED', m)
    t.caja('Barra', -22.8, -4, -3, 22.8, 4, 0, NUEVO)
    t.ext(t.rect('XY', 'Tacos', (-13.4, -4, -10.4, 4), (10.4, -4, 13.4, 4)), -0.5, '5 - oled_e - 0.1')
    t.cil('Tornillos', [(-19, 0, 2.9), (19, 0, 2.9)], -4, 1, CORTAR)
    return t


# ---------------------------------------------------------------------------
# Referencias: piezas compradas, solo para comprobar el encaje. No se imprimen.
# ---------------------------------------------------------------------------

def bomba(raiz, m):
    """Origen: centro del frente (la toma), a la altura de la base. El cuerpo va hacia +X."""
    t = Pieza(raiz, 'REF Bomba COM-CB0833', m)
    t.cil('Cuerpo', [(0, 12.1, 23.6)], 0, 'bomba_l', NUEVO, plano='YZ')
    t.caja('Patín', 5, -10.25, 0, 38, 10.25, 4)
    t.cil('Toma', [(0, 12.1, 8)], -10, 1, plano='YZ')
    t.cil('Boquilla', [('bomba_boq', -5.4, 7.45)], 12, 33.65)
    return t


def sensor(raiz, m):
    """Origen: cara interior de la pared, en el eje. El vástago va hacia +X."""
    t = Pieza(raiz, 'REF Sensor COM-CB1592', m)
    t.cil('Vástago', [(0, 0, 8)], 0, 34.5, NUEVO, plano='YZ')
    t.cil('Rosca M12', [(0, 0, 12)], -12, 3, plano='YZ')
    t.cil('Cola', [(0, 0, 9)], -21.5, -11, plano='YZ')
    t.cil('Brida', [(0, 0, 19)], 3, 8, plano='YZ')
    t.cil('Empaque', [(0, 0, 17)], 0, 3, plano='YZ')
    t.cil('Tuerca', [(0, 0, 20)], -9, '-pared', plano='YZ')
    return t


def flotador(raiz, m):
    """Origen: articulación. El flotador va hacia +X."""
    t = Pieza(raiz, 'REF Flotador del sensor', m)
    t.cil('Flotador', [(0, 0, 17)], 20.3, 43, NUEVO, plano='YZ')
    t.caja('Brazo', -3, 4.1, -4, 21, 6.5, 4)
    t.caja('Brazo 2', -3, -6.5, -4, 21, -4.1, 4)
    return t


def motor(raiz, m):
    """Origen: cara del eje, con el motor hacia +Z."""
    t = Pieza(raiz, 'REF Motor ROB-CB0244', m)
    t.cil('Cuerpo', [(0, 0, 'motor_a')], 0, 'motor_h', NUEVO)
    t.ext(t.rect('XY', 'Caras planas', (-11, 'motor_b/2', 11, 12), (-11, -12, 11, '-motor_b/2')),
          -1, 'motor_h + 1', CORTAR)
    t.cil('Eje', [(0, 0, 2)], -8, 1)
    return t


def bloque(raiz, nombre, m, *cajas):
    t = Pieza(raiz, nombre, m)
    for n, (a, b, c, d, e, f) in enumerate(cajas):
        t.caja(f'Bloque {n + 1}', a, b, c, d, e, f, NUEVO)
    return t


def manguera(raiz, nombre, puntos):
    t = Pieza(raiz, nombre)
    sk = t.c.sketches.add(t.c.xYConstructionPlane)
    sk.isVisible = False
    q = adsk.core.ObjectCollection.create()
    for x, y, z in puntos:
        q.add(P3(x / 10, y / 10, z / 10))
    sp = sk.sketchCurves.sketchFittedSplines.add(q)
    pf = t.c.features.pipeFeatures
    i = pf.createInput(t.c.features.createPath(sp, False), NUEVO)
    i.sectionSize = vi(9.5)
    i.isHollow = True
    i.sectionThickness = vi(1.55)
    pf.add(i).bodies.item(0).name = nombre
    return t


def componer(*ms):
    """Aplica las matrices en orden, de la más interna a la más externa."""
    r = adsk.core.Matrix3D.create()
    for m in ms:
        r.transformBy(m)
    return r


# ---------------------------------------------------------------------------
# Ensamble
# ---------------------------------------------------------------------------

HUM_X = 200
Z = 3  # piso de las bases


def nuevo_diseno(documento=None):
    """Crea un documento nuevo, o usa uno vacío que se le pase."""
    app = adsk.core.Application.get()
    if documento is None:
        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    d = adsk.fusion.Design.cast(app.activeProduct)
    d.designType = adsk.fusion.DesignTypes.ParametricDesignType
    for n, v, u, desc in PARAMETROS:
        d.userParameters.add(n, adsk.core.ValueInput.createByString(f'{v} {u}'), u, desc)
    return d


def zona_humeda(raiz):
    r = {}
    r['base_humeda'] = base_humeda(raiz, matriz())
    r['tanque'] = tanque(raiz, matriz(*TQ, Z))
    r['tapa_tanque'] = tapa_tanque(raiz, matriz(*TQ, Z + ev('tq_h')))
    zt = Z + ev('tq_h') + 3
    ex, ey = TQ[0] + ev('motor_x'), TQ[1] + ev('motor_y')
    r['capuchon'] = capuchon(raiz, matriz(ex, ey, zt))
    r['agitador'] = agitador(raiz, matriz(ex, ey, zt - 1 - ev('agit_l')))
    r['deposito'] = deposito(raiz, matriz(*DEP[0], Z))
    for x, y in DEP[1:]:
        raiz.occurrences.addExistingComponent(r['deposito'].c, matriz(x, y, Z))
    for n, (x, y) in enumerate(DEP, 1):
        r[f'tapa_deposito_{n}'] = tapa_deposito(raiz, matriz(x, y, Z + ev('dep_h')), n)
    return r


CONSOLA = (HUM_X + 3.15, AT_Y0, AT_Z0)
PROD = (HUM_X + 10, 114.5)


def zona_consola(raiz):
    r = {}
    r['base_consola'] = base_consola(raiz, matriz(HUM_X))
    r['producto'] = producto(raiz, matriz(*PROD, Z))
    r['gancho'] = gancho(raiz, matriz(PROD[0], PROD[1] + 37, Z + ev('prod_h')))
    a = math.radians(ev('ang'))
    h = ev('holgura')
    con = Pieza(raiz, 'Consola', matriz(CONSOLA[0], CONSOLA[1] + h * math.cos(a),
                                       CONSOLA[2] + h * math.sin(a), giro_x=ev('ang')))
    r['consola'] = con
    r['caja_base'] = caja_base(con.c)
    r['caja_tapa'] = caja_tapa(con.c)
    r['brida_oled'] = brida_oled(con.c, matriz(ev(bx(OLED[0])), ev(by(OLED[1])), ev(Z_TAPA) - 5))
    return r


def referencias(raiz, consola, paso_pcb=None):
    r = {}
    p, tx_, ty = ev('pared'), ev('tq_x'), ev('tq_y')
    x0, y0 = TQ
    fx = x0 + p + tx_ - ev('bomba_libre')
    r['bomba'] = bomba(raiz, matriz(fx, y0 + p + ty / 2, Z + ev('nido_z'), giro_z=180))
    for x, y in DEP:
        raiz.occurrences.addExistingComponent(
            r['bomba'].c, matriz(x + ev('dep_x') / 2, y + p + ev('bomba_libre'), Z + p, giro_z=90))
    ya, yb = y0 + p + ev('sensor_y'), y0 + p + ty - ev('sensor_y')
    # En reposo y vacío: L1, L2 y L3 cuelgan abiertos; L0, invertido, descansa cerrado.
    sitios = [('nivel_0', True, ya, 0), ('nivel_1', True, yb, 45),
              ('nivel_2', False, yb, 45), ('nivel_3', False, ya, 45)]
    for niv, derecha, y, cuelga in sitios:
        m = matriz(x0 + p + (tx_ if derecha else 0), y, Z + ev(niv), giro_z=180 if derecha else 0)
        mf = componer(matriz(giro_y=cuelga), matriz(17), m)
        if 'sensor' not in r:
            r['sensor'], r['flotador'] = sensor(raiz, m), flotador(raiz, mf)
        else:
            raiz.occurrences.addExistingComponent(r['sensor'].c, m)
            raiz.occurrences.addExistingComponent(r['flotador'].c, mf)
    zt = Z + ev('tq_h') + 3
    r['motor'] = motor(raiz, matriz(x0 + ev('motor_x'), y0 + ev('motor_y'), zt))
    r['bateria'] = bloque(raiz, 'REF Batería BAT-CB2734', matriz(HUM_X + 67, 65, Z + .2),
                          (0, 0, 0, 49, 26, 17), (49, 1, 1, 56, 25, 16))  # con el broche puesto
    # Mangueras: descargan por encima de cualquier nivel, así que no hacen sifón.
    yn = p + ev('bomba_libre') + ev('bomba_boq')
    for n, ((x, y), xt) in enumerate(zip(DEP, (22, 64, 82)), 1):
        xa, ya_ = x + ev('dep_x') / 2, y + yn
        xb, yb_ = x0 + xt, y0 + 60
        r[f'manguera_{n}'] = manguera(raiz, f'REF Manguera {n}', [
            (xa + 5.4, ya_, Z + p + 26), (xa, ya_, 75), (xa, ya_, 100), (xa, ya_, 118),
            ((xa + xb) / 2, (ya_ + yb_) / 2, 165), (xb, yb_, 132), (xb, yb_, 122), (xb, yb_, 113)])
    xa = fx - ev('bomba_boq')
    ya_ = y0 + p + ty / 2
    xb, yb_ = PROD[0] + p + 10, PROD[1] + 37 + 7.5
    r['manguera_salida'] = manguera(raiz, 'REF Manguera de salida', [
        (xa, ya_ + 5.4, Z + ev('nido_z') + 26), (xa, ya_, 80), (xa, ya_, 112), (xa, ya_, 132),
        ((xa + xb) / 2, (ya_ + yb_) / 2, 175), (xb, yb_, 128), (xb, yb_, 112), (xb, yb_, 98)])
    if paso_pcb:
        pcb = Pieza(consola.c, 'REF PCB', matriz(ev('cj_p + canal'), ev('cj_p + 1'), ev('3 + cj_sep')))
        app = adsk.core.Application.get()
        op = app.importManager.createSTEPImportOptions(paso_pcb)
        app.importManager.importToTarget(op, pcb.c)
        r['pcb'] = pcb
    X, Y = (lambda x: ev(bx(x))), (lambda y: ev(by(y)))
    zp = ev(Z_PCB)
    # ESP32: cotas de Assets/ESP32/ESP32_DevKitV1.step, sobre zócalos de 8,5 mm.
    r['esp32'] = bloque(consola.c, 'REF ESP32 y display', None,
                        (X(71), Y(107.1), zp + 10.5, X(99.8), Y(57.1), zp + 12),       # placa
                        (X(76.4), Y(82.6), zp + 12, X(94.4), Y(57.1), zp + 14.2),      # módulo
                        (X(81.4), Y(107.9), zp + 12, X(89.4), Y(102.3), zp + 14.2),    # micro-USB
                        (X(15.4), Y(81), zp, X(28.4), Y(61.8), zp + 8))                # DS1
    zt_ = ev(Z_TAPA)
    ox, oy = X(OLED[0]), Y(OLED[1])
    r['oled'] = bloque(consola.c, 'REF OLED 0,96"', None,
                       (ox - 13.65, oy - 13.9, zt_ - 2.8, ox + 13.65, oy + 13.9, zt_ - 1.6),
                       (ox - 13.3, oy - 9.5, zt_ - 1.6, ox + 13.3, oy + 9.5, zt_))
    return r


def sin_historial(t, cuerpos):
    """Agrega cuerpos temporales a la pieza dentro de una operación base."""
    f = t.c.features.baseFeatures.add()
    f.startEdit()
    for q in cuerpos:
        t.c.bRepBodies.add(q, f).name = t.c.name
    f.finishEdit()


def cable(raiz, nombre, puntos, d=3.3, radio=5):
    """Cable en tramos rectos con codos redondeados, como cuerpo sin historial. Devuelve su largo.

    Un punto puede llevar un cuarto valor: el radio de su codo.
    """
    ruta = [puntos[0][:3]]
    for a, b, c in zip(puntos, puntos[1:], puntos[2:]):
        rb = b[3] if len(b) > 3 else radio
        a, b, c = a[:3], b[:3], c[:3]
        ka, kc = (min(rb, math.dist(b, p) / 2.1) / math.dist(b, p) for p in (a, c))
        p, q = (tuple(u + (v - u) * k for u, v in zip(b, e)) for e, k in ((a, ka), (c, kc)))
        for t in (0, 1 / 3, 2 / 3, 1):  # curva de Bézier con la esquina como control
            ruta.append(tuple((1 - t) ** 2 * u + 2 * t * (1 - t) * v + t * t * w for u, v, w in zip(p, b, q)))
    ruta.append(puntos[-1][:3])
    tb, r = adsk.fusion.TemporaryBRepManager.get(), d / 20
    P = [P3(*[v / 10 for v in p]) for p in ruta]
    cuerpo = tb.createCylinderOrCone(P[0], r, P[1], r)
    for p, q in zip(P[1:], P[2:]):
        for otro in (tb.createSphere(p, r), tb.createCylinderOrCone(p, r, q, r)):
            tb.booleanOperation(cuerpo, otro, adsk.fusion.BooleanTypes.UnionBooleanType)
    t = Pieza(raiz, nombre)
    sin_historial(t, [cuerpo])
    return sum(math.dist(p, q) for p, q in zip(ruta, ruta[1:]))


def matriz_consola():
    a = ev('ang')
    return matriz(CONSOLA[0], CONSOLA[1] + ev('holgura') * ENV['cos'](a), CONSOLA[2] + ev('holgura') * ENV['sin'](a),
                  giro_x=a)


def cables(raiz):
    """Los nueve cables, desde cada pieza hasta su bornera: comprueban que las aberturas alcanzan."""
    con = matriz_consola()

    def g(x, y, z):  # de la consola al ensamble
        p = P3(x / 10, y / 10, z / 10)
        p.transformBy(con)
        return p.x * 10, p.y * 10, p.z * 10

    def bornera(y_pcb, derecha):
        """Punto bajo la ranura del piso, subida junto a la bornera y entrada en ella."""
        y, z = ev(by(y_pcb)), ev(Z_PCB) + 4
        f = (lambda x: ev(CJ_X) - x) if derecha else (lambda x: x)
        return [g(f(7.6), y, -5), g(f(7.6), y, z), g(f(ev('cj_p + canal') + .5), y, z)]

    x0, y0 = TQ
    xi, xd = x0 + ev('pared'), x0 + ev('pared + tq_x')
    ya, yb = y0 + ev('pared + sensor_y'), y0 + ev('pared + tq_y - sensor_y')
    zl = Z + ev('tq_h')            # borde del tanque
    Y = y0 + ev('2*pared + tq_y')  # cara trasera del tanque
    n0, n1, n2, n3 = (Z + ev(f'nivel_{k}') for k in range(4))
    cola, xa = 21.5, HUM_X + 6     # final del sensor y cara interior del atril
    largo = {}

    # L0 y L1: directo a la pared del atril y hacia arriba.
    b = bornera(19.05, False)
    xs = b[0][0]
    largo['L0'] = cable(raiz, 'REF Cable sensor L0', [
        (xd + cola, ya, n0), (xd + 28, ya, n0 - 1), (HUM_X - 2, ya, 17.5), (xs, ya, 17.5), (xs, b[0][1], 17.5)] + b)
    b = bornera(26.05, False)
    largo['L1'] = cable(raiz, 'REF Cable sensor L1', [
        (xd + cola, yb, n1), (xd + 27, yb, n1 - 4), (HUM_X - 3, b[0][1], 27), (xs, b[0][1], 27)] + b)
    # L2 y L3: canaleta izquierda, carril delantero y bajante. El de abajo baja primero.
    for n, y, z, zc, xb, zp, bor in ((3, ya, n3, -10.2, 188.6, 28.3, 40.05), (2, yb, n2, -6.6, 192.4, 32, 33.05)):
        b = bornera(bor, False)
        xl = xs + 3.7 * (n - 1)
        largo[f'L{n}'] = cable(raiz, f'REF Cable sensor L{n}', [
            (xi - cola, y, z), (xi - 27, y, z + 5), (xi - 24, y, zl - 5), (x0 - 8, y, zl - 5, 3),
            (x0 - 4.25, y + 1, zl - 5, 2), (x0 - 4.25, y + 12, zl + zc, 3), (x0 - 4.25, Y + 4.2, zl + zc, 3), (xb, Y + 4.2, zl + zc),
            (xb, Y + 4, zl - 25), (xb, Y + .4, 55), (xb, Y + .4, zp, 4), (xl, Y + .4, zp),
            (xl, b[0][1] + 2 * n, zp)] + b)

    # Cargas: por atrás entran las bombas 1 a 3 y por arriba el motor y el vaciado. Cada una con
    # posición en el carril (y, z), x de bajada, columna y altura en el atril y carril final.
    bx_, my = x0 + ev('pared + tq_x - bomba_libre - bomba_boq'), y0 + ev('pared + tq_y/2') + 7.2
    mx = x0 + ev('motor_x') + 8.4
    zd = Z + ev('dep_h') + 3.4
    cargas = {  #        y      z     x bajada fila z  borne
        1:        (12.2, -10.2, 188.6, 0, 24.6, 20.55),
        2:        (12.2, -6.7, 192.2, 0, 28.3, 27.55),
        3:        (12.2, -3.2, 195.9, 0, 32, 34.55),
        'motor':  (9.2, -8.4, 190.4, 1, 28.3, 41.55),
        'vaciado': (9.2, -4.9, 194, 1, 32, 48.55),
    }
    for k, (n, (yc, zc, xb, col, zp, bor)) in enumerate(cargas.items()):
        b = bornera(bor, True)
        if n in (1, 2, 3):
            x, y = DEP[n - 1][0] + DEP_CABLE, DEP[n - 1][1] + 8.5
            o = [(x, y, 60), (x, y, zd, 2), (x, Y + 19, zd + .2, 2), (x, Y + 16.6, zl + zc, 1.5), (x, Y + yc, zl + zc, 2)]
        else:
            x, y = (mx, y0 + ev('motor_y') + 9.6) if n == 'motor' else (bx_, my)
            o = [(x, y, zl + 3.3, 2), (x, Y + 5.6, zl + 3.3, 2), (x, Y + yc, zl - 1.5, 2), (x + 9, Y + yc, zl + zc)]
            o = o if n == 'motor' else [(x, y, 60)] + o
        ye, yr = Y + (8.2, 4.4)[col], Y + (2.1, -1.6)[col]
        xl = b[0][0] - 3.7 * k
        largo[f'carga {n}'] = cable(raiz, f'REF Cable carga {n}', o + [
            (xb, Y + yc, zl + zc, 3), (xb, Y + yc - .2, zl - 25), (xb, ye, 55), (xb, ye, zp, 3),
            (xa + 12, ye, zp), (HUM_X + 30, yr, zp), (xl, yr, zp), (xl, b[0][1] + 1.2 * k, zp)] + b)
    return largo


BIBLIOTECA = os.path.expanduser('~/Desktop/Astra3D/Fijaciones')


def fijaciones(raiz):
    """Tornillería real de la biblioteca local; si no está, se omite."""
    if not os.path.isdir(BIBLIOTECA):
        return
    app = adsk.core.Application.get()
    esp = ev(Z_TAPA) + ev('cj_p')
    X, Y = (lambda x: ev(bx(x))), (lambda y: ev(by(y)))
    pcb = [(X(x), Y(y)) for x, y in AGUJEROS]
    tapa = [(ev(x), ev(y)) for x, y in POSTES]
    mx, my, mz = TQ[0] + ev('motor_x'), TQ[1] + ev('motor_y'), Z + ev('tq_h') + 3
    oled = [(X(OLED[0]) + d, Y(OLED[1])) for d in (-19, 19)]
    zo = ev(Z_TAPA) - 5
    union = [(30, 206), (196, 203)]
    kit = 'M3/Kit Fgruh 2300 M3/'
    lista = [
        ('M3/Insertos ruthex M3/Inserto ruthex RX-M3x5.7', True,
         [matriz(x, y, ev('3 + cj_sep')) for x, y in pcb] + [matriz(x, y, ev(Z_TAPA)) for x, y in tapa]),
        ('M3/Insertos ruthex M3/Inserto ruthex RX-M3x5.7', False, [matriz(mx, my + d, mz) for d in (-14.2, 14.2)]),
        (kit + 'M3x6 Botón ISO 7380', True, [matriz(x, y, ev(Z_PCB)) for x, y in pcb]),
        (kit + 'M3x8 Botón ISO 7380', True, [matriz(x, y, esp) for x, y in tapa]),
        (kit + 'M3x10 Botón ISO 7380', False, [matriz(mx, my + d, mz + 4) for d in (-14.2, 14.2)]),
        (kit + 'M3x12 Botón ISO 7380', False, [matriz(197, y, 8, giro_y=-90) for y, _ in union]),
        (kit + 'M3 Tuerca ISO 4032 (negra)', False, [matriz(x, y, 8, giro_y=90) for y, x in union]),
        ('M2.5/Insertos Ktehloy M2.5/Inserto Ktehloy M2.5xL4xD3.5', True,
         [matriz(x, y, zo, giro_x=180) for x, y in oled]),
        ('M2.5/Kit VGBUY 1001 M2.5/M2.5x6 Allen ISO 4762', True,
         [matriz(x, y, zo - 3, giro_x=180) for x, y in oled]),
    ]
    # Se copia la geometría del .f3d y se borra lo importado: Fusion no respeta la posición de un
    # componente al que se le importa un archivo.
    tb, hechos = adsk.fusion.TemporaryBRepManager.get(), {}
    for ruta, en_consola, ms in lista:
        ms = [componer(m, matriz_consola()) for m in ms] if en_consola else ms
        if ruta not in hechos:
            tmp = raiz.occurrences.addNewComponent(adsk.core.Matrix3D.create())
            app.importManager.importToTarget(app.importManager.createFusionArchiveImportOptions(
                f'{BIBLIOTECA}/{ruta}.f3d'), tmp.component)
            copias = [tb.copy(q) for q in tmp.component.occurrences.item(0).component.bRepBodies]
            tmp.deleteMe()
            t = Pieza(raiz, 'REF ' + ruta.split('/')[-1], ms[0])
            sin_historial(t, copias)
            hechos[ruta], ms = t.c, ms[1:]
        for m in ms:
            raiz.occurrences.addExistingComponent(hechos[ruta], m)


def liquidos(raiz):
    """Solo para las vistas: los tres depósitos llenos."""
    p = ev('pared') + .2
    return [bloque(raiz, f'REF Líquido {n}', matriz(x, y, Z), (
        p, p, p, ev('dep_x') - p, ev('dep_y') - p, 88)) for n, (x, y) in enumerate(DEP, 1)]


# componente: (color RGB, opacidad)
ACABADOS = {
    'Base húmeda': ((44, 50, 58), 1), 'Base de la consola': ((44, 50, 58), 1),
    'Caja de la PCB': ((44, 50, 58), 1), 'Tapa de la consola': ((235, 238, 240), 1),
    'Capuchón del motor': ((0, 150, 160), 1), 'Agitador': ((0, 150, 160), 1),
    'Gancho de la manguera': ((0, 150, 160), 1), 'Brida del OLED': ((44, 50, 58), 1), 'Tapa del tanque': ((0, 150, 160), 1),
    'Tapa del depósito': ((0, 150, 160), 1), 'Tanque de mezcla': ((225, 235, 240), .3),
    'Depósito de ingrediente': ((225, 235, 240), .3), 'Recipiente de producto': ((225, 235, 240), .3),
    'REF Bomba': ((240, 240, 232), 1), 'REF Sensor': ((25, 25, 27), 1),
    'REF Flotador': ((60, 60, 64), 1), 'REF Motor': ((170, 172, 176), 1),
    'REF Batería': ((210, 60, 50), 1), 'REF Manguera': ((190, 225, 240), .5),
    'REF ESP32': ((30, 32, 36), 1), 'REF OLED': ((20, 60, 130), 1),
    'REF Inserto': ((196, 160, 80), 1), 'REF M3': ((30, 30, 32), 1), 'REF M2.5': ((30, 30, 32), 1),
    'REF Cable sensor': ((40, 120, 220), 1), 'REF Cable carga': ((225, 120, 30), 1),
    'REF Líquido 1': ((220, 60, 60), .45), 'REF Líquido 2': ((240, 190, 40), .45),
    'REF Líquido 3': ((50, 110, 220), .45),
}


def acabados(d):
    app = adsk.core.Application.get()
    lib = app.materialLibraries.itemById('BA5EE55E-9982-449B-9D66-9F036540E140')
    base = lib.appearances.itemById('Prism-127')  # Plástico mate
    hechos = {}
    for c in d.allComponents:
        for nombre, (rgb, op) in ACABADOS.items():
            if not c.name.startswith(nombre):
                continue
            if rgb not in hechos:
                clave = 'SLC %d-%d-%d' % rgb
                a = d.appearances.itemByName(clave) or d.appearances.addByCopy(base, clave)
                adsk.core.ColorProperty.cast(a.appearanceProperties.itemById(
                    'opaque_albedo')).value = adsk.core.Color.create(*rgb, 255)
                hechos[rgb] = a
            for b in c.bRepBodies:
                b.appearance = hechos[rgb]
                b.opacity = op


def encuadrar(ojo, objetivo, ancho=None):
    """Cámara desde ojo hacia objetivo, en mm. Con ancho, vista ortográfica de ese campo."""
    vp = adsk.core.Application.get().activeViewport
    cam = vp.camera
    cam.isSmoothTransition = False
    tipos = adsk.core.CameraTypes
    cam.cameraType = tipos.OrthographicCameraType if ancho else tipos.PerspectiveCameraType
    cam.eye, cam.target = P3(*[v / 10 for v in ojo]), P3(*[v / 10 for v in objetivo])
    cam.upVector = adsk.core.Vector3D.create(0, 0, 1)
    if ancho:
        cam.viewExtents = ancho / 10
    else:
        cam.isFitView = True
    vp.camera = cam
    vp.refresh()


def generar(paso_pcb=None, documento=None):
    """Genera la maqueta completa. paso_pcb: STEP de la placa, con origen en su esquina inferior izquierda."""
    d = nuevo_diseno(documento)
    raiz = d.rootComponent
    piezas = zona_humeda(raiz)
    piezas.update(zona_consola(raiz))
    refs = referencias(raiz, piezas['consola'], paso_pcb)
    for n, v in cables(raiz).items():
        print(f'Cable {n}: {v:.0f} mm')
    fijaciones(raiz)
    liquidos(raiz)
    acabados(d)
    for c in d.allComponents:
        c.isOriginFolderLightBulbOn = False
    return d, piezas, refs


def run(_context):
    """Entrada de Fusion. La PCB se incluye si existe build/slc_pcb.step (ver README.md)."""
    paso = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build', 'slc_pcb.step')
    generar(paso if os.path.exists(paso) else None)

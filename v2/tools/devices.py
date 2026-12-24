"""Mapas de pines de los CI, comprobados con las hojas de datos en datasheets/revB/.

(nombre, tipo eléctrico). Los símbolos de varias unidades salen de la biblioteca 74xx de KiCad;
los de un solo cuerpo se generan desde esta tabla en gen_package_lib.py.
"""


def pins(values):
    return {str(k): tuple(v) for k, v in values.items()}


# (entradas..., salida) de cada compuerta, en el orden de las unidades A, B, C...
GATES = {
    'HC00': [(1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11)],
    'HC10': [(1, 2, 13, 12), (3, 4, 5, 6), (9, 10, 11, 8)],
    'HC20': [(1, 2, 4, 5, 6), (9, 10, 12, 13, 8)],
    'HC14': [(1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12)],
}
# Unidad con los pines de alimentación en el símbolo de KiCad
POWER_UNIT = {'HC00': 5, 'HC10': 4, 'HC20': 3, 'HC14': 7}
# El SN74HC20 no conecta los pines 3 y 11
SIN_CONEXION = {'HC20': ['3', '11']}

DEVICES = {
    # SN74HC175: cuatro D con Q y /Q, reloj y borrado comunes
    'HC175': pins({1: ('CLR_N', 'input'), 2: ('1Q', 'output'), 3: ('1Q_N', 'output'), 4: ('1D', 'input'),
                   5: ('2D', 'input'), 6: ('2Q_N', 'output'), 7: ('2Q', 'output'), 8: ('GND', 'power_in'),
                   9: ('CLK', 'input'), 10: ('3Q', 'output'), 11: ('3Q_N', 'output'), 12: ('3D', 'input'),
                   13: ('4D', 'input'), 14: ('4Q_N', 'output'), 15: ('4Q', 'output'), 16: ('VCC', 'power_in')}),
    # CD74HC238: decodificador 3 a 8 con salidas activas en alto
    'HC238': pins({1: ('A0', 'input'), 2: ('A1', 'input'), 3: ('A2', 'input'), 4: ('E1_N', 'input'),
                   5: ('E2_N', 'input'), 6: ('E3', 'input'), 7: ('Y7', 'output'), 8: ('GND', 'power_in'),
                   9: ('Y6', 'output'), 10: ('Y5', 'output'), 11: ('Y4', 'output'), 12: ('Y3', 'output'),
                   13: ('Y2', 'output'), 14: ('Y1', 'output'), 15: ('Y0', 'output'), 16: ('VCC', 'power_in')}),
    # SN74HC191: contador de 4 bits arriba/abajo con carga asíncrona. D/U alto cuenta hacia abajo.
    # MAX/MIN sube con la cuenta en 0 al contar hacia abajo, o en 15 al contar hacia arriba.
    'HC191': pins({15: ('A', 'input'), 1: ('B', 'input'), 10: ('C', 'input'), 9: ('D', 'input'),
                   11: ('LOAD_N', 'input'), 4: ('CTEN_N', 'input'), 5: ('D/U', 'input'), 14: ('CLK', 'input'),
                   3: ('QA', 'output'), 2: ('QB', 'output'), 6: ('QC', 'output'), 7: ('QD', 'output'),
                   12: ('MAX/MIN', 'output'), 13: ('RCO_N', 'output'), 8: ('GND', 'power_in'), 16: ('VCC', 'power_in')}),
    # CD4511B: BCD a 7 segmentos con salidas activas en alto; en blanco para códigos mayores que 9
    'CD4511': pins({7: ('A', 'input'), 1: ('B', 'input'), 2: ('C', 'input'), 6: ('D', 'input'),
                    3: ('LT_N', 'input'), 4: ('BL_N', 'input'), 5: ('LE', 'input'),
                    13: ('a', 'output'), 12: ('b', 'output'), 11: ('c', 'output'), 10: ('d', 'output'),
                    9: ('e', 'output'), 15: ('f', 'output'), 14: ('g', 'output'), 8: ('VSS', 'power_in'), 16: ('VDD', 'power_in')}),
    # CD74HCT4051: multiplexor analógico de 8 canales. Selectores con niveles TTL, para 3,3 V y 5 V.
    'HCT4051': pins({13: ('A0', 'input'), 14: ('A1', 'input'), 15: ('A2', 'input'), 12: ('A3', 'input'),
                     1: ('A4', 'input'), 5: ('A5', 'input'), 2: ('A6', 'input'), 4: ('A7', 'input'),
                     11: ('S0', 'input'), 10: ('S1', 'input'), 9: ('S2', 'input'), 6: ('E_N', 'input'), 7: ('VEE', 'input'),
                     3: ('COM', 'output'), 8: ('GND', 'power_in'), 16: ('VCC', 'power_in')}),
}
SIMBOLOS_KICAD = {'HC00': '74LS00', 'HC10': '74LS10', 'HC20': '74LS20', 'HC14': '74LS14'}
PARTS = {'HC00': 'SN74HC00N', 'HC10': 'SN74HC10N', 'HC20': 'SN74HC20N', 'HC14': 'SN74HC14N',
         'HC175': 'SN74HC175N', 'HC238': 'CD74HC238E', 'HC191': 'SN74HC191N', 'CD4511': 'CD4511BE', 'HCT4051': 'CD74HCT4051E'}
NOMBRES_SIMBOLO = {'HC00': '74HC00', 'HC10': '74HC10', 'HC20': '74HC20', 'HC14': '74HC14',
                   'HC175': '74HC175', 'HC238': '74HC238', 'HC191': '74HC191', 'CD4511': 'CD4511B', 'HCT4051': 'CD74HCT4051'}
# Canales del 4051 en orden, del 0 al 7
CANALES_4051 = [13, 14, 15, 12, 1, 5, 2, 4]

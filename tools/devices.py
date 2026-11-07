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
    # SN74HC161: contador ascendente de 4 bits con carga síncrona y RCO = ENT · (cuenta = 15)
    'HC161': pins({1: ('CLR_N', 'input'), 2: ('CLK', 'input'), 3: ('A', 'input'), 4: ('B', 'input'),
                   5: ('C', 'input'), 6: ('D', 'input'), 7: ('ENP', 'input'), 8: ('GND', 'power_in'),
                   9: ('LOAD_N', 'input'), 10: ('ENT', 'input'), 11: ('QD', 'output'), 12: ('QC', 'output'),
                   13: ('QB', 'output'), 14: ('QA', 'output'), 15: ('RCO', 'output'), 16: ('VCC', 'power_in')}),
}
SIMBOLOS_KICAD = {'HC00': '74LS00', 'HC10': '74LS10', 'HC20': '74LS20', 'HC14': '74LS14'}
PARTS = {'HC00': 'SN74HC00N', 'HC10': 'SN74HC10N', 'HC20': 'SN74HC20N', 'HC14': 'SN74HC14N',
         'HC175': 'SN74HC175N', 'HC238': 'CD74HC238E', 'HC161': 'SN74HC161N'}
NOMBRES_SIMBOLO = {'HC00': '74HC00', 'HC10': '74HC10', 'HC20': '74HC20', 'HC14': '74HC14',
                   'HC175': '74HC175', 'HC238': '74HC238', 'HC161': '74HC161'}

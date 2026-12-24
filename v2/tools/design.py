"""Fuente única de la revisión B: piezas, pines, redes y posición en la PCB.

Esquemático, PCB, BOM y validación se generan desde aquí. Nada se edita a mano en PCB/.

Lógica (A B C = estado; Init 000, Fill_1 001, Fill_2 011, Fill_3 010, Mix 110, Empty 111):
    DA = A·/(S7·L0) + S3·L2·/NI + S2·L3 + TEST
    DB = S1·L1 + B·/(S7·L0)
    DC = S0·START + /A·C·/(B·L2) + TZ + S7·/L0
Salidas: V1=S1, V2=S3, V3=S2, MX=S6, V0=S7 (Moore, como en EQUATIONS.txt).
STOP y el encendido borran el registro de forma asíncrona.
Los estados 100 y 101 no tienen salida activa y quedan retenidos con la alarma encendida hasta STOP.

Temporizador de 4 bits: el SN74HC191 cuenta hacia abajo de D a 0. Fuera de Mix, /LOAD = S6 = 0 mantiene D
cargado de forma asíncrona; en Mix cuenta. TZ = S6·(cuenta = 0), con MAX/MIN. El CD4511 muestra la cuenta en DS1:
de 0 a 9 en cifras; de 10 a 15 el display queda en blanco, como indica su hoja de datos.

Lectura con una ESP32 DevKit V1 en zócalo: dos CD74HCT4051 con selector común. Un divisor baja Z1 y Z2 a unos 3,2 V.
La ESP32 se alimenta por su USB, y J13 lleva I2C y 3,3 V para un OLED.
"""
import json
from pathlib import Path

from devices import CANALES_4051, DEVICES, GATES, NOMBRES_SIMBOLO, PARTS, SIN_CONEXION

PROYECTO = 'SequentialLiquidControl'
TITULO = 'Sequential Liquid Control'
REVISION = 'B'
FECHA = '2026-11-07'
COMPANIA = 'Tecnológico de Costa Rica - EL-3307 Diseño Lógico'
AUTORES = 'Maickol Fernández y Jordi Pérez'
ESTADOS = {0: 'Init', 1: 'Fill_1', 3: 'Fill_2', 2: 'Fill_3', 6: 'Mix', 7: 'Empty'}

PLACA = (99.8, 99.9)         # mm; sigue dentro de la categoría más barata de los fabricantes (≤100×100)
RADIO_ESQUINA = 3.0

ROOT_DIR = Path(__file__).resolve().parents[1]
_snap = ROOT_DIR / 'PCB/BOM/mouser_snapshot.json'
SNAPSHOT = json.loads(_snap.read_text())['parts'] if _snap.exists() else {}

# ------------------------------------------------------------------ catálogo
# MPN -> código de Mouser. Criterio: precio bajo y stock amplio en Mouser Costa Rica.
CATALOGO = {
    'SN74HC00N': '595-SN74HC00N', 'SN74HC10N': '595-SN74HC10N', 'SN74HC14N': '595-SN74HC14N',
    'SN74HC20N': '595-SN74HC20N', 'SN74HC175N': '595-SN74HC175N', 'CD74HC238E': '595-CD74HC238E',
    'SN74HC191N': '595-SN74HC191N', 'CD4511BE': '595-CD4511BE', 'CD74HCT4051E': '595-CD74HCT4051E',
    'NE555P': '595-NE555P', 'ULN2003AN': '595-ULN2003AN',
    'LM1117T-ADJ/NOPB': '926-LM1117T-ADJ/NOPB', 'MCP1702-5002E/TO': '579-MCP1702-5002E/TO',
    '1N5819': '821-1N5819', '1N4148': '512-1N4148',
    'PJ-202A': '490-PJ-202A', 'TB0011-350-02GR': '179-TB0011-350-02GR',
    'DS01C-254-L-08BE': '490-DS01C-254-L-08BE', '4606X-101-103LF': '652-4606X-1LF-10K',
    '4605X-101-103LF': '652-4605X-1LF-10K', 'SSK02-FPH-254-A15': '179-SSK02FPH254A15', '61300411121': '710-61300411121', 'K104K15X7RF53L2': '594-K104K15X7RF53L2',
    'FG18X5R1E475KRT06': '810-FG18X5R1E475KRT6',
    '860020374012': '710-860020374012', '860010372006': '710-860010372006', '860010372004': '710-860010372004',
    'CF14JT1K00': '708-CF14JT1K00', 'CF14JT10K0': '708-CF14JT10K0', 'CF14JT18K0': '708-CF14JT18K0', 'MFR-25FBF52-154K': '603-MFR-25FBF52-154K',
    'MFR-25FBF52-220R': '603-MFR-25FBF52-220R', 'MFR-25FBF52-820R': '603-MFR-25FBF52-820R',
    'LTL-4231': '859-LTL-4231', 'LTL-4221': '859-LTL-4221',
}
# Compras locales en CRCibernética: precio en USD sin IVA, leído de la página el 2026-11-06.
LOCALES = [
    dict(uso='Alimentación', nombre='9V Rechargeable Battery - 650mAh', sku='BAT-CB2734', cant=1, usd=12.95,
         stock='En stock', url='https://crcibernetica.com/9v-rechargeable-battery-650mah/',
         nota='8,4 V; 650 mAh; carga por USB C, cable no incluido; no publica química ni corriente máxima'),
    dict(uso='Conexión de la batería a J1', nombre='9V to Barrel Jack Adapter', sku='PRT-09518',
         cant=1, usd=5.95, stock='En stock', url='https://crcibernetica.com/9v-to-barrel-jack-adapter/',
         nota='Clip de 9 V con plug de 5,5 × 2,1 mm, centro positivo'),
    dict(uso='Display de la cuenta (DS1)', nombre='7-Segment Display 1-Digit - Common Cathode', sku='COM-CB0262', cant=1, usd=0.55,
         stock='En stock', url='https://www.crcibernetica.com/7-segment-display-1-digit-common-cathode/',
         nota='Cátodo común, el mismo de MUX7 (5101AS)'),
    dict(uso='Pantalla por I2C (J13)', nombre='.96" 128x64 OLED Display with I2C (White)', sku='LCD-CB0088', cant=1, usd=9.95,
         stock='En stock', url='https://crcibernetica.com/96-128x64-oled-display-with-i2c-white/',
         nota='SSD1306, 3-5 V; pines Gnd, Vcc, SCL y SDA'),
    dict(uso='Motor mezclador (MX, J9)', nombre='Small DC Motor 4.5-6V', sku='ROB-CB0244', cant=1, usd=1.25,
         stock='En stock', url='https://crcibernetica.com/small-dc-motor-4-5-6v/',
         nota='4,5–6 V; 70 mA sin carga, 250 mA con carga, 500 mA bloqueado'),
    dict(uso='Bombas V1, V2, V3 y V0 (J6, J7, J8, J10)', nombre='Mini Submersible Water Pump 3-6VDC', sku='COM-CB0833',
         cant=4, usd=2.49, stock='33 unidades', url='https://crcibernetica.com/mini-submersible-water-pump-3-6vdc/',
         nota='2,5–6 V; 400 mA máx. a 6 V; 100 L/h; cable de 20 cm'),
    dict(uso='Sensores de nivel L0, L1, L2 y L3 (J2…J5)', nombre='Side-mounted Liquid Level Switch', sku='COM-CB1592',
         cant=4, usd=5.95, stock='33 unidades', url='https://crcibernetica.com/side-mounted-liquid-level-switch/',
         nota='Contacto NA/NC según se invierta el flotador; cable de 40 cm'),
]

DATASHEET_URLS = {
    'SN74HC00N': 'https://www.ti.com/lit/ds/symlink/sn74hc00.pdf', 'SN74HC10N': 'https://www.ti.com/lit/ds/symlink/sn74hc10.pdf',
    'SN74HC14N': 'https://www.ti.com/lit/ds/symlink/sn74hc14.pdf', 'SN74HC20N': 'https://www.ti.com/lit/ds/symlink/sn74hc20.pdf',
    'SN74HC175N': 'https://www.ti.com/lit/ds/symlink/sn74hc175.pdf', 'CD74HC238E': 'https://www.ti.com/lit/ds/symlink/cd74hc238.pdf',
    'SN74HC191N': 'https://www.ti.com/lit/ds/symlink/sn74hc191.pdf', 'CD4511BE': 'https://www.ti.com/lit/ds/symlink/cd4511b.pdf',
    'CD74HCT4051E': 'https://www.ti.com/lit/ds/symlink/cd74hc4051.pdf', 'NE555P': 'https://www.ti.com/lit/ds/symlink/ne555.pdf',
    'ULN2003AN': 'https://www.ti.com/lit/ds/symlink/uln2003a.pdf', 'LM1117T-ADJ/NOPB': 'https://www.ti.com/lit/ds/symlink/lm1117.pdf',
    'MCP1702-5002E/TO': 'https://ww1.microchip.com/downloads/en/DeviceDoc/22008E.pdf',
    'TB0011-350-02GR': 'https://www.sameskydevices.com/product/resource/tb0011-350.pdf',
}

# ------------------------------------------------------------------ huellas
FP_R = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'
FP_C = 'Capacitor_THT:C_Disc_D3.8mm_W2.6mm_P2.50mm'
FP_CT = 'Capacitor_THT:C_Disc_D6.0mm_W4.4mm_P5.00mm'
FP_CP5 = 'Capacitor_THT:CP_Radial_D5.0mm_P2.00mm'
FP_CP8 = 'Capacitor_THT:CP_Radial_D8.0mm_P3.50mm'
FP_LED = 'LED_THT:LED_D3.0mm'
FP_J = 'LiquidMixer:Terminal_TB0011_350_02'
FP_JACK = 'LiquidMixer:BarrelJack_Horizontal'
FP_SW = 'Button_Switch_THT:SW_DIP_SPSTx08_Slide_9.78x22.5mm_W7.62mm_P2.54mm'
FP_DISPLAY = 'LiquidMixer:5101AS'
FP_HEADER = 'Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical'
FP_ZOCALO = 'LiquidMixer:ESP32_Zocalo'
FP_ZOCALO_DOBLE = 'LiquidMixer:ESP32_Zocalo_Doble'

PAGINAS = {
    'Alimentacion': 'Batería de 9 V, reguladores y desacople',
    'Entradas': 'Sensores, interruptores y filtros de entrada',
    'Maquina': 'Máquina de estados: registro, decodificador y lógica',
    'Tiempo': 'Reloj de 1 Hz, temporizador de mezcla y display de la cuenta',
    'Salidas': 'Etapa de potencia de bombas y motor',
    'Lectura': 'Multiplexores de lectura, ESP32 y OLED',
}

# ------------------------------------------------------------------ posiciones de la PCB (mm desde la esquina superior izquierda)
XC = [15.2 + 12.065 * k for k in range(5)]      # columna del pin 1 de cada CI
YB, YC, Y3 = 20.5, 42.2, 66.4                   # filas de CI (pin 1)
XU14 = 62.2                                     # U11 y U14 dejan sitio a la fila izquierda de la ESP32
YSW = 96.3                                      # fila inferior del DIP
XSW = 10.0                                      # deja libre el agujero de montaje H3
XRN = 8.7                                       # primer bit de las redes sobre el DIP
YRN = 84.5
YT_IZQ = 15.5                                   # primera bornera de sensor
YT_DER = 17.0                                   # primera bornera de carga
YRC = 46.4                                      # primer filtro de sensor
PASO_RC = 4.6
XT = PLACA[0] - 3.75                            # eje de las borneras de carga

PIEZAS = []


def component(ref, lib, valor, fp, nets, pcb, page, mpn=None, kind=None, notes='', **extra):
    part = SNAPSHOT.get(mpn, {}) if mpn else {}
    d = dict(ref=ref, lib=lib, valor=valor, fp=fp, pines={str(k): v for k, v in nets.items()}, pcb=pcb, page=page,
             mpn=mpn or '', kind=kind, notes=notes, manufacturer=part.get('Manufacturer', ''),
             mouser=CATALOGO.get(mpn, ''), datasheet=DATASHEET_URLS.get(mpn) or part.get('DataSheetUrl') or '',
             url=part.get('ProductDetailUrl', ''), **extra)
    PIEZAS.append(d)
    return d


def _ic(ref, kind, page, pcb):
    n = {'HC00': 14, 'HC10': 14, 'HC14': 14, 'HC20': 14, 'HC175': 16, 'HC238': 16, 'HC191': 16, 'CD4511': 16, 'HCT4051': 16}[kind]
    nets = {'7' if n == 14 else '8': 'GND', '14' if n == 14 else '16': '+5V'}
    return component(ref, 'LiquidMixer:' + NOMBRES_SIMBOLO[kind], PARTS[kind], f'Package_DIP:DIP-{n}_W7.62mm', nets, pcb,
                     page, PARTS[kind], kind=kind)


def _gate(ic, unit, *nets):
    """Conecta la compuerta `unit` (1=A) de un CI; el último nombre es la salida."""
    pins = GATES[ic['kind']][unit - 1]
    assert len(pins) == len(nets), (ic['ref'], unit, nets)
    for pin, net in zip(pins, nets):
        ic['pines'][str(pin)] = net


def _libre(ic, unit):
    """Compuerta sin usar: entradas a GND para que no floten, salida sin conectar."""
    for pin in GATES[ic['kind']][unit - 1][:-1]:
        ic['pines'][str(pin)] = 'GND'


# ------------------------------------------------------------------ CI lógicos
U2 = _ic('U2', 'HC175', 'Maquina', (XC[1], YC, 0))
U3 = _ic('U3', 'HC238', 'Maquina', (XC[3], YC, 0))
# Girado 180°: sus salidas quedan sobre las entradas del CD4511 y junto a U15
U4 = _ic('U4', 'HC191', 'Tiempo', (XC[2] + 7.62, YC + 17.78, 180))
U5 = _ic('U5', 'HC14', 'Entradas', (XC[0], YC, 0))
U6 = _ic('U6', 'HC00', 'Maquina', (XC[4], YB, 0))
U7 = _ic('U7', 'HC00', 'Maquina', (XC[0], YB, 0))
U8 = _ic('U8', 'HC00', 'Maquina', (XC[3], YB, 0))
U9 = _ic('U9', 'HC10', 'Maquina', (XC[2], YB, 0))
U10 = _ic('U10', 'HC20', 'Maquina', (XC[1], YB, 0))

# Registro de estado: A, B y C; el cuarto flip-flop no se usa
U2['pines'].update({'1': 'RESET_N', '2': 'A', '3': 'A_N', '4': 'DA', '5': 'DB', '6': 'B_N', '7': 'B', '9': 'CLK',
                    '10': 'C', '12': 'DC', '13': 'GND'})
# Decodificador: S4 y S5 no se usan, la alarma sale de A·/B
U3['pines'].update({'1': 'C', '2': 'B', '3': 'A', '4': 'GND', '5': 'GND', '6': '+5V', '7': 'S7_V0', '9': 'S6_MX',
                    '12': 'S3_V2', '13': 'S2_V3', '14': 'S1_V1', '15': 'S0'})
# Temporizador: mantiene D cargado fuera de Mix y cuenta hacia abajo en Mix. MAX/MIN sube con la cuenta en 0.
U4['pines'].update({'15': 'D0', '1': 'D1', '10': 'D2', '9': 'D3', '3': 'Q0', '2': 'Q1', '6': 'Q2', '7': 'Q3',
                    '4': 'GND', '5': '+5V', '11': 'S6_MX', '12': 'CUENTA_CERO', '14': 'CLK'})

# Disparadores de Schmitt de las entradas
for unidad, (raw, sal) in enumerate([('RAW_L0', 'L0'), ('RAW_L1', 'L1'), ('RAW_L2', 'L2'), ('RAW_L3', 'L3'),
                                     ('RAW_START', 'START'), ('RAW_STOP', 'RESET_N')], 1):
    _gate(U5, unidad, raw, sal)

# Lógica de estado siguiente, NAND-NAND
_gate(U6, 1, 'S7_V0', 'L0', 'EMPTY_DONE_N')          # /(S7·L0)
_gate(U6, 2, 'S1_V1', 'L1', 'FILL1_DONE_N')          # /(S1·L1)
_gate(U6, 3, 'B', 'EMPTY_DONE_N', 'KEEP_B_N')        # /(B·/(S7·L0))
_gate(U6, 4, 'FILL1_DONE_N', 'KEEP_B_N', 'DB')       # DB
_gate(U7, 1, 'A', 'EMPTY_DONE_N', 'KEEP_A_N')        # /(A·/(S7·L0))
_gate(U7, 2, 'S2_V3', 'L3', 'SET3_N')                # /(S2·L3)
_libre(U7, 3)
_libre(U7, 4)
_gate(U8, 1, 'B', 'L2', 'B_L2_N')                    # /(B·L2); al lado de U2
_gate(U8, 2, 'S7_V0', 'EMPTY_DONE_N', 'EMPTY_HOLD_N')  # /(S7·/L0)
_gate(U8, 3, 'S0', 'START', 'GO_N')                  # /(S0·START); al lado de U3
_gate(U8, 4, 'A', 'B_N', 'ALARM_N')                  # estado inválido: A·/B
_gate(U9, 1, 'NI_N', 'L2', 'S3_V2', 'SET2_N')        # /(S3·L2·/NI); NI_N en el pin más cercano a RN2
_gate(U9, 2, 'A_N', 'C', 'B_L2_N', 'FILL_C_N')       # /(/A·C·/(B·L2)): S1 y S3·/L2
_gate(U9, 3, 'S6_MX', 'CUENTA_CERO', 'CUENTA_CERO', 'TZ_N')  # /TZ = /(S6·(cuenta = 0))
_gate(U10, 1, 'KEEP_A_N', 'SET2_N', 'SET3_N', 'TEST_N', 'DA')
_gate(U10, 2, 'GO_N', 'FILL_C_N', 'TZ_N', 'EMPTY_HOLD_N', 'DC')

# ------------------------------------------------------------------ alimentación
component('J1', 'Connector:Barrel_Jack_Switch', 'PJ-202A 5.5x2.1mm', FP_JACK, {1: 'VBAT', 2: 'GND'}, (85.8, 12.1, 180),
          'Alimentacion', 'PJ-202A', notes='Batería por adaptador de clip, centro positivo. Pin 3 sin conexión.')
component('D1', 'Device:D_Schottky', '1N5819', 'Diode_THT:D_DO-41_SOD81_P7.62mm_Horizontal', {1: 'VIN', 2: 'VBAT'},
          (82.2, 7.2, 270), 'Alimentacion', '1N5819', notes='Protege contra inversión de polaridad')
component('C1', 'Device:C_Polarized', '470u', FP_CP8, {1: 'VIN', 2: 'GND'}, (77.85, 10.6, 180), 'Alimentacion', '860020374012')
component('U12', 'Regulator_Linear:LM317_TO-220', 'LM1117T-ADJ', 'Package_TO_SOT_THT:TO-220-3_Vertical',
          {1: 'ADJ', 2: 'VLOAD', 3: 'VIN'}, (75.5, 3.9, 0), 'Alimentacion', 'LM1117T-ADJ/NOPB',
          notes='VLOAD ≈ 5,96 V; baja caída para aprovechar la batería de 8,4 V. Pestaña = VLOAD.')
component('R1', 'Device:R', '220', FP_R, {1: 'VLOAD', 2: 'ADJ'}, (64.0, 2.1, 0), 'Alimentacion', 'MFR-25FBF52-220R')
component('R2', 'Device:R', '820', FP_R, {1: 'GND', 2: 'ADJ'}, (64.0, 5.25, 0), 'Alimentacion', 'MFR-25FBF52-820R')
component('C2', 'Device:C_Polarized', '100u', FP_CP5, {1: 'VLOAD', 2: 'GND'}, (67.0, 10.4, 0), 'Alimentacion', '860010372006')
component('D2', 'Device:D', '1N4148', 'Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal', {1: 'VIN_LOG', 2: 'VIN'},
          (52.9, 2.1, 0), 'Alimentacion', '1N4148', notes='Aísla la lógica de las caídas por arranque de los motores')
component('C3', 'Device:C_Polarized', '100u', FP_CP5, {1: 'VIN_LOG', 2: 'GND'}, (59.1, 6.9, 0), 'Alimentacion', '860010372006',
          notes='Más grande que C4 porque el display sube el consumo de la lógica')
component('U13', 'LiquidMixer:MCP1702-5002E-TO', 'MCP1702-5002E/TO', 'Package_TO_SOT_THT:TO-92_Inline_Wide',
          {1: 'GND', 2: 'VIN_LOG', 3: '+5V'}, (50.6, 7.6, 0), 'Alimentacion', 'MCP1702-5002E/TO',
          notes='TO-92 de 1,27 mm entre patas: abrirlas a 2,54 mm. 1 GND, 2 VIN, 3 VOUT')
component('C4', 'Device:C_Polarized', '47u', FP_CP5, {1: '+5V', 2: 'GND'}, (59.1, 12.7, 0), 'Alimentacion', '860010372004')
component('C5', 'Device:C', '100n', FP_C, {1: '+5V', 2: 'GND'}, (52.4, 12.4, 0), 'Alimentacion', 'K104K15X7RF53L2')

# Desacople de cada CI lógico, junto al pin de alimentación
DESACOPLE = {}
_n_c = 5


def _cap(n1, n2, pcb, page, mpn='K104K15X7RF53L2', valor='100n', fp=FP_C, lib='Device:C', notes=''):
    global _n_c
    _n_c += 1
    return component(f'C{_n_c}', lib, valor, fp, {1: n1, 2: n2}, pcb, page, mpn, notes=notes)


for _u in (U2, U3, U4, U5, U6, U7, U8, U9, U10):
    # U4 está girado: su alimentación queda abajo, y este condensador también sirve de cerca al VSS de U16
    _pos = (XC[2] + 2.56, Y3 - 3.2, 0) if _u is U4 else (_u['pcb'][0] + 2.56, _u['pcb'][1] - 3.25, 0)
    _c = _cap('+5V', 'GND', _pos, 'Alimentacion', notes='Desacople de ' + _u['ref'])
    DESACOPLE[_u['ref']] = _c['ref']

# ------------------------------------------------------------------ entradas
_nom = ['L0', 'L1', 'L2', 'L3']
_n_r = 2


def _res(valor, n1, n2, pcb, page, mpn=None, fp=FP_R, notes=''):
    global _n_r
    _n_r += 1
    mpn = mpn or {'1k': 'CF14JT1K00', '10k': 'CF14JT10K0', '18k': 'CF14JT18K0', '154k': 'MFR-25FBF52-154K'}[valor]
    return component(f'R{_n_r}', 'Device:R', valor, fp, {1: n1, 2: n2}, pcb, page, mpn, notes=notes)


# Borneras de sensor: cable hacia el borde izquierdo; encajan entre sí a 7 mm
for _k, _x in enumerate(_nom):
    component(f'J{_k + 2}', 'Connector_Generic:Conn_01x02', 'SENSOR ' + _x, FP_J, {1: 'CONTACT_' + _x, 2: 'GND'},
              (3.75, YT_IZQ + 7.0 * _k + 5.25, 90), 'Entradas', 'TB0011-350-02GR', etiqueta=_x)
# Serie de 1 kΩ: limita la descarga del filtro sobre el contacto y protege la entrada frente al cable externo
for _k, _x in enumerate(_nom):
    _y = YRC + PASO_RC * _k
    _res('1k', 'CONTACT_' + _x, 'RAW_' + _x, (1.9, _y, 0), 'Entradas')
    _cap('RAW_' + _x, 'GND', (12.2, _y, 90), 'Entradas')
component('RN1', 'Device:R_Network05', '10k x5', 'Resistor_THT:R_Array_SIP6',
          {1: '+5V', 2: 'RAW_L0', 3: 'RAW_L1', 4: 'RAW_L2', 5: 'RAW_L3'}, (2.2, 63.4, 270), 'Entradas', '4606X-101-103LF',
          notes='Un elemento queda sin usar')
# STOP cierra a +5 V: comparte la red de reset de encendido
_res('1k', 'STOP_SW', 'RAW_STOP', (5.3, 63.4, 0), 'Entradas')
_res('154k', 'RAW_STOP', 'GND', (5.3, 66.5, 0), 'Entradas', notes='Con C al riel forma el reset de encendido')
_cap('+5V', 'RAW_STOP', (5.3, 70.0, 0), 'Entradas', notes='Reset de encendido: arranca con RAW_STOP en alto')
# SW1: un interruptor une los pines k y 17-k. Las señales van en la fila superior, junto a RN2 y RN3.
# STOP y el tiempo cierran a +5 V; NI, START y TEST, a GND.
_sw1 = ['NI_N', 'RAW_START', 'STOP_SW', 'TEST_N', 'D0', 'D1', 'D2', 'D3']
_sw_nets = {}
for _k, _n in enumerate(_sw1, 1):
    _sw_nets[17 - _k] = _n
    _sw_nets[_k] = '+5V' if _k == 3 or _k >= 5 else 'GND'
component('SW1', 'Switch:SW_DIP_x08', 'CONTROL Y TIEMPO', FP_SW, _sw_nets, (XSW, YSW, 90), 'Entradas', 'DS01C-254-L-08BE')
# RN2: pull-up de NI, START y TEST. Un elemento queda sin usar.
component('RN2', 'Device:R_Network04', '10k x4', 'Resistor_THT:R_Array_SIP5', {1: '+5V', 3: 'NI_N', 4: 'RAW_START', 5: 'TEST_N'},
          (XRN - 5.08, YRN, 0), 'Entradas', '4605X-101-103LF', notes='Un elemento queda sin usar')
# RN3: pull-down de los bits de tiempo, alineados con SW1. Un elemento queda sin usar.
component('RN3', 'Device:R_Network05', '10k x5', 'Resistor_THT:R_Array_SIP6',
          {1: 'GND', 3: 'D3', 4: 'D2', 5: 'D1', 6: 'D0'}, (XRN + 22.86, YRN, 180), 'Entradas', '4606X-101-103LF', notes='Un elemento queda sin usar')

# ------------------------------------------------------------------ reloj
component('U1', 'Timer:NE555P', 'NE555P', 'Package_DIP:DIP-8_W7.62mm',
          {1: 'GND', 2: 'RC_TIME', 3: 'CLK', 4: '+5V', 5: 'CTRL555', 6: 'RC_TIME', 7: 'DISCH', 8: '+5V'},
          (87.0, 53.6, 0), 'Tiempo', 'NE555P')
_c = _cap('+5V', 'GND', (97.3, 54.0, 270), 'Alimentacion', notes='Desacople de U1')
DESACOPLE['U1'] = _c['ref']
_res('1k', '+5V', 'DISCH', (81.92, 53.5, 180), 'Tiempo')
_res('154k', 'DISCH', 'RC_TIME', (74.3, 56.6, 0), 'Tiempo', notes='Fija el periodo en 1 s con C de 4,7 uF')
_cap('RC_TIME', 'GND', (83.2, 60.6, 180), 'Tiempo', mpn='FG18X5R1E475KRT06', valor='4.7u', fp=FP_CT, notes='Cerámico ±10 %; fija el periodo sin calibrar')
_cap('CTRL555', 'GND', (94.0, 64.9, 180), 'Tiempo')
_res('1k', 'CLK', 'LED_CLK', (44.1, 94.0, 0), 'Tiempo')
component('D3', 'Device:LED', 'CLK', FP_LED, {1: 'GND', 2: 'LED_CLK'}, (56.5, 94.0, 180), 'Tiempo', 'LTL-4231', etiqueta='CLK')

# ------------------------------------------------------------------ salidas
_canales = [('V1', 'S1_V1', 'BOMBA 1', 'BOMBA1'), ('V2', 'S3_V2', 'BOMBA 2', 'BOMBA2'), ('V3', 'S2_V3', 'BOMBA 3', 'BOMBA3'),
            ('MX', 'S6_MX', 'MOTOR', 'MOTOR'), ('V0', 'S7_V0', 'VACIADO', 'SALIDA')]
_u11 = {8: 'GND', 9: 'VLOAD', 6: 'GND', 7: 'GND'}
for _k, (_x, _s, _t, _e) in enumerate(_canales):
    _u11[_k + 1] = _s
    _u11[16 - _k] = 'OUT_' + _x
component('U11', 'Transistor_Array:ULN2003A', 'ULN2003AN', 'Package_DIP:DIP-16_W7.62mm', _u11, (XU14, YC, 0), 'Salidas', 'ULN2003AN',
          notes='Darlington con diodos de rueda libre integrados; solo una salida activa a la vez')
for _k, (_x, _s, _t, _e) in enumerate(_canales):
    _y = YT_DER + 7.0 * _k
    component(f'J{_k + 6}', 'Connector_Generic:Conn_01x02', _t, FP_J, {1: 'VLOAD', 2: 'OUT_' + _x}, (XT, _y + 1.75, 270), 'Salidas',
              'TB0011-350-02GR', etiqueta=_x)
    _cap('VLOAD', 'OUT_' + _x, (78.7, _y + 5.1, 0), 'Salidas', notes='Filtra el ruido de escobillas de la carga ' + _x)
    _res('1k', 'VLOAD', 'LED_' + _x, (74.3, _y + 1.6, 0), 'Salidas')
    component(f'D{_k + 4}', 'Device:LED', _x, FP_LED, {1: 'OUT_' + _x, 2: 'LED_' + _x}, (86.7, _y + 3.5, 180), 'Salidas', 'LTL-4231', etiqueta=_x)
# Alarma: la salida NAND baja en estado inválido y enciende el LED rojo, alineado con los de las cargas
_res('1k', '+5V', 'LED_ALARM', (44.1, 88.2, 0), 'Maquina')
component('D9', 'Device:LED', 'ALARMA', FP_LED, {1: 'ALARM_N', 2: 'LED_ALARM'}, (56.5, 88.2, 180), 'Maquina', 'LTL-4221', etiqueta='ALARMA')

# ------------------------------------------------------------------ display de la cuenta
# El CD4511 va girado para que sus entradas queden junto al contador y sus salidas junto a las resistencias
U16 = _ic('U16', 'CD4511', 'Tiempo', (XC[2] + 7.62, Y3 + 17.78, 180))
U16['pines'].update({'7': 'Q0', '1': 'Q1', '2': 'Q2', '6': 'Q3', '3': '+5V', '4': '+5V', '5': 'GND', '13': 'SEG_A', '12': 'SEG_B',
                     '11': 'SEG_C', '10': 'SEG_D', '9': 'SEG_E', '15': 'SEG_F', '14': 'SEG_G'})
for _k, _s in enumerate('EDCBAGF'):
    _res('1k', 'DS_' + _s, 'SEG_' + _s, (29.58, 63.4 + 3.0 * _k, 0), 'Tiempo')
component('DS1', 'LiquidMixer:5101AS', '5101AS', FP_DISPLAY, {1: 'DS_E', 2: 'DS_D', 3: 'GND', 4: 'DS_C', 6: 'DS_B', 7: 'DS_A', 8: 'GND', 9: 'DS_F', 10: 'DS_G'},
          (16.8, 79.0, 90), 'Tiempo', notes='Cátodo común; se compra en CRCibernética. El punto decimal no se usa.')
_c = _cap('+5V', 'GND', (39.4, 87.4, 0), 'Alimentacion', notes='Desacople de U16')
DESACOPLE['U16'] = _c['ref']

# ------------------------------------------------------------------ lectura con una ESP32
# Selector común y una salida por multiplexor. Las señales salen de un driver, así que el 4051 no las carga.
CANALES = {'U14': ['S1_V1', 'S3_V2', 'S2_V3', 'S6_MX', 'S7_V0', 'ALARM_N', 'START', 'RESET_N'],
           'U15': ['L0', 'L1', 'L2', 'L3', 'Q0', 'Q1', 'Q2', 'Q3']}
for _ref, _xc, _z in (('U14', XU14, 'MON_Z1'), ('U15', XC[3], 'MON_Z2')):
    _u = _ic(_ref, 'HCT4051', 'Lectura', (_xc, Y3, 0))
    _u['pines'].update({'3': _z, '6': 'GND', '7': 'GND', '11': 'SEL0', '10': 'SEL1', '9': 'SEL2'})
    for _pin, _red in zip(CANALES_4051, CANALES[_ref]):
        _u['pines'][str(_pin)] = _red
    _c = _cap('+5V', 'GND', (_xc + 2.56, Y3 - 3.2, 0), 'Alimentacion', notes='Desacople de ' + _ref)
    DESACOPLE[_ref] = _c['ref']
# Divisor de 10 kΩ y 18 kΩ: baja Z1 y Z2 de 5 V a unos 3,2 V para la ESP32. Son valores altos para que las señales
# casi no se carguen y para limitar la corriente hacia la ESP32 si la placa está encendida y la ESP32 apagada.
_res('10k', 'MON_Z1', 'Z1', (86.72, 67.4, 180), 'Lectura')
_res('18k', 'Z1', 'GND', (79.1, 70.4, 0), 'Lectura')
_res('10k', 'MON_Z2', 'Z2', (86.72, 73.4, 180), 'Lectura')
_res('18k', 'Z2', 'GND', (79.1, 76.4, 0), 'Lectura')
# Serie de 1 kΩ en los selectores: la ESP32 va por USB y puede estar encendida con la placa apagada. Un selector en alto
# entraría a +5V por los diodos de protección del 4051; la serie limita esa corriente.
for _k, _y in enumerate((80.6, 83.6, 86.6)):
    _res('1k', f'ESP_S{_k}', f'SEL{_k}', (79.1, _y, 0), 'Lectura')
# RN4: pull-down de los selectores, junto a ellos, para que no floten sin ESP32 ni mientras arranca. Dos elementos quedan sin usar.
component('RN4', 'Device:R_Network05', '10k x5', 'Resistor_THT:R_Array_SIP6', {1: 'GND', 2: 'SEL0', 3: 'SEL1', 4: 'SEL2'}, (89.4, 78.06, 270), 'Lectura',
          '4606X-101-103LF', notes='Dos elementos quedan sin usar: esta red es más barata que una de tres')
# Zócalos de la ESP32 DevKit V1 de 30 pines, con el USB hacia el borde inferior. La separación entre filas cambia según
# el fabricante de la placa: la izquierda tiene dos columnas unidas, a 25,4 y a 22,86 mm de la derecha.
# VIN queda sin conectar: la ESP32 se alimenta por su USB.
component('J11', 'LiquidMixer:ESP32_Izq', 'ESP32 IZQ', FP_ZOCALO_DOBLE, {4: 'Z1', 5: 'Z2', 8: 'ESP_S0', 9: 'ESP_S1', 10: 'ESP_S2', 14: 'GND'},
          (72.65, 62.6, 0), 'Lectura', 'SSK02-FPH-254-A15', notes='Fila izquierda de la ESP32: D34, D35, D25, D26, D27 y GND. VIN sin conectar.')
component('J12', 'LiquidMixer:ESP32_Der', 'ESP32 DER', FP_ZOCALO, {2: 'SCL', 5: 'SDA', 14: 'GND', 15: '3V3'},
          (98.05, 62.6, 0), 'Lectura', 'SSK02-FPH-254-A15', notes='Fila derecha de la ESP32: D22, D21, GND y 3V3.')
# OLED por I2C: lo alimenta la salida de 3,3 V de la ESP32, que no toca ningún otro riel de la placa
component('J13', 'Connector_Generic:Conn_01x04', 'OLED I2C', FP_HEADER, {1: 'GND', 2: '3V3', 3: 'SCL', 4: 'SDA'},
          (59.6, 97.6, 90), 'Lectura', '61300411121', notes='GND, VCC, SCL y SDA, en el orden del OLED LCD-CB0088.')

# Serigrafía de cada pin de bornera: (x, y, texto, justificación)
BORNES = []
for _k, _x in enumerate(_nom):
    _y = YT_IZQ + 7.0 * _k
    BORNES.append((7.45, _y + 5.25, _x + (' VACIO' if _x == 'L0' else ' NIVEL'), 'left'))
    BORNES.append((7.45, _y + 1.75, _x + ' GND', 'left'))
for _k, (_x, _s, _t, _e) in enumerate(_canales):
    _y = YT_DER + 7.0 * _k
    BORNES.append((92.45, _y + 1.75, _e + ' +', 'right'))
    BORNES.append((92.45, _y + 5.25, _e + ' -', 'right'))
for _k, _x in enumerate(('GND', '3V3', 'SCL', 'SDA')):
    BORNES.append((59.6 + 2.54 * _k, 95.2, _x, None))
# Pines de referencia de los zócalos, para orientar la ESP32
# Señales que usa la lectura, en los pines D34, D35, D25, D26 y D27
BORNES += [(76.7, 62.6 + 2.54 * _k, _x, 'left') for _k, _x in ((3, 'Z1'), (4, 'Z2'), (7, 'S0'), (8, 'S1'), (9, 'S2'))]
BORNES += [(72.65, 60.4, 'EN', None), (76.7, 95.62, 'GND', 'left'), (76.7, 98.16, 'VIN', 'left'),
           (98.05, 60.5, 'D23', None), (96.2, 95.62, 'GND', 'right'), (96.2, 98.16, '3V3', 'right')]

# Agujeros de montaje
for _k, (_x, _y) in enumerate([(3.81, 3.81), (PLACA[0] - 3.81, 3.81), (3.81, PLACA[1] - 3.81), (92.6, PLACA[1] - 3.81)], 1):
    component(f'H{_k}', 'Mechanical:MountingHole', 'M3', 'MountingHole:MountingHole_3.2mm_M3', {}, (_x, _y, 0), 'Alimentacion')

# ------------------------------------------------------------------ comprobación de entradas
for _p in PIEZAS:
    if _p['kind'] in SIN_CONEXION:
        for _pin in SIN_CONEXION[_p['kind']]:
            assert _pin not in _p['pines']
    if _p['kind'] in DEVICES:
        for _pin, (_nm, _tp) in DEVICES[_p['kind']].items():
            assert _tp != 'input' or _pin in _p['pines'], ('Entrada flotante', _p['ref'], _pin)
    if _p['kind'] in GATES:
        for _g in GATES[_p['kind']]:
            for _pin in _g[:-1]:
                assert str(_pin) in _p['pines'], ('Compuerta incompleta', _p['ref'], _pin)

# Posición (x, y[, ángulo]) de las referencias en la serigrafía
ROTULOS = {}
for _p in PIEZAS:
    _r, (_x, _y, _a) = _p['ref'], _p['pcb']
    if _p['fp'] == FP_R:          # sobre el cuerpo de la resistencia
        ROTULOS[_r] = (_x + 3.81 if _a == 0 else _x - 3.81, _y)
    elif _p['fp'] == FP_LED and _a == 180:
        ROTULOS[_r] = (_x - 1.27, _y + 2.8)
    elif _p['fp'] == FP_C and _a == 0:
        # Los filtros de carga llevan la referencia a la izquierda, bajo la resistencia de su LED
        ROTULOS[_r] = (_x - 2.35, _y) if _p['notes'].startswith('Filtra') else (_x + 1.25, _y - 2.2)
    elif _p['fp'] == FP_J and _a == 270:
        ROTULOS[_r] = (_x, _y + 1.75)
    elif _p['fp'] == FP_J and _a == 90:
        ROTULOS[_r] = (_x, _y - 1.75)
for _u, _c in DESACOPLE.items():
    _x, _y, _ = next(p['pcb'] for p in PIEZAS if p['ref'] == _u)
    ROTULOS[_c] = (_x + 7.4, _y - 3.2)
_cpor = next(p['ref'] for p in PIEZAS if p['ref'].startswith('C') and set(p['pines'].values()) == {'+5V', 'RAW_STOP'})
_cctl = next(p['ref'] for p in PIEZAS if p['ref'].startswith('C') and 'CTRL555' in p['pines'].values())
_ct = next(p['ref'] for p in PIEZAS if p['ref'].startswith('C') and 'RC_TIME' in p['pines'].values())
ROTULOS.update({'J1': (92.2, 14.5), 'D1': (84.2, 5.3), 'C1': (76.2, 15.5), 'C2': (68.0, 13.9), 'C3': (61.9, 3.9), 'C4': (56.1, 14.9), 'C5': (53.65, 14.6),
                'U12': (84.9, 2.6), 'D2': (56.7, 3.95), 'U13': (49.0, 4.1), 'RN1': (2.2, 78.6), 'RN2': (9.0, 82.2), 'RN3': (31.6, 86.7), 'RN4': (92.0, 84.0), 'SW1': (31.2, 92.5, 90),
                'DS1': (18.0, 82.0), 'J11': (75.3, 60.4), 'J12': (95.1, 92.4), 'J13': (70.1, 97.6), 'U4': (XC[2] + 0.15, YC - 3.25), DESACOPLE['U4']: (XC[2] + 7.4, Y3 - 3.2), 'U16': (39.48, 63.15), 'U1': (84.9, 57.0), DESACOPLE['U1']: (97.3, 58.4), DESACOPLE['U16']: (37.0, 87.4),
                _cpor: (10.2, 70.0), _cctl: (89.2, 64.9), _ct: (80.7, 60.6), 'D9': (52.2, 91.05), 'D3': (52.2, 96.85)})

# Serigrafía de la cara inferior: ecuaciones de la máquina de estados, en la notación de sobrelínea de KiCad.
# validar_fisico.ecuaciones comprueba estas mismas fórmulas contra el circuito.
ECUACIONES = ('DA = A·~{S7·L0} + S3·L2·~{NI} + S2·L3 + TEST',
              'DB = S1·L1 + B·~{S7·L0}',
              'DC = S0·START + ~{A}·C·~{B·L2} + TZ + S7·~{L0}')

# Clases de red y retorno de las cargas: pista ancha fija en B.Cu de U11.8 a J1.2, además de los planos de GND
HIGH_CURRENT = {'VBAT', 'VIN', 'VLOAD'} | {'OUT_' + c[0] for c in _canales}
# 3V3 queda en Default (0,25 mm): solo alimenta el OLED, unos 20 mA. Va trazada a mano en PRE_SENAL.
POWER_LOGIC = {'+5V', 'VIN_LOG'}
# Sin pistas ni vías alrededor de los agujeros: cabeza de tornillo M3 de 5,5 mm o separador hexagonal de 5,8 mm entre puntas
RADIO_LIBRE_AGUJERO = 3.0
_x8, _y8 = XU14, YC + 17.78
_xr = 72.64     # entre U8/U11 y la columna de resistencias de los LED
_yr = 61.6      # entre U11 y el desacople de U14
_jx = 91.8      # pin 2 de J1
PRE_RUTEO = [(_x8, _y8, _x8, _yr), (_x8, _yr, 70.6, _yr), (70.6, _yr, _xr, 59.56), (_xr, 59.56, _xr, 16.9),
             (_xr, 16.9, _jx, 16.9), (_jx, 16.9, _jx, 12.1)]
ANCHO_RETORNO = 1.0
# El corredor izquierdo es estrecho y el autorruteador no siempre lo cierra: los cuatro sensores bajan por caminos fijos.
PRE_SENAL = [('CONTACT_L0', 'F.Cu', [(3.75, 20.75), (1.1, 23.4), (1.1, 45.6), (1.9, 46.4)]),
             ('CONTACT_L1', 'F.Cu', [(3.75, 27.75), (2.0, 29.5), (2.0, 43.0), (3.16, 44.2), (3.16, 49.74), (1.9, 51.0)]),
             ('CONTACT_L3', 'F.Cu', [(3.75, 41.75), (3.75, 58.35), (1.9, 60.2)]),
             ('CONTACT_L2', 'B.Cu', [(3.75, 34.75), (5.6, 36.6), (5.6, 53.75), (3.75, 55.6), (1.9, 55.6)]),
             # 3V3, de la ESP32 al OLED. Con la zona libre de H4, el autorruteador no la cierra. Va pegada al borde inferior,
             # bajo todos los pads, en una franja que ninguna otra red usa: 0,27 mm hasta los pads de J11 y 0,38 mm hasta el borde.
             ('3V3', 'B.Cu', [(62.14, 97.6), (62.14, 99.0), (62.54, 99.4), (96.81, 99.4), (98.05, 98.16)])]

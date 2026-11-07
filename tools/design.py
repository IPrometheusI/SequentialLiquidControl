"""Fuente única de la revisión B: piezas, pines, redes y posición en la PCB.

Esquemático, PCB, BOM y validación se generan desde aquí. Nada se edita a mano en kicad/.

Lógica (A B C = estado; Init 000, Fill_1 001, Fill_2 011, Fill_3 010, Mix 110, Empty 111):
    DA = A·/(S7·L0) + S3·L2·/NI + S2·L3 + /TEST
    DB = S1·L1 + B·/(S7·L0)
    DC = S0·START + /A·C·/(B·L2) + TZ + S7·/L0
Salidas: V1=S1, V2=S3, V3=S2, MX=S6, V0=S7 (Moore, como en EQUATIONS.txt).
STOP y el encendido borran el registro de forma asíncrona.
Los estados 100 y 101 no tienen salida activa y quedan retenidos con la alarma encendida hasta STOP.

Temporizador de 4 bits: el SN74HC161 cuenta hacia arriba desde 15 - D. Cada interruptor de tiempo en ON
pone un 0 en su entrada, así que el valor cargado ya es el complemento de D. RCO = TZ solo mientras dura Mix.
"""
import json
from pathlib import Path

from devices import DEVICES, GATES, NOMBRES_SIMBOLO, PARTS, SIN_CONEXION

PROYECTO = 'SequentialLiquidControl'
TITULO = 'Sequential Liquid Control'
REVISION = 'B'
FECHA = '2026-11-06'
COMPANIA = 'Tecnológico de Costa Rica - EL-3307 Diseño Lógico'
AUTORES = 'Maickol Fernández y Jordi Pérez'
ESTADOS = {0: 'Init', 1: 'Fill_1', 3: 'Fill_2', 2: 'Fill_3', 6: 'Mix', 7: 'Empty'}

PLACA = (97.8, 77.5)         # mm; sigue dentro de la categoría más barata de los fabricantes (≤100×100)
RADIO_ESQUINA = 3.0

ROOT_DIR = Path(__file__).resolve().parents[1]
_snap = ROOT_DIR / 'bom/mouser_snapshot.json'
SNAPSHOT = json.loads(_snap.read_text())['parts'] if _snap.exists() else {}

# ------------------------------------------------------------------ catálogo
# MPN -> código de Mouser. Criterio: precio bajo y stock amplio en Mouser Costa Rica.
CATALOGO = {
    'SN74HC00N': '595-SN74HC00N', 'SN74HC10N': '595-SN74HC10N', 'SN74HC14N': '595-SN74HC14N',
    'SN74HC20N': '595-SN74HC20N', 'SN74HC175N': '595-SN74HC175N', 'CD74HC238E': '595-CD74HC238E',
    'SN74HC161N': '595-SN74HC161N', 'NE555P': '595-NE555P', 'ULN2003AN': '595-ULN2003AN',
    'LM1117T-ADJ/NOPB': '926-LM1117T-ADJ/NOPB', 'MCP1702-5002E/TO': '579-MCP1702-5002E/TO',
    '1N5819': '821-1N5819', '1N4148': '512-1N4148',
    'PJ-202A': '490-PJ-202A', 'TB0011-350-02GR': '179-TB0011-350-02GR',
    'DS01C-254-L-08BE': '490-DS01C-254-L-08BE', '4606X-101-103LF': '652-4606X-1LF-10K',
    '4609X-101-103LF': '652-4609X-1LF-10K', 'K104K15X7RF53L2': '594-K104K15X7RF53L2',
    'FG18X5R1E475KRT06': '810-FG18X5R1E475KRT6',
    '860020374012': '710-860020374012', '860010372006': '710-860010372006', '860010372004': '710-860010372004',
    'CF14JT1K00': '708-CF14JT1K00', 'MFR-25FBF52-154K': '603-MFR-25FBF52-154K',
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
    'SN74HC161N': 'https://www.ti.com/lit/ds/symlink/sn74hc161.pdf', 'NE555P': 'https://www.ti.com/lit/ds/symlink/ne555.pdf',
    'ULN2003AN': 'https://www.ti.com/lit/ds/symlink/uln2003a.pdf', 'LM1117T-ADJ/NOPB': 'https://www.ti.com/lit/ds/symlink/lm1117.pdf',
    'MCP1702-5002E/TO': 'https://ww1.microchip.com/downloads/en/DeviceDoc/22008E.pdf',
    'TB0011-350-02GR': 'https://www.sameskydevices.com/product/resource/tb0011-350.pdf',
}

# ------------------------------------------------------------------ huellas
FP_RV = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P2.54mm_Vertical'
FP_C = 'Capacitor_THT:C_Disc_D3.8mm_W2.6mm_P2.50mm'
FP_CT = 'Capacitor_THT:C_Disc_D6.0mm_W4.4mm_P5.00mm'
FP_CP5 = 'Capacitor_THT:CP_Radial_D5.0mm_P2.00mm'
FP_CP8 = 'Capacitor_THT:CP_Radial_D8.0mm_P3.50mm'
FP_LED = 'LED_THT:LED_D3.0mm'
FP_J = 'LiquidMixer:Terminal_TB0011_350_02'
FP_JACK = 'LiquidMixer:BarrelJack_Horizontal'
FP_SW = 'Button_Switch_THT:SW_DIP_SPSTx08_Slide_9.78x22.5mm_W7.62mm_P2.54mm'

PAGINAS = {
    'Alimentacion': 'Batería de 9 V, reguladores y desacople',
    'Entradas': 'Sensores, interruptores y filtros de entrada',
    'Maquina': 'Máquina de estados: registro, decodificador y lógica',
    'Tiempo': 'Reloj de 1 Hz y temporizador de mezcla',
    'Salidas': 'Etapa de potencia de bombas y motor',
}

# ------------------------------------------------------------------ posiciones de la PCB (mm desde la esquina superior izquierda)
XC = [14.2 + 12.065 * k for k in range(5)]      # columna del pin 1 de cada CI
YB, YC = 20.5, 42.2                             # filas de CI (pin 1)
YSW = 75.2                                      # fila inferior del DIP
XSW = 21.6
YT_IZQ = 15.5                                   # primera bornera de sensor
YT_DER = 17.0                                   # primera bornera de carga
YRC = 46.4                                      # primer filtro de sensor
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
    n = {'HC00': 14, 'HC10': 14, 'HC14': 14, 'HC20': 14, 'HC175': 16, 'HC238': 16, 'HC161': 16}[kind]
    nets = {'7' if n == 14 else '8': 'GND', '14' if n == 14 else '16': '+5V'}
    return component(ref, 'LiquidMixer:' + NOMBRES_SIMBOLO[kind], PARTS[kind], f'Package_DIP:DIP-{n}_W7.62mm', nets, pcb,
                     page, PARTS[kind], kind=kind)


def _gate(ic, unit, *nets):
    """Conecta la compuerta `unit` (1=A) de un CI; el último nombre es la salida."""
    pins = GATES[ic['kind']][unit - 1]
    assert len(pins) == len(nets), (ic['ref'], unit, nets)
    for pin, net in zip(pins, nets):
        ic['pines'][str(pin)] = net


# ------------------------------------------------------------------ CI lógicos
U2 = _ic('U2', 'HC175', 'Maquina', (XC[1], YC, 0))
U3 = _ic('U3', 'HC238', 'Maquina', (XC[3], YC, 0))
U4 = _ic('U4', 'HC161', 'Tiempo', (XC[2], YC, 0))
U5 = _ic('U5', 'HC14', 'Entradas', (XC[0], YC, 0))
U6 = _ic('U6', 'HC00', 'Maquina', (XC[2], YB, 0))
U7 = _ic('U7', 'HC00', 'Maquina', (XC[3], YB, 0))
U8 = _ic('U8', 'HC00', 'Maquina', (XC[4], YB, 0))
U9 = _ic('U9', 'HC10', 'Maquina', (XC[1], YB, 0))
U10 = _ic('U10', 'HC20', 'Maquina', (XC[0], YB, 0))

# Registro de estado: A, B y C; el cuarto flip-flop no se usa
U2['pines'].update({'1': 'RESET_N', '2': 'A', '3': 'A_N', '4': 'DA', '5': 'DB', '6': 'B_N', '7': 'B', '9': 'CLK',
                    '10': 'C', '12': 'DC', '13': 'GND'})
# Decodificador: S4 y S5 no se usan, la alarma sale de A·/B
U3['pines'].update({'1': 'C', '2': 'B', '3': 'A', '4': 'GND', '5': 'GND', '6': '+5V', '7': 'S7_V0', '9': 'S6_MX',
                    '12': 'S3_V2', '13': 'S2_V3', '14': 'S1_V1', '15': 'S0'})
# Temporizador: carga 15 - D con PST y cuenta en Mix. RCO solo sube mientras ENT = S6, y es TZ.
U4['pines'].update({'1': '+5V', '2': 'CLK', '3': 'D_N0', '4': 'D_N1', '5': 'D_N2', '6': 'D_N3', '7': 'S6_MX', '9': 'PST_N', '10': 'S6_MX', '15': 'TZ'})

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
_gate(U7, 2, 'S2_V3', 'L3', 'LOAD3_N')               # /(S2·L3)
_gate(U7, 3, 'LOAD2_N', 'LOAD3_N', 'PST')            # PST
_gate(U7, 4, 'PST', 'PST', 'PST_N')                  # inversor hacia /LOAD del contador
_gate(U8, 1, 'S0', 'START', 'GO_N')                  # /(S0·START)
_gate(U8, 2, 'S7_V0', 'EMPTY_DONE_N', 'EMPTY_HOLD_N')  # /(S7·/L0)
_gate(U8, 3, 'B', 'L2', 'B_L2_N')                    # /(B·L2)
_gate(U8, 4, 'A', 'B_N', 'ALARM_N')                  # estado inválido: A·/B
_gate(U9, 1, 'S3_V2', 'L2', 'NI_N', 'LOAD2_N')       # /(S3·L2·/NI)
_gate(U9, 2, 'A_N', 'C', 'B_L2_N', 'FILL_C_N')       # /(/A·C·/(B·L2)): S1 y S3·/L2
_gate(U9, 3, 'TZ', 'TZ', 'TZ', 'TZ_N')               # inversor de TZ
_gate(U10, 1, 'KEEP_A_N', 'LOAD2_N', 'LOAD3_N', 'TEST_N', 'DA')
_gate(U10, 2, 'GO_N', 'FILL_C_N', 'TZ_N', 'EMPTY_HOLD_N', 'DC')

# ------------------------------------------------------------------ alimentación
component('J1', 'Connector:Barrel_Jack_Switch', 'PJ-202A 5.5x2.1mm', FP_JACK, {1: 'VBAT', 2: 'GND'}, (83.8, 12.1, 180),
          'Alimentacion', 'PJ-202A', notes='Batería por adaptador de clip, centro positivo. Pin 3 sin conexión.')
component('D1', 'Device:D_Schottky', '1N5819', 'Diode_THT:D_DO-41_SOD81_P7.62mm_Horizontal', {1: 'VIN', 2: 'VBAT'},
          (80.1, 7.2, 270), 'Alimentacion', '1N5819', notes='Protege contra inversión de polaridad')
component('C1', 'Device:C_Polarized', '470u', FP_CP8, {1: 'VIN', 2: 'GND'}, (75.65, 10.6, 180), 'Alimentacion', '860020374012')
component('U12', 'Regulator_Linear:LM317_TO-220', 'LM1117T-ADJ', 'Package_TO_SOT_THT:TO-220-3_Vertical',
          {1: 'ADJ', 2: 'VLOAD', 3: 'VIN'}, (73.3, 3.9, 0), 'Alimentacion', 'LM1117T-ADJ/NOPB',
          notes='VLOAD ≈ 5,96 V; baja caída para aprovechar la batería de 8,4 V. Pestaña = VLOAD.')
component('R1', 'Device:R', '220', FP_RV, {1: 'VLOAD', 2: 'ADJ'}, (66.8, 2.1, 0), 'Alimentacion', 'MFR-25FBF52-220R')
component('R2', 'Device:R', '820', FP_RV, {1: 'GND', 2: 'ADJ'}, (66.8, 5.25, 0), 'Alimentacion', 'MFR-25FBF52-820R')
component('C2', 'Device:C_Polarized', '100u', FP_CP5, {1: 'VLOAD', 2: 'GND'}, (65.8, 10.4, 0), 'Alimentacion', '860010372006')
component('D2', 'Device:D', '1N4148', 'Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal', {1: 'VIN_LOG', 2: 'VIN'},
          (55.4, 2.1, 0), 'Alimentacion', '1N4148', notes='Aísla la lógica de las caídas por arranque de los motores')
component('C3', 'Device:C_Polarized', '47u', FP_CP5, {1: 'VIN_LOG', 2: 'GND'}, (60.2, 6.9, 0), 'Alimentacion', '860010372004')
component('U13', 'LiquidMixer:MCP1702-5002E-TO', 'MCP1702-5002E/TO', 'Package_TO_SOT_THT:TO-92_Inline_Wide',
          {1: 'GND', 2: 'VIN_LOG', 3: '+5V'}, (52.2, 7.6, 0), 'Alimentacion', 'MCP1702-5002E/TO',
          notes='TO-92 de 1,27 mm entre patas: abrirlas a 2,54 mm. 1 GND, 2 VIN, 3 VOUT')
component('C4', 'Device:C_Polarized', '47u', FP_CP5, {1: '+5V', 2: 'GND'}, (60.2, 12.7, 0), 'Alimentacion', '860010372004')
component('C5', 'Device:C', '100n', FP_C, {1: '+5V', 2: 'GND'}, (54.0, 12.4, 0), 'Alimentacion', 'K104K15X7RF53L2')

# Desacople de cada CI lógico, junto al pin de alimentación
DESACOPLE = {}
_n_c = 5


def _cap(n1, n2, pcb, page, mpn='K104K15X7RF53L2', valor='100n', fp=FP_C, lib='Device:C', notes=''):
    global _n_c
    _n_c += 1
    return component(f'C{_n_c}', lib, valor, fp, {1: n1, 2: n2}, pcb, page, mpn, notes=notes)


for _u in (U2, U3, U4, U5, U6, U7, U8, U9, U10):
    _c = _cap('+5V', 'GND', (_u['pcb'][0] + 2.56, _u['pcb'][1] - 3.25, 0), 'Alimentacion', notes='Desacople de ' + _u['ref'])
    DESACOPLE[_u['ref']] = _c['ref']

# ------------------------------------------------------------------ entradas
_nom = ['L0', 'L1', 'L2', 'L3']
_n_r = 2


def _res(valor, n1, n2, pcb, page, mpn=None, fp=FP_RV, notes=''):
    global _n_r
    _n_r += 1
    mpn = mpn or {'1k': 'CF14JT1K00', '154k': 'MFR-25FBF52-154K'}[valor]
    return component(f'R{_n_r}', 'Device:R', valor, fp, {1: n1, 2: n2}, pcb, page, mpn, notes=notes)


# Borneras de sensor: cable hacia el borde izquierdo; encajan entre sí a 7 mm
for _k, _x in enumerate(_nom):
    component(f'J{_k + 2}', 'Connector_Generic:Conn_01x02', 'SENSOR ' + _x, FP_J, {1: 'CONTACT_' + _x, 2: 'GND'},
              (3.75, YT_IZQ + 7.0 * _k + 5.25, 90), 'Entradas', 'TB0011-350-02GR', etiqueta=_x)
# Serie de 1 kΩ: limita la descarga del filtro sobre el contacto y protege la entrada frente al cable externo
for _k, _x in enumerate(_nom):
    _y = YRC + 4.4 * _k
    _res('1k', 'CONTACT_' + _x, 'RAW_' + _x, (1.9, _y, 0), 'Entradas')
    _cap('RAW_' + _x, 'GND', (8.0, _y, 0), 'Entradas')
component('RN1', 'Device:R_Network05', '10k x5', 'Resistor_THT:R_Array_SIP6',
          {1: '+5V', 2: 'RAW_L0', 3: 'RAW_L1', 4: 'RAW_L2', 5: 'RAW_L3'}, (2.2, 63.4, 0), 'Entradas', '4606X-101-103LF',
          notes='Un elemento queda sin usar')
# STOP cierra a +5 V: comparte la red de reset de encendido
_res('1k', 'STOP_SW', 'RAW_STOP', (1.9, 67.0, 0), 'Entradas')
_res('154k', 'RAW_STOP', 'GND', (8.0, 67.0, 0), 'Entradas', notes='Con C al riel forma el reset de encendido')
_cap('+5V', 'RAW_STOP', (13.4, 67.0, 0), 'Entradas', notes='Reset de encendido: arranca con RAW_STOP en alto')
# SW1: un interruptor une los pines k y 17-k. Las señales van en la fila superior, junto a RN2.
_sw1 = ['NI_N', 'RAW_START', 'STOP_SW', 'TEST_N', 'D_N0', 'D_N1', 'D_N2', 'D_N3']
_sw_nets = {}
for _k, _n in enumerate(_sw1, 1):
    _sw_nets[17 - _k] = _n
    _sw_nets[_k] = '+5V' if _n == 'STOP_SW' else 'GND'
component('SW1', 'Switch:SW_DIP_x08', 'CONTROL Y TIEMPO', FP_SW, _sw_nets, (XSW, YSW, 90), 'Entradas', 'DS01C-254-L-08BE')
# RN2 alineada con la fila superior de SW1; el elemento de STOP queda sin usar
_rn2 = {1: '+5V', 2: 'NI_N', 3: 'RAW_START', 5: 'TEST_N', 6: 'D_N0', 7: 'D_N1', 8: 'D_N2', 9: 'D_N3'}
component('RN2', 'Device:R_Network08', '10k x8', 'Resistor_THT:R_Array_SIP9', _rn2, (XSW - 2.54, 63.4, 0), 'Entradas', '4609X-101-103LF',
          notes='El elemento alineado con STOP queda sin usar')

# ------------------------------------------------------------------ reloj
component('U1', 'Timer:NE555P', 'NE555P', 'Package_DIP:DIP-8_W7.62mm',
          {1: 'GND', 2: 'RC_TIME', 3: 'CLK', 4: '+5V', 5: 'CTRL555', 6: 'RC_TIME', 7: 'DISCH', 8: '+5V'},
          (46.5, 66.6, 0), 'Tiempo', 'NE555P')
_c = _cap('+5V', 'GND', (48.9, 63.35, 0), 'Alimentacion', notes='Desacople de U1')
DESACOPLE['U1'] = _c['ref']
_res('1k', '+5V', 'DISCH', (56.8, 66.6, 0), 'Tiempo')
_res('154k', 'DISCH', 'RC_TIME', (56.8, 69.8, 0), 'Tiempo', notes='Fija el periodo en 1 s con C de 4,7 uF')
_cap('RC_TIME', 'GND', (56.8, 73.9, 0), 'Tiempo', mpn='FG18X5R1E475KRT06', valor='4.7u', fp=FP_CT, notes='Cerámico ±10 %; fija el periodo sin calibrar')
_cap('CTRL555', 'GND', (62.6, 67.0, 0), 'Tiempo')
_res('1k', 'CLK', 'LED_CLK', (73.2, YT_DER + 43.1, 0), 'Tiempo')
component('D3', 'Device:LED', 'CLK', FP_LED, {1: 'GND', 2: 'LED_CLK'}, (80.6, YT_DER + 43.1, 180), 'Tiempo', 'LTL-4231', etiqueta='CLK')

# ------------------------------------------------------------------ salidas
_canales = [('V1', 'S1_V1', 'BOMBA 1', 'BOMBA1'), ('V2', 'S3_V2', 'BOMBA 2', 'BOMBA2'), ('V3', 'S2_V3', 'BOMBA 3', 'BOMBA3'),
            ('MX', 'S6_MX', 'MOTOR', 'MOTOR'), ('V0', 'S7_V0', 'VACIADO', 'SALIDA')]
_u11 = {8: 'GND', 9: 'VLOAD', 6: 'GND', 7: 'GND'}
for _k, (_x, _s, _t, _e) in enumerate(_canales):
    _u11[_k + 1] = _s
    _u11[16 - _k] = 'OUT_' + _x
component('U11', 'Transistor_Array:ULN2003A', 'ULN2003AN', 'Package_DIP:DIP-16_W7.62mm', _u11, (XC[4], YC, 0), 'Salidas', 'ULN2003AN',
          notes='Darlington con diodos de rueda libre integrados; solo una salida activa a la vez')
for _k, (_x, _s, _t, _e) in enumerate(_canales):
    _y = YT_DER + 7.0 * _k
    component(f'J{_k + 6}', 'Connector_Generic:Conn_01x02', _t, FP_J, {1: 'VLOAD', 2: 'OUT_' + _x}, (XT, _y + 1.75, 270), 'Salidas',
              'TB0011-350-02GR', etiqueta=_x)
    _cap('VLOAD', 'OUT_' + _x, (83.45, _y + 2.25, 270), 'Salidas', notes='Filtra el ruido de escobillas de la carga ' + _x)
    _res('1k', 'VLOAD', 'LED_' + _x, (73.2, _y + 3.5, 0), 'Salidas')
    component(f'D{_k + 4}', 'Device:LED', _x, FP_LED, {1: 'OUT_' + _x, 2: 'LED_' + _x}, (80.6, _y + 3.5, 180), 'Salidas', 'LTL-4231', etiqueta=_x)
# Alarma: la salida NAND baja en estado inválido y enciende el LED rojo, alineado con los de las cargas
_res('1k', '+5V', 'LED_ALARM', (73.2, YT_DER + 38.5, 0), 'Maquina')
component('D9', 'Device:LED', 'ALARMA', FP_LED, {1: 'ALARM_N', 2: 'LED_ALARM'}, (80.6, YT_DER + 38.5, 180), 'Maquina', 'LTL-4221', etiqueta='ALARMA')

# Serigrafía de cada pin de bornera: (x, y, texto, justificación)
BORNES = []
for _k, _x in enumerate(_nom):
    _y = YT_IZQ + 7.0 * _k
    BORNES.append((7.45, _y + 5.25, _x + (' VACIO' if _x == 'L0' else ' NIVEL'), 'left'))
    BORNES.append((7.45, _y + 1.75, _x + ' GND', 'left'))
for _k, (_x, _s, _t, _e) in enumerate(_canales):
    _y = YT_DER + 7.0 * _k
    BORNES.append((90.45, _y + 1.75, _e + ' +', 'right'))
    BORNES.append((90.45, _y + 5.25, _e + ' -', 'right'))

# Agujeros de montaje
for _k, (_x, _y) in enumerate([(3.81, 3.81), (PLACA[0] - 3.81, 3.81), (3.81, PLACA[1] - 3.81), (PLACA[0] - 3.81, PLACA[1] - 3.81)], 1):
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
            for _pin in _g:
                assert str(_pin) in _p['pines'], ('Compuerta incompleta', _p['ref'], _pin)

# Posición (x, y[, ángulo]) de las referencias en la serigrafía
ROTULOS = {}
for _p in PIEZAS:
    _r, (_x, _y, _a) = _p['ref'], _p['pcb']
    if _p['fp'] == FP_RV and _a == 0:
        ROTULOS[_r] = (_x + 1.27, _y - 2.2)
    elif _p['fp'] == FP_LED and _a == 180:
        ROTULOS[_r] = (_x - 1.27, _y + 2.8)
    elif _p['fp'] == FP_C and _a == 0:
        ROTULOS[_r] = (_x + 1.25, _y - 2.2)
    elif _p['fp'] == FP_J and _a == 270:
        ROTULOS[_r] = (_x, _y + 1.75)
    elif _p['fp'] == FP_J and _a == 90:
        ROTULOS[_r] = (_x, _y - 1.75)
for _u, _c in DESACOPLE.items():
    _x, _y, _ = next(p['pcb'] for p in PIEZAS if p['ref'] == _u)
    ROTULOS[_c] = (_x + 7.4, _y - 3.25)
_cpor = next(p['ref'] for p in PIEZAS if p['ref'].startswith('C') and set(p['pines'].values()) == {'+5V', 'RAW_STOP'})
_cctl = next(p['ref'] for p in PIEZAS if p['ref'].startswith('C') and 'CTRL555' in p['pines'].values())
_ct = next(p['ref'] for p in PIEZAS if p['ref'].startswith('C') and 'RC_TIME' in p['pines'].values())
_rstop = next(p['ref'] for p in PIEZAS if p['ref'].startswith('R') and set(p['pines'].values()) == {'STOP_SW', 'RAW_STOP'})
_rpor = next(p['ref'] for p in PIEZAS if p['ref'].startswith('R') and set(p['pines'].values()) == {'RAW_STOP', 'GND'})
_rb = next(p['ref'] for p in PIEZAS if p['ref'].startswith('R') and set(p['pines'].values()) == {'DISCH', 'RC_TIME'})
ROTULOS.update({'J1': (90.0, 14.5), 'D1': (82.0, 5.3), 'C1': (74.0, 15.5), 'C2': (66.8, 13.9), 'C3': (63.0, 3.9), 'C4': (57.2, 14.9), 'C5': (55.25, 14.6),
                'U12': (82.7, 2.6), 'D2': (55.1, 3.95), 'U13': (51.6, 4.1), 'R1': (64.9, 2.1, 90), 'R2': (64.9, 5.25, 90),
                'RN1': (17.0, 63.4, 90), 'RN2': (41.75, 63.4, 90), 'SW1': (18.25, 71.4, 90),
                _cpor: (14.65, 69.15), _rstop: (3.2, 69.15), _rpor: (9.3, 69.15), _cctl: (63.85, 69.2), _ct: (66.0, 73.9), _rb: (61.7, 70.4), 'D9': (82.75, 55.5), 'D3': (83.0, 61.85)})

# Clases de red y retorno de las cargas: pista ancha fija en B.Cu de U11.8 a J1.2, además de los planos de GND
HIGH_CURRENT = {'VBAT', 'VIN', 'VLOAD'} | {'OUT_' + c[0] for c in _canales}
POWER_LOGIC = {'+5V', 'VIN_LOG'}
_x8, _y8 = XC[4], YC + 17.78
_xr = 71.64     # entre U8/U11 y la columna de resistencias de los LED
_jx = 89.8      # pin 2 de J1
PRE_RUTEO = [(_x8, _y8, _x8, 62.3), (_x8, 62.3, _xr, 62.3), (_xr, 62.3, _xr, 16.9), (_xr, 16.9, _jx, 16.9), (_jx, 16.9, _jx, 12.1)]
ANCHO_RETORNO = 1.0

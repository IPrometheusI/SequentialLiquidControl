"""Simulador digital conectado por pines, con las redes del diseño o del netlist de KiCad.

Evalúa compuertas, decodificador, registro, contador, display y multiplexores con sus números de pin reales.
La parte analógica (filtros, reset, reloj, potencia) se comprueba aparte en validar_analogico.py.
"""
import copy

from devices import CANALES_4051, GATES
from sexp import parse


def tag(x, t):
    return [n for n in x if isinstance(n, list) and n and n[0] == t]


def physical_parts(path=None):
    import design
    parts = copy.deepcopy(design.PIEZAS)
    if path:
        doc = parse(open(path, encoding='utf8').read())[0]
        comps = tag(tag(doc, 'components')[0], 'comp')
        physical = {str(tag(c, 'ref')[0][1]): {} for c in comps}
        values = {str(tag(c, 'ref')[0][1]): str(tag(c, 'value')[0][1]) for c in comps}
        for n in tag(tag(doc, 'nets')[0], 'net'):
            net = str(tag(n, 'name')[0][1]).rsplit('/', 1)[-1]
            for pin in tag(n, 'node'):
                ref, num = str(tag(pin, 'ref')[0][1]), str(tag(pin, 'pin')[0][1])
                if ref in physical:
                    physical[ref][num] = net
        for p in parts:
            if p['ref'] not in physical:
                raise ValueError('Falta el componente ' + p['ref'])
            p['pines'] = physical[p['ref']]
            if p['kind'] and values[p['ref']] != p['valor']:
                raise ValueError('Componente activo inesperado ' + p['ref'])
    return parts


FF175 = [dict(d='4', q='2', nq='3'), dict(d='5', q='7', nq='6'), dict(d='12', q='10', nq='11'), dict(d='13', q='15', nq='14')]
ENTRADAS_191 = [15, 1, 10, 9]      # A, B, C, D
SALIDAS_191 = [3, 2, 6, 7]         # QA, QB, QC, QD
ENTRADAS_4511 = [7, 1, 2, 6]       # A, B, C, D
PINES_4511 = dict(a=13, b=12, c=11, d=10, e=9, f=15, g=14)
# Tabla de verdad del CD4511B: el 6 no lleva a y el 9 no lleva d. De 10 a 15, en blanco.
SEGMENTOS_4511 = {0: 'abcdef', 1: 'bc', 2: 'abdeg', 3: 'abcdg', 4: 'bcfg', 5: 'acdfg', 6: 'cdefg', 7: 'abc', 8: 'abcdefg', 9: 'abcfg'}


class Model:
    def __init__(self, parts):
        self.parts = parts
        self.chips = [p for p in parts if p['kind']]
        self.v = {'+5V': 1, 'GND': 0, 'VLOAD': 1}
        self.ff = next(p for p in self.chips if p['kind'] == 'HC175')
        self.cnt = next(p for p in self.chips if p['kind'] == 'HC191')
        self.q = [0, 0, 0, 0]      # registro de estado
        self.count = 0
        self.bcd = {}              # registro interno de cada CD4511
        # Entradas externas en su nivel lógico: contacto abierto, RAW alto
        self.external = {'RAW_L0': 1, 'RAW_L1': 1, 'RAW_L2': 1, 'RAW_L3': 1, 'RAW_START': 1, 'RAW_STOP': 0,
                         'NI_N': 1, 'TEST_N': 1, 'CLK': 0, 'SEL0': 0, 'SEL1': 0, 'SEL2': 0}
        for k in range(4):
            self.external['D' + str(k)] = 0
        self.settle()

    def pin(self, p, n):
        name = p['pines'].get(str(n))
        if name is None:
            raise ValueError(f"Entrada flotante {p['ref']}.{n}")
        return self.v.get(name, 0)

    def emit(self, p, n, value):
        name = p['pines'].get(str(n))
        if name:
            self.v[name] = int(bool(value))

    def settle(self):
        self.v.update(self.external)
        self.v['+5V'], self.v['GND'] = 1, 0
        for _ in range(60):
            before = dict(self.v)
            for p in self.chips:
                k = p['kind']
                g = lambda n: self.pin(p, n)
                e = lambda n, v: self.emit(p, n, v)
                if k in GATES:
                    for pins in GATES[k]:
                        a = [g(n) for n in pins[:-1]]
                        e(pins[-1], (not a[0]) if k == 'HC14' else not all(a))
                elif k == 'HC238':
                    enabled = g(6) and not g(4) and not g(5)
                    selected = g(1) + 2 * g(2) + 4 * g(3)
                    for i, n in enumerate([15, 14, 13, 12, 11, 10, 9, 7]):
                        e(n, enabled and i == selected)
                elif k == 'HC175':
                    if not g(1):
                        self.q = [0, 0, 0, 0]
                    for i, f in enumerate(FF175):
                        e(f['q'], self.q[i])
                        e(f['nq'], not self.q[i])
                elif k == 'HC191':
                    if not g(11):       # carga asíncrona: no espera al reloj
                        self.count = sum(g(n) << i for i, n in enumerate(ENTRADAS_191))
                    for i, n in enumerate(SALIDAS_191):
                        e(n, (self.count >> i) & 1)
                    limite = self.count == (0 if g(5) else 15)
                    e(12, limite)
                    e(13, not (limite and not g(4) and not g(14)))
                elif k == 'CD4511':
                    if not g(5):        # LE bajo: transparente; LE alto: retiene
                        self.bcd[p['ref']] = sum(g(n) << i for i, n in enumerate(ENTRADAS_4511))
                    encendidos = SEGMENTOS_4511.get(self.bcd.get(p['ref'], 15), '')
                    for seg, n in PINES_4511.items():
                        e(n, (not g(3)) or (g(4) and seg in encendidos))
                elif k == 'HCT4051':
                    canal = g(11) + 2 * g(10) + 4 * g(9)
                    e(3, (not g(6)) and g(CANALES_4051[canal]))
            if self.v == before:
                return
        raise RuntimeError('La lógica combinacional no converge')

    def set(self, **values):
        self.external.update(values)
        self.settle()

    def force(self, state, count=None):
        """Coloca el registro en un estado arbitrario, como lo haría una perturbación."""
        self.q = [(state >> 2) & 1, (state >> 1) & 1, state & 1, self.q[3]]
        if count is not None:
            self.count = count
        self.settle()

    def edge(self):
        """Flanco de subida: todos los registros toman sus entradas antes de que cambien."""
        self.set(CLK=0)
        before = dict(self.v)
        g = lambda p, n: before.get(p['pines'].get(str(n)), 0)
        if g(self.ff, 1):
            self.q = [g(self.ff, f['d']) for f in FF175]
        c = self.cnt
        if g(c, 11) and not g(c, 4):
            self.count = (self.count + (-1 if g(c, 5) else 1)) & 15
        self.set(CLK=1)
        return before

    @property
    def state(self):
        return (self.v.get('A', 0) << 2) | (self.v.get('B', 0) << 1) | self.v.get('C', 0)

    @property
    def next_state(self):
        return (self.v['DA'] << 2) | (self.v['DB'] << 1) | self.v['DC']

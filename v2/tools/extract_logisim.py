#!/usr/bin/env python3
"""Read the project's Logisim 2.7.1 gates, without modifying the originals.

Only the scalar gates used here are supported. Crossing wires join only when
one has an endpoint at the intersection, matching Logisim junction semantics.
Flip-flops are boundaries, never guessed combinational functions.
"""
from pathlib import Path
import collections
import json
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def point(s):
    return tuple(map(int, s.strip('()').split(',')))


class Circuit:
    def __init__(self, path, name):
        root = ET.parse(path).getroot()
        c = next(c for c in root.findall('circuit') if c.get('name') == name)
        self.components = [dict(name=x.get('name'), loc=point(x.get('loc')),
                                attrs={a.get('name'): a.get('val') for a in x.findall('a')})
                           for x in c.findall('comp')]
        self.defaults = {}
        for lib in root.findall('lib'):
            for tool in lib.findall('tool'):
                self.defaults[tool.get('name')] = {a.get('name'): a.get('val') for a in tool.findall('a')}
        wires = [(point(w.get('from')), point(w.get('to'))) for w in c.findall('wire')]
        pts = {p for w in wires for p in w}
        for x in self.components:
            pts.add(x['loc'])
            if x['name'].endswith('Gate'):
                pts.update(self.inputs(x))
        parent = {p:p for p in pts}

        def find(p):
            if parent[p] != p:
                parent[p] = find(parent[p])
            return parent[p]

        for a,b in wires:
            for p in pts:
                if ((a[0] == b[0] == p[0] and min(a[1],b[1]) <= p[1] <= max(a[1],b[1])) or
                    (a[1] == b[1] == p[1] and min(a[0],b[0]) <= p[0] <= max(a[0],b[0]))):
                    parent[find(p)] = find(a)
        self.net = {p:find(p) for p in pts}
        self.drivers = collections.defaultdict(list)
        self.pins = {}
        self.gates = []
        for x in self.components:
            if x['name'] == 'Pin':
                self.pins[x['attrs'].get('label') or str(x['loc'])] = x
                if x['attrs'].get('output') != 'true':
                    self.drivers[self.net[x['loc']]].append(x)
            elif x['name'].endswith('Gate') or x['name'] in ('Clock','D Flip-Flop','Constant'):
                self.drivers[self.net[x['loc']]].append(x)
                if x['name'].endswith('Gate'):
                    self.gates.append(x)
        self.ports = {str(x['loc']): [self.net[p] for p in self.inputs(x)] for x in self.gates}
        self.floating = [dict(gate=x['name'],loc=x['loc'],port=p) for x in self.gates
                         for p in self.inputs(x) if not self.drivers[self.net[p]]]
        self.multiple = {str(n):xs for n,xs in self.drivers.items() if len(xs)>1}

    def inputs(self,x):
        a = dict(self.defaults.get(x['name'],{})); a.update(x['attrs'])
        if a.get('facing','east') != 'east':
            raise ValueError('Unsupported facing')
        px,py = x['loc']
        if x['name'] == 'NOT Gate':
            return [(px-int(a.get('size',30)),py)]
        n = int(a.get('inputs',5)); width=int(a.get('size',50))
        # AbstractGate.getInputOffset; XOR has ten extra units of width.
        step = (10 if width<40 else 20 if width<60 or n<=2 else 30) if n<=3 else 10
        offsets = [step*(i-n//2) for i in range(n)]
        if n%2 == 0:
            offsets = [step*(i-n//2) if i<n//2 else step*(i-n//2+1) for i in range(n)]
        if x['name']=='XOR Gate':width+=10
        return [(px-width,py+dy) for dy in offsets]

    def evaluate(self, values, include_unnamed=False, extra_ports=None):
        cache={}
        active=set()
        def get(n):
            if n in cache:return cache[n]
            if n in active:raise ValueError('Combinational cycle')
            active.add(n)
            ds=self.drivers[n]
            if len(ds)!=1:raise ValueError(f'Expected one driver at {n}: {ds}')
            x=ds[0];name=x['name']
            if name=='Pin':
                v=values[x['attrs'].get('label') or str(x['loc'])]
            elif name=='Constant':v=int(x['attrs'].get('value','0x1'),0)
            elif name=='D Flip-Flop':v=values[f'Q@{x["loc"][0]},{x["loc"][1]}']
            elif name.endswith('Gate'):
                args=[get(self.net[p]) for p in self.inputs(x)]
                if name=='NOT Gate':v=not args[0]
                elif name=='AND Gate':v=all(args)
                elif name=='OR Gate':v=any(args)
                elif name=='XOR Gate':v=sum(args)%2
                else:raise ValueError(name)
            else:raise ValueError(f'Sequential boundary: {name} at {x["loc"]}')
            active.remove(n);cache[n]=int(v);return int(v)
        out={k:get(self.net[x['loc']]) for k,x in self.pins.items()
             if x['attrs'].get('output')=='true' and (include_unnamed or x['attrs'].get('label'))}
        for k,p in (extra_ports or {}).items():out[k]=get(self.net[p])
        return out


if __name__=='__main__':
    c=Circuit(ROOT.parent/'v1/simulacion/STATE_MACHINE_V5.circ','STATE_MACHINE_V4')
    report=dict(gates=len(c.gates),floating=c.floating,multiple_drivers=c.multiple,
                pins={k:dict(net=c.net[x['loc']],**x) for k,x in c.pins.items()})
    out=ROOT/'build/sources/logisim_connectivity.json'
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(gates=len(c.gates),floating=c.floating,multiple_drivers=c.multiple),indent=2))
    print(c.evaluate(dict(L0=0,L1=0,L2=0,L3=0,NI=0,START=0,STOP=0,TZ=0,A=0,B=0,C=0,D=0,
                          **{'Q@840,920':0,'Q@840,1060':0,'Q@840,1190':0})))

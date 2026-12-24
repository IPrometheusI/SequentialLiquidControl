#!/usr/bin/env python3
"""Exhaustively check the original binary Logisim timer's actual gate wiring."""
import json
from extract_logisim import Circuit, ROOT


def validate():
    c=Circuit(ROOT.parent/'v1/simulacion/Temporizador.circ','main')
    ff=sorted([x['loc'] for x in c.components if x['name']=='D Flip-Flop'], key=lambda p:p[1])
    data=[(700,290),(700,520),(700,730),(700,930),(690,1130),(700,1340),(700,1560)]
    ports={str(k):(p[0]-40,p[1]+20) for k,p in enumerate(ff)}
    failures=[];cases=0;failure_count=0;carry_values=set()
    for load in (0,1):
        for count in (0,1):
            for q in range(128):
                for d in range(128):
                    vals={str(p):(d>>k)&1 for k,p in enumerate(data)}
                    vals.update({'(520, 130)':load,'(520, 220)':count})
                    vals.update({f'Q@{p[0]},{p[1]}':(q>>k)&1 for k,p in enumerate(ff)})
                    out=c.evaluate(vals,include_unnamed=True,extra_ports=ports)
                    n=sum(out[str(k)]<<k for k in range(7))
                    expected=d if load else max(0,q-1) if count else q
                    # Carry-out of the subtractor is not a zero detector.
                    carry=out['(1500, 1740)']
                    carry_values.add(carry)
                    if n!=expected:
                        failure_count+=1
                        if len(failures)<8:failures.append(dict(load=load,count=count,q=q,d=d,actual=n,expected=expected,carry=carry))
                    cases+=1
    report=dict(cases=cases,failure_count=failure_count,failures=failures,gates=len(c.gates),
                floating=c.floating,multiple_drivers=c.multiple,
                carry_values=sorted(carry_values),
                semantics='Parallel LOAD has priority. COUNT subtracts one and saturates at zero. CARRY is always zero because underflow is inhibited. It cannot serve as TZ; add an explicit Q==0 detector.',
                boundary='Flip-flop output values are injected; this validates the combinational next-value network, not analog timing.')
    (ROOT/'build/sources/timer_audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(f'Timer: {cases} combinations; {failure_count} failures; {len(c.floating)} floating gate inputs; CARRY values {sorted(carry_values)}')
    if failures or c.floating or c.multiple:raise SystemExit(1)
    return report


if __name__=='__main__':validate()

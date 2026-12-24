#!/usr/bin/env python3
"""Independent state-diagram oracle vs literal equations and Logisim wiring."""
import itertools
import json
import re
from pathlib import Path
from extract_logisim import Circuit

ROOT=Path(__file__).resolve().parents[1]
INPUTS=('L0','L1','L2','L3','NI','START','STOP','TZ')
STATES={0:'Init',1:'Fill_1',3:'Fill_2',2:'Fill_3',6:'Mix',7:'Empty'}


def expression(text, values):
    tokens=re.findall(r'\w+|[!()+]',text)
    pos=0
    def atom():
        nonlocal pos
        t=tokens[pos];pos+=1
        if t=='!':return not atom()
        if t=='(':
            v=disjunction()
            if tokens[pos]!=')':raise ValueError(text)
            pos+=1;return v
        return bool(values[t])
    def conjunction():
        nonlocal pos
        v=True
        while pos<len(tokens) and tokens[pos] not in ('+',')'):
            a=atom();v=v and a
        return v
    def disjunction():
        nonlocal pos
        v=conjunction()
        while pos<len(tokens) and tokens[pos]=='+':
            pos+=1;a=conjunction();v=v or a
        return v
    v=disjunction()
    if pos!=len(tokens):raise ValueError(text)
    return int(v)


def read_equations():
    return dict(re.findall(r'^(\w+)\s*=\s*(.+)$',(ROOT.parent/'v1/simulacion/EQUATIONS.txt').read_text(),re.M))


def oracle(state,i,blank_stop=False):
    # Transcribed independently from Figure 1 of the assignment.
    if i['STOP']:n=0
    elif state==0:n=1 if i['START'] else 0
    elif state==1:n=3 if i['L1'] else 1
    elif state==3:n=(2 if i['NI'] else 6) if i['L2'] else 3
    elif state==2:n=6 if i['L3'] else 2
    elif state==6:n=7 if i['TZ'] else 6
    elif state==7:n=0 if i['L0'] else 7
    else:n=0
    run=not (blank_stop and i['STOP'])
    return dict(DA=(n>>2)&1,DB=(n>>1)&1,DC=n&1,
                V0=int(run and state==7),V1=int(run and state==1),
                V2=int(run and state==3),V3=int(run and state==2),MX=int(run and state==6),
                TM=int(not i['STOP'] and state==6 and not i['TZ']),
                PST=int(not i['STOP'] and ((state==3 and i['L2'] and not i['NI']) or (state==2 and i['L3']))))


def validate():
    c=Circuit(ROOT.parent/'v1/simulacion/STATE_MACHINE_V5.circ','STATE_MACHINE_V4')
    equations=read_equations();diff_eq=[];diff_circ=[];stop_unsafe=[]
    count=0
    for state in range(8):
        for bits in itertools.product((0,1),repeat=len(INPUTS)):
            i=dict(zip(INPUTS,bits));i.update(A=state>>2,B=(state>>1)&1,C=state&1,D=0)
            eq={k:expression(v,i) for k,v in equations.items()}
            expected=oracle(state,i)
            src=c.evaluate(dict(i,**{'Q@840,920':i['A'],'Q@840,1060':i['B'],'Q@840,1190':i['C']}))
            for k in expected:
                if eq[k]!=expected[k]:diff_eq.append(dict(state=state,inputs=i,output=k,actual=eq[k],expected=expected[k]))
                if src[k]!=eq[k]:diff_circ.append(dict(state=state,inputs=i,output=k,actual=src[k],expected=eq[k]))
            if i['STOP'] and any(eq[k] for k in ['V0','V1','V2','V3','MX']):stop_unsafe.append(state)
            count+=1
    report=dict(cases=count,equations_vs_diagram=dict(mismatches=len(diff_eq),examples=diff_eq[:8]),
                logisim_vs_equations=dict(mismatches=len(diff_circ),examples=diff_circ[:8]),
                connectivity=dict(gates=len(c.gates),floating=c.floating,multiple_drivers=c.multiple),
                findings=[dict(id='STOP_SYNC',cases=len(stop_unsafe),states=sorted(set(stop_unsafe)),
                               detail='Outputs remain active until state clock/reset; source is synchronous.'),
                          dict(id='ALARM_MISSING',states=[4,5],detail='Assignment requires invalid-state indication; no alarm output in equations/Logisim.'),
                          dict(id='MAIN_EMPTY',detail='Logisim main is empty; active design is STATE_MACHINE_V4 despite filename V5.'),
                          dict(id='TIMER_ALTERNATIVES',detail='TEMPO_EQUATIONS describes E0..E7 one-hot signals; Temporizador.circ instead has seven binary FFs. Not interchangeable.')])
    out=ROOT/'build/sources/logic_audit.json';out.write_text(json.dumps(report,indent=2)+'\n')
    print(f'Original: {count} input/state combinations; equations/diagram {len(diff_eq)} differences; Logisim/equations {len(diff_circ)} differences')
    print(f'Original: {len(c.gates)} gates, {len(c.floating)} floating gate inputs, {len(c.multiple)} multiple-driver nets')
    print(f'STOP asserted: {len(stop_unsafe)} combinations keep an actuator output high until next clock')
    return report


if __name__=='__main__':
    r=validate()
    if r['equations_vs_diagram']['mismatches'] or r['logisim_vs_equations']['mismatches']:raise SystemExit(1)

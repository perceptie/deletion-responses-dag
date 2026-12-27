"""Check the one-loss directed chain criterion for G1 and tiny grids.

Run python3 -B check_grid_cover.py ROOT from the analysis package.
"""
from collections import Counter,defaultdict
from itertools import product
import csv
from pathlib import Path
import sys
if not __debug__:
    raise SystemExit("Run with assertions enabled")
from check_corridors import models,digest

def criterion(n,edges,marks):
    # The endpoints of edges use a topological vertex numbering.
    incoming={}
    used=set()
    for e,(s,t) in enumerate(edges):
        if e in marks:
            continue
        if s in used or t in incoming:
            return False
        incoming[t]=s
        used.add(s)
    label=[]
    for v in range(n):
        label.append(label[incoming[v]] if v in incoming else v)
    cross=set()
    for e in marks:
        a,b=edges[e]
        u,v=label[a],label[b]
        if u==v or (u,v) in cross:
            return False
        cross.add((u,v))
    q=n-len(incoming)
    assert q==len(set(label)) and len(cross)==len(marks)<=q*(q-1)
    if q>=3:
        assert len({(min(s,t),max(s,t)) for s,t in cross})<=3*q-6
    return True

def incidence(w,h,diagonal):
    arcs=[]
    for y,x in product(range(h),range(w)):
        u=y*w+x
        if x+1<w:arcs.append((u,u+1))
        if y+1<h:arcs.append((u,u+w))
        if u in diagonal:arcs.append((u,u+w+1))
    return arcs

def all_paths(n,edges):
    masks=[[] for _ in range(n)]
    masks[0].append(0)
    for j,(s,t) in enumerate(edges):
        masks[t].extend(b|(1<<j) for b in masks[s])
    return masks[-1]

def unambiguous(paths,mask):
    # A surviving set determines the record on a DAG. Emit the unaltered
    # trace and each record obtained by deleting exactly one label.
    records=set()
    for path in paths:
        trace=mask&path
        if trace in records:return False
        records.add(trace)
        left=trace
        while left:
            bit=left & -left
            left-=bit
            word=trace^bit
            if word in records:return False
            records.add(word)
    return True

def tiny():
    for w,h in ((2,2),(2,3),(3,2),(3,3)):
        grid=Counter()
        cells=[w*y+x for y in range(h-1) for x in range(w-1)]
        n=w*h
        for toggles in product((False,True),repeat=len(cells)):
            arcs=incidence(w,h,{v for v,b in zip(cells,toggles) if b})
            paths=all_paths(n,arcs)
            e=len(arcs)
            c=e-n+1
            best=e+1
            for mask in range(1<<e):
                accepted=unambiguous(paths,mask)
                marked={i for i in range(e) if mask&(1<<i)}
                assert accepted==criterion(n,arcs,marked),(arcs,marked)
                grid['masks']+=1
                if accepted:
                    grid['accepted']+=1
                    best=min(best,len(marked))
            assert best<=e
            if c>=2:assert 5*best>=6*(c+1)
            if (w,h)==(3,3) and not any(toggles):
                assert best==6
                central={a for a in arcs if 4 in a}
                for source,ok in (((0,1),False),((0,3),True)):
                    edges=central|{source,(7,8)}
                    marks={arcs.index(a) for a in edges}
                    assert len(marks)==6
                    assert unambiguous(paths,sum(1<<j for j in marks))==ok
                    for v in cells:
                        assert {(v,v+1),(v+1,v+4)}<=edges or {(v,v+3),(v+3,v+4)}<=edges
                print('Plain 3 x 3 grid: minimum',best,'moving the source mark from east to north restores identification.')
        print(w,h,'diagonal sets',2**len(cells),'masks',grid['masks'],'accepted',grid['accepted'])

def sampled():
    root=Path(sys.argv[1])
    with (root/'corridor_case_study'/'instances.csv').open() as f:
        refs={row['id']:row for row in csv.DictReader(f) if row['family']=='G1'}
    shortfall={}
    checked=0
    outcomes=Counter()
    for case in models.cases():
        family,i,eta,rep,theta,policy=case
        if family!='G1':continue
        n,graph,*_=models.generate(case)
        arcs=[(s,t) for s,t,_ in graph]
        marked={j for j,(_,_,b) in enumerate(graph) if b}
        row=refs[models.case_key(case)]
        assert digest(n,arcs,marked)==row['graph_sha256']
        c=len(arcs)-n+1
        assert c==int(row['b']) and c>=2
        m=len(marked)
        valid=criterion(n,arcs,marked)
        assert valid==(int(row['x1'])==1)
        if valid:assert 5*m>=6*(c+1)
        outcomes[policy,valid]+=1
        if policy!='bernoulli':
            deficit=(6*(c+1)+4)//5-m
            assert shortfall.setdefault((i,eta,rep),deficit)==deficit>0
        checked+=1
    assert checked==len(refs)
    assert len(shortfall)==sum(r['placement']=='path-priority' for r in refs.values())
    print('G1 agreement with recorded H1:',checked,sorted(outcomes.items()))
    print('Paired budgets, range of the shortfall against the planar bound',
          len(shortfall),min(shortfall.values()),max(shortfall.values()))
if __name__=='__main__':
    tiny()
    sampled()

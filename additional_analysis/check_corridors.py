"""Reconstruct G2 at the quoted snapshot. No solver or convolution is called.
Compute one-loss responses from the arm counts and compare every stored
affine piece, both coordinates and the hashes of the reconstructed layouts.
Usage: python3 -B check_corridors.py EXPORT
"""
from collections import Counter,defaultdict
import csv
import gzip
import hashlib
import json
from fractions import Fraction as F
from math import prod
from pathlib import Path
import sys

if not __debug__:
    raise SystemExit("Run with assertions enabled")
root=Path(sys.argv[1]).resolve()
road=root/"corridor_case_study"
sys.path.insert(0,str(road))
import models

def digest(n,arcs,marks):
    raw=f"{n} {len(arcs)}\n"+"".join(f"{u} {v} {int(i in marks)}\n" for i,(u,v) in enumerate(arcs))
    return hashlib.sha256(raw.encode()).hexdigest()

def bundles(n,arcs):
    # The numbered vertices of each bundle form a contiguous interval.
    # Compute the cut vertices by counting all paths touching each vertex.
    outgoing=[[] for _ in range(n)]
    forward=[1]+[0]*(n-1)
    backward=[0]*(n-1)+[1]
    for i,(u,v) in enumerate(arcs):
        assert u<v
        outgoing[u].append((v,i))
        forward[v]+=forward[u]
    for u,v in reversed(arcs):
        backward[u]+=backward[v]
    backbone=[v for v in range(n) if forward[v]*backward[v]==forward[-1]]
    legs=[]
    for s,t in zip(backbone,backbone[1:]):
        group=[]
        for v,idx in outgoing[s]:
            arm=[idx]
            while v!=t:
                ((v,idx),)=outgoing[v]
                arm.append(idx)
            group.append(tuple(arm))
        legs.append(sorted(group,key=lambda a:(len(a),a)))
    assert sorted(i for g in legs for a in g for i in a)==list(range(len(arcs)))
    assert prod(map(len,legs))==forward[-1]
    return legs

def statistics(groups,marks):
    z=[]; o=[]
    for g in groups:
        c=Counter(sum(i in marks for i in arm) for arm in g)
        z.append(c[0]);o.append(c[1])
    A=prod(max(n,1) for n in z)
    shift=sum((A//n)*s for n,s in zip(z,o) if n)
    constant=A*max([0]+[s for n,s in zip(z,o) if not n])
    return A,shift,constant

def verify_hull(h,terms):
    a,d,c=terms
    # The maximum of the response and the stored envelope can change slope
    # only at an intersection. Compare at the endpoints of all such intervals.
    lines=list(set([tuple(t) for t in h]+[(a,d),(0,c)]))
    test={F(1)}
    for x,y in lines:
        for u,v in lines:
            if x==u:
                continue
            t=F(v-y,x-u)
            if t>1: test.add(t)
    assert max(x for x,y in h)==a
    for t in test:
        assert max(a*t+d,c)==max(x*t+y for x,y in h)

def main():
    with (root/"analysis"/"corridors.csv").open() as f:
        ref={(int(v["V"]),F(v["eta"]),int(v["rep"])):v for v in csv.DictReader(f)}
    with (road/"instances.csv").open() as f:
        records={r["id"]:r for r in csv.DictReader(f) if r["family"]=="G2"}
    counts=Counter()
    seen=set()
    feasible=set()
    structures={}
    def topology(n,e):return hashlib.sha256(repr((n,e)).encode()).hexdigest()
    for case in models.cases():
        family,i,eta,rep,prob,placement=case
        if family!="G2":continue
        n,marked,*_=models.generate(case)
        arcs=tuple((u,v) for u,v,m in marked)
        mask={i for i,(_,_,m) in enumerate(marked) if m}
        src=records[models.case_key(case)]
        assert digest(n,arcs,mask)==src["graph_sha256"]
        key=topology(n,arcs)
        if key not in structures:
            structures[key]=bundles(n,arcs)
        groups=structures[key]
        A,d,c=terms=statistics(groups,mask)
        assert A==int(src["A"])
        for t in (1,2,5):
            assert max(A*t+d,c)==int(src["x"+str(t)])
        with gzip.open(road/"results"/(src["id"]+".json.gz"),"rt") as f:
            doc=json.load(f)
            verify_hull(doc["hulls"]["Exact1"],terms)
        counts[placement]+=1
        counts["two_active_pieces"]+=c>A+d
        if placement=="bernoulli":continue
        row=ref[n,F(eta,100),rep]
        h=max(A+d,c)
        assert h==int(row["priority" if placement=="path-priority" else "uniform"])
        assert h>1
        if placement!="path-priority":continue
        choice=[arm for g in groups for arm in g[1:]]
        required=2*len(choice)
        assert required==int(row["threshold"])==2*(len(arcs)-n+1)
        assert len(mask)==int(row["sensors"])
        seen.add(key)
        if len(mask)<required:
            assert row["feasible"]=="0" and row["witness_sha256"]=="NA"
            counts["infeasible"]+=1
            continue
        feasible.add(key)
        selected={v for arm in choice for v in arm[:2]}
        assert len(selected)==required
        remaining=sorted(set(range(len(arcs)))-selected)
        selected.update(remaining[:len(mask)-required])
        assert len(mask)==len(selected)
        assert digest(n,arcs,selected)==row["witness_sha256"]
        a,b,c=statistics(groups,selected)
        assert a==max(a+b,c)==1
        counts["corrected"]+=1
        triples=[g for g in groups if len(g)==3]
        if triples:
            counts["corrected_with_three_arms"]+=1
            counts["priority_silent_on_all_triples"]+=not any(v in mask for g in triples for arm in g for v in arm)
        else:
            counts["corrected_without_three_arms"]+=1
    assert len(records)==sum(counts[t] for t in ("bernoulli","path-priority","uniform-budget"))
    print("Complete one-loss hulls",len(records),"of",len(records))
    print("Numbered topology counts",len(seen),"feasible",len(feasible))
    print(json.dumps(counts,indent=2,sort_keys=True))

if __name__=="__main__":
    main()

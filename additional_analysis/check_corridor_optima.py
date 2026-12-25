"""One-loss optima for the 360 original equal-budget G2 trials.

Usage: python3 -B check_corridor_optima.py EXPORT [--table OUTPUT.tsv]
The optional output is created exclusively. Nothing in the export is written.
Counts are numbers of paths, not probabilities. No runtime comparison is made.
"""
from collections import Counter
from fractions import Fraction
from itertools import product
from functools import lru_cache
from math import lcm
import argparse
import csv
import json
from pathlib import Path
import sys

if not __debug__:
    raise SystemExit("Run with assertions enabled")
if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("--table",type=Path)
    args = parser.parse_args()
# The shared reconstruction routines take the fixed snapshot as argv[1].
from check_corridors import bundles, digest, models, statistics

def ambiguity(state):
    a, b, c = state
    return max(a+b, c)

@lru_cache(None)
def local(lengths):
    # Every arm count >2 may first be reduced to two.
    costs = {}
    for q in product(*(range(min(2, x)+1) for x in lengths)):
        u, v = q.count(0), q.count(1)
        state = (u, v, 0) if u else (1, 0, v)
        costs[state] = min(costs.get(state, sum(q)), sum(q))
    return tuple(costs.items())

def optimize(groups, m, upper):
    # Integer DP. For the same (cost, L D, C) in a layer only the least A
    # can improve the result. No factorization of A is needed.
    stride = lcm(*range(1,1+max(map(len,groups))))
    layer = {(0,0,0):1}
    peak = 1
    for group in groups:
        nxt = {}
        for (mul, intercept, constant),price in local(tuple(map(len, group))):
            assert stride % mul==0 and constant % mul==0
            plus, candidate=intercept*(stride//mul),constant//mul
            for (spent,d,c),a in layer.items():
                if spent+price>m:
                    continue
                key=spent+price, d+plus, max(c,candidate)
                new=a*mul
                if new*max(stride+key[1],stride*key[2])>upper*stride:
                    continue
                if key not in nxt or new<nxt[key]:
                    nxt[key]=new
        assert nxt
        layer=nxt
        peak=max(peak,len(layer))
    best=min(a*max(stride+d,stride*c) for (_,d,c),a in layer.items())
    assert best % stride==0
    return best//stride,peak

def optimize_full(groups, m, upper):
    # Track (A, AD, AC) as integers. Each layer combines a prefix with
    # exactly one new bundle. All three entries can only increase.
    layer = {(1, 0, 0): 0}
    peak = len(layer)
    for g in groups:
        nxt = {}
        for (w, v, z), price in local(tuple(map(len, g))):
            for (a, b, c), used in layer.items():
                cost = used + price
                if cost > m:
                    continue
                target = a*w, a*v + b*w, max(c*w, a*z)
                if ambiguity(target) <= upper and cost < nxt.get(target, m+1):
                    nxt[target] = cost
        assert nxt
        layer = nxt
        peak = max(peak, len(nxt))
    return min(ambiguity(x) for x in layer), peak

def convolution(groups, marks):
    # Independently combine local attainable exact-count pairs, keeping
    # only the largest intercept for each slope, with no use of A,D,C.
    seen = {1: 0}
    for g in groups:
        obs = [sum(e in marks for e in arm) for arm in g]
        options = {(obs.count(0), obs.count(1))}
        if any(obs):
            options.add((1, 0))
        if any(i>=2 for i in obs):
            options.add((0, 1))
        nxt = {}
        for x,y in options:
            for a,b in seen.items():
                u,v = a*x, a*y+b*x
                if u+v:
                    nxt[u] = max(nxt.get(u,-1),v)
        seen = nxt
    return max(x+y for x,y in seen.items())

def mask_for(groups, m, e):
    pairs = [g for g in groups if len(g)==2]
    triples = [g for g in groups if len(g)==3]
    assert all(1<=len(g)<=3 and all(len(arm)>=2 for arm in g[1:]) for g in groups)
    selected = {j for g in groups for arm in g[1:] for j in arm[:2]}
    assert len(selected)==2*sum(len(g)-1 for g in groups)
    gap = len(selected)-m
    if gap<=0:
        selected.update(sorted(set(range(e))-selected)[:-gap])
    elif gap==2:
        selected.difference_update(pairs[0][1][:2])
    else:
        assert gap>=3
        for g in triples[:gap]:
            selected.add(g[0][0])
            for arm in g[1:]:
                selected.remove(arm[1])
        for g in pairs[:max(gap-len(triples),0)]:
            selected.remove(g[1][1])
    assert len(selected)==m
    return selected

def gap_bound(h,t):
    # Maximize the formula over *all* possible integer A in [1,h].
    return max(h+a-2+t*int(h>=3*a) for a in range(1,h+1))

def regression():
    # Compare the unrestricted DP against every marking on small paths.
    checked = 0
    for lengths in (((1,), (2,1)), ((1,2,2), (1,2)), ((2,3),(2,1),(1,)), ((1,2,2),(1,2,2))):
        m = 0
        groups = []
        for sizes in lengths:
            group = []
            for n in sizes:
                group.append(tuple(range(m,m+n)))
                m+=n
            groups.append(group)
        best = {}
        for bits in range(1<<m):
            marks = {j for j in range(m) if (bits>>j)&1}
            h = convolution(groups,marks)
            assert h==ambiguity(statistics(groups,marks))
            t = sum(len(g)==3 for g in groups)
            assert 2*sum(len(g)-1 for g in groups)-len(marks) <= gap_bound(h,t)
            best[len(marks)] = min(h,best.get(len(marks),h))
            checked+=1
        for cost in range(m+1):
            assert best[cost]==optimize(groups, cost, best[0])[0]
            assert best[cost]==optimize_full(groups, cost, best[0])[0]
    print("Small-graph markings reviewed",checked)

def main():
    root = args.export
    with (root/"analysis"/"corridors.csv").open() as f:
        ref = {(int(v["V"]),Fraction(v["eta"]),int(v["rep"])):v for v in csv.DictReader(f)}
    with (root/"corridor_case_study"/"instances.csv").open() as f:
        hashes = {r["id"]:r["graph_sha256"] for r in csv.DictReader(f) if r["family"]=="G2"}
    results = []
    for case in models.cases():
        family, _, eta, rep, _, mode = case
        if family!="G2" or mode!="path-priority":
            continue
        n, marked, *_ = models.generate(case)
        arcs = tuple((u,v) for u,v,_ in marked)
        original = {j for j,(_,_,b) in enumerate(marked) if b}
        assert digest(n,arcs,original)==hashes[models.case_key(case)]
        row = ref[n,Fraction(eta,100),rep]
        m = len(original)
        e = len(arcs)
        assert e==int(row["E"]) and m==int(row["sensors"])
        g = bundles(n,arcs)
        t = sum(len(v)==3 for v in g)
        gap = 2*(e-n+1)-m
        assert gap+m==int(row["threshold"])
        marks = mask_for(g,m,e)
        w = digest(n,arcs,marks)
        if gap<=0:
            assert w==row["witness_sha256"]
        else:
            assert row["witness_sha256"]=="NA"
        state = statistics(g,marks)
        h = ambiguity(state)
        assert h==convolution(g,marks)
        best, peak = optimize(g,m,h)
        assert best==h==optimize_full(g,m,h)[0]
        assert gap<=gap_bound(h,t)
        assert all(gap>gap_bound(j,t) for j in range(1,h))
        # The observed strict improvement is a property of these trials.
        assert h < min(int(row["uniform"]),int(row["priority"]))
        results.append(dict(V=n,eta=row["eta"],rep=rep,E=e,m=m,triples=t,deficit=gap,
                     H_priority=row["priority"],H_uniform=row["uniform"],H_min=h,
                     A=state[0],AD=state[1],AC=state[2],peak=peak,mask_sha256=w))
    assert len(ref)==len(results)==len({(r["V"],r["eta"],r["rep"]) for r in results})
    print("Rows, all optimal by recurrence and deficit bound",len(results))
    print("Optima",dict(sorted(Counter(r["H_min"] for r in results).items())))
    for h in sorted({r["H_min"] for r in results}):
        group = [r for r in results if r["H_min"]==h]
        print("H",h,"deficit range",min(r["deficit"] for r in group),max(r["deficit"] for r in group),
              "deficit > triples",sum(r["deficit"]>r["triples"] for r in group),
              "both strictly improved",sum(h<min(int(r["H_priority"]),int(r["H_uniform"])) for r in group))
    print("Largest minimum",json.dumps(max(results,key=lambda v:v["H_min"])))
    if args.table:
        with args.table.open("x",encoding="utf-8",newline="") as f:
            out = csv.DictWriter(f,fieldnames=list(results[0]),delimiter="\t",lineterminator="\n")
            out.writeheader()
            out.writerows(results)

if __name__=="__main__":
    regression()
    main()

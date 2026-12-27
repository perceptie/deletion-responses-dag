"""Independent small physical checks, weighted digits, and a periodic numerical scan."""
import json
from itertools import product,permutations,combinations
from collections import defaultdict
from math import log2
from random import Random
from sys import version
from platform import platform
from reference_compiler import Graph,compile_graph
from block import target,checks,exact_response
from packing import ttsp
from capacity import count_graphs,radius


def small_ttsps(N):
    counts=defaultdict(set)
    dmax=defaultdict(int)
    for n in range(2,(N+1)//2+1):
        pairs=list(combinations(range(n),2))
        for e in range(n-1,min(N-n,len(pairs))+1):
            for chosen in combinations(pairs,e):
                if len({u for u,v in chosen})!=n-1 or len({v for u,v in chosen})!=n-1:continue
                ways=[1]+[0]*(n-1)
                for u,v in chosen:ways[v]+=ways[u]
                dmax[n+e]=max(dmax[n+e],ways[-1])
                g=Graph(n=n,edges=[(u,v,0) for u,v in chosen])
                if n==2: ids=[0,1]
                else:ids=[0]+list(range(2,n))+[1]
                g.edges=[(ids[u],ids[v],o) for u,v,o in g.edges]
                if not ttsp(g):continue
                ims=[]
                for perm in permutations(range(1,n-1)):
                    p=(0,*perm,n-1)
                    ims.append([1<<(p[u]*n+p[v]) for u,v in chosen])
                mask=min(sum(row) for row in ims)
                inds=[row for row in ims if sum(row)==mask]
                for obs in range(1<<e):
                    key=min(sum(x for j,x in enumerate(row) if obs>>j&1) for row in inds)
                    counts[n+e].add((n,mask,key))
    return {b:len(v) for b,v in counts.items()},dmax


def cyclic_rate(w):
    x=[1.]*max(w)
    for _ in range(22):
        for d in w:x=[sum(x[:d]),*x[:-1]]
        scale=x[0]
        x=[t/scale for t in x]
    return log2(scale)/sum(i+1 for i in w)


def periods():
    result=[]
    cache={}
    for k in range(1,11):
        best=(-1,None)
        checked=0
        for w in product((1,2,3),repeat=k):
            if any(w>w[i:]+w[:i] for i in range(1,k)):continue
            checked+=1
            # A repeated shorter word has the same spectral rate.
            period=next(j for j in range(1,k+1) if k%j==0 and w==w[:j]*(k//j))
            key=w[:period]
            if key not in cache:cache[key]=cyclic_rate(key)
            best=max(best,(cache[key],w))
        result.append(dict(length=k,necklaces=checked,numerical_rate=best[0],word=best[1]))
    return result


def digit_witness(bits):
    # After each serial silent triangle the input/output poles have no direct edge.
    g=Graph()
    start=g.vertex()
    g.edge(0,start)
    a,b=1,0
    for j,(u,v) in enumerate(bits):
        target=g.vertex() if j<len(bits)-1 else 1
        aux=g.vertex()
        g.edge(start,target)
        g.edge(start,aux)
        g.edge(aux,target)
        if u or v:g.edge(0,target,not u)
        if u and v:
            extra=g.vertex()
            g.edge(0,extra,True)
            g.edge(extra,target)
        start=target
        a,b=2*a+u,2*b+v
    assert ttsp(g) and exact_response(g)==((a,b),)
    return g.n+len(g.edges)


def correlated(digits):
    for row in digits:
        costs=[row["multiplier_cost"]+c for ws in row["costs"] for c in ws]
        lo,hi=0.,1.
        for _ in range(64):
            m=(lo+hi)/2
            if sum(2**(-m*c) for c in costs)>1:lo=m
            else:hi=m
        row["pressure"]=(lo+hi)/2
    return [(r["radix"],r["pressure"]) for r in digits]


def residual_minor():
    # Binary columns 010101 and 101010 yield the two hubs A,B.
    edges={tuple(sorted((i,i+1))) for i in range(5)}
    edges.update(tuple(sorted((i,6+i%2))) for i in range(6))
    branch=[{6,0,1},{7},{2,3},{4,5}]
    for part in branch:
        reach={min(part)}
        for _ in part:
            reach|={v for v in part for u in reach if tuple(sorted((u,v))) in edges}
        assert reach==part
    assert all(any(tuple(sorted((u,v))) in edges for u in x for v in y)
               for x,y in combinations(branch,2))
    return [sorted(t) for t in branch]


def run():
    with open("capacity.json") as f:C=json.load(f)
    g,m=small_ttsps(12)
    for b in range(3,13):
        assert g.get(b,0)==C["ttsp_graph_exact"][str(b)]
        assert m.get(b,0)==C["dag_path_exact"][b][0]
    onset=[]
    for n in range(2,16):
        t=target(n)
        G,metrics=compile_graph(t,"DAG-Shared-Best")
        assert exact_response(G)==t
        onset.append(dict(m=n,planar=checks(G,False),B=metrics["B"],mode=metrics["choice"]))
    rr=Random(20261202)
    for i in range(128):
        bits=[(rr.randrange(2),rr.randrange(2)) for _ in range(12)]
        assert digit_witness(bits)==3+sum(5+(4 if a*b else a+b) for a,b in bits)
    with open("packing.json") as f:digit=json.load(f)["ttsp_digits"]
    _,ss=count_graphs(200)
    out=dict(python=version,platform=platform(),ttsp_phys_counts=g,dag_phys_max=m,
             baseline_planarity=onset,candidate_periods=periods(),ttsp_digit_pressure=correlated(digit),
             ttsp_physical_digit_checks=128,ttsp_rho_200=radius(ss),row_group_K4=residual_minor())
    with open("crosscheck.json","w") as f:json.dump(out,f)

if __name__=="__main__":
    run()

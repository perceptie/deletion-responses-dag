"""Residual treewidth, unrestricted baseline, and explicit Fibonacci tap ratio counts."""
import gzip
import json
from itertools import combinations
from math import gcd
from random import Random
from block import target,compile_block,checks,exact_response
from reference_compiler import Graph,compile_graph
from packing import trim
from pathlib import Path


def tap_graph(I,J,L):
    g=Graph()
    powers=[1]
    aux=g.vertex()
    g.edge(aux,1)
    g.edge((two:=g.vertex()),aux)
    g.edge(two,1)
    powers.append(two)
    for _ in range(2,L):
        u=g.vertex()
        for v in powers[-2:]:g.edge(u,v)
        powers.append(u)
    b=g.vertex()
    g.edge(0,b,True)
    for i in I:g.edge(0,powers[i])
    for j in J:g.edge(b,powers[j])
    return trim(g)


def run():
    data=json.loads(Path("blocks.json").read_text())
    residual=[]
    base=[]
    rng=Random(20261201)
    taps=[]
    for L in (8,12,16):
        h=round(.25139409555*L)
        fib=[1,2]
        while len(fib)<L:fib.append(fib[-2]+fib[-1])
        words=[w for w in combinations(range(L),h) if all(b>a+1 for a,b in zip(w,w[1:]))]
        values=[sum(fib[i] for i in w) for w in words]
        assert len(set(values))==len(words)
        rays=set()
        for a in values:
            for b in values:
                if b<=a:
                    d=gcd(a,b)
                    rays.add((a//d,b//d))
        for i in range(25):
            x,y=sorted(rng.choices(range(len(words)),k=2),key=values.__getitem__,reverse=True)
            g=tap_graph(words[x],words[y],L)
            assert exact_response(g)==((values[x],values[y]),)
        taps.append(dict(L=L,h=h,canonical=len(words),unordered_reduced=len(rays)))
    with gzip.open("residual_certificates.jsonl.gz","wt") as cert:
        for r in data["rows"]:
            if r["s"]!=r["effective_s"]:continue
            m,s=r["m"],r["s"]
            terms=target(m)
            for b in r["blocks"]:
                start=b["start"]
                g,_,_,entries,masks,n=compile_block(terms[start:start+s],terms[-1][0],
                                                      b["mode"],b["q"],details=True)
                vs=sorted(set(range(1,n))-set(entries.values()))
                ids={v:i+2 for i,v in enumerate(vs)}
                rest=Graph(n=len(vs)+2,edges=[(ids[u],ids[v],o) for u,v,o in g.edges if u in ids and v in ids])
                _,order,width=checks(rest)
                if b["mode"]=="radix":assert width<=2
                cert.write(json.dumps(dict(m=m,s=s,start=start,later_to_original=vs,order=order))+"\n")
                residual.append(dict(m=m,s=s,start=start,mode=b["mode"],width_ub=width,
                                     entries=len(entries),patterns=len(masks)))
        for m in (16,32,64,128):
            g,metrics=compile_graph(target(m),"DAG-Shared-Best")
            planar,order,ub=checks(g)
            cert.write(json.dumps(dict(baseline=m,order=order))+"\n")
            base.append(dict(m=m,width_ub=ub,planar=planar))
    Path("supplement.json").write_text(json.dumps(dict(residual=residual,baseline=base,taps=taps)))

if __name__=="__main__":
    run()

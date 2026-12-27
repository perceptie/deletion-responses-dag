"""All block sizes; regenerate and independently evaluate the physical word response."""
import hashlib
import json
import math
from pathlib import Path
from random import Random
from block import compile_block,combine,exact_response
from reference_compiler import Graph,compile_graph
from packing import ttsp

def perturb(m,kind):
    K=1<<m
    rng=Random(20261201+m)
    def digit(j):
        if kind=="zero":return 0
        if kind=="square":return j*j
        if kind=="rotation":return math.isqrt(2*(K*j)**2)-K*math.isqrt(2*j*j)
        if kind=="sha256":return int.from_bytes(hashlib.sha256(str(j).encode("ascii")).digest(),"big")%K
        return rng.randrange(K)
    ds=[0]+[digit(j) for j in range(1,m-1)]+[0]
    assert all(0<=x<K for x in ds)
    return ds

def main():
    rows=[]
    for m in [16,32,64]:
        K=1<<m
        for kind in ["zero","square","rotation","sha256","random"]:
            offsets=perturb(m,kind)
            F=tuple((8*K*m*(m+j),16*K*m*m-4*K*(m+j)**2+offsets[j-1]) for j in range(1,m+1))
            A=F[-1][0]; cache={}
            physical=[]
            for s in range(1,m+1):
                parts=[]; strategies=[]
                for i in range(0,m,s):
                    terms=F[i:i+s]
                    if terms not in cache:
                        choices=[("radix",p) for p in range(1,len(terms).bit_length()+1)]+[("group",1),("group",2)]
                        opts=[]
                        for mode,q in choices:
                            g,_,_=compile_block(terms,A,mode,q)
                            opts.append((g.n+len(g.edges),mode,q,g))
                        _,mode,q,g=min(opts,key=lambda row:row[:3])
                        cache[terms]=(g,(mode,q))
                    g,strategy=cache[terms];parts.append(g);strategies.append(strategy)
                G=combine(parts); assert exact_response(G)==F
                assert len(set((u,v) for u,v,_ in G.edges))==len(G.edges)
                B=G.n+len(G.edges)
                physical.append(dict(s=s,V=G.n,E=len(G.edges),B=B,scaled=B*math.log2(s+2)/m**2,strategies=strategies))
            factored=None
            if kind=="zero":
                g,_=compile_graph(tuple((a//K,b//K) for a,b in F),"TTSP-Norm")
                G=Graph(n=g.n+1)
                for u,v,o in g.edges:G.edge(u,g.n if v==1 else v,bool(o))
                G.counter(g.n,1,K)
                assert ttsp(G) and exact_response(G)==F
                factored=G.n+len(G.edges)
            rows.append(dict(m=m,family=kind,offsets=offsets,rows=physical,factored_zero_budget=factored))
    Path("families.json").write_text(json.dumps(rows))
if __name__=="__main__":main()


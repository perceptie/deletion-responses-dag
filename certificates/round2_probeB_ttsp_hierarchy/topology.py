"""Boyer--Myrvold and width certificates for explicit graphs. IDs 0,1 are terminals in Graph."""
import itertools
import json
from pathlib import Path
from random import Random
from block import exact_response
from reference_compiler import Graph
from packing import dictionary_graph,trim
import subprocess
def bm(g):
    data=f"{g.n} {len(g.edges)} 0\n"+"".join(f"{u} {v}\n" for u,v,_ in g.edges)
    return bool(int(subprocess.check_output(["./graph_checks"],input=data,text=True)))
def eliminate(g):
    adj={i:set() for i in range(g.n)}
    for u,v,_ in g.edges:adj[u].add(v);adj[v].add(u)
    # Unpinned deterministic min-fill, recomputed exactly at each step.
    # Lower bound from minor-min-width contractions, separate from the ordering.
    sub={i:s.copy() for i,s in adj.items()};lb=0
    while sub:
        v=min(sub,key=lambda i:(len(sub[i]),i));nb=sub.pop(v);lb=max(lb,len(nb))
        if not nb:continue
        w=min(nb,key=lambda i:(len(nb&sub[i]),len(sub[i]),i))
        for u in nb:
            sub[u].discard(v)
            if u!=w:sub[u].add(w);sub[w].add(u)
    ub=0;order=[]
    while adj:
        def score(v):
            s=adj[v]
            return (sum(len(s-adj[w])-1 for w in s),len(s),v)
        v=min(adj,key=score);s=adj.pop(v);order.append(v);ub=max(ub,len(s))
        for w in s:
            adj[w].discard(v);adj[w].update(s-{w})
    return lb,ub,order
def periodic(t):
    g=Graph(n=3);g.edge(0,1);g.edge(0,2);g.edge(1,2)
    for i in range(3*t):
        v=g.vertex()
        for j in range(1,[2,2,3][i%3]+1):g.edge(v-j,v)
    return g
def fib(I,J,L,single=False):
    g=Graph()
    powers=[1];aux=g.vertex();g.edge(aux,1)
    w=g.vertex();g.edge(w,aux);g.edge(w,1);powers.append(w)
    for _ in range(2,L):
        v=g.vertex()
        for w in powers[-2:]:g.edge(v,w)
        powers.append(v)
    if single:
        for j in set(I)|set(J):
            if j in I:g.edge(0,powers[j])
            if j in J:
                if j in I:
                    v=g.vertex();g.edge(0,v,True);g.edge(v,powers[j])
                else:g.edge(0,powers[j],True)
    else:
        b=g.vertex();g.edge(0,b,True)
        for j in I:g.edge(0,powers[j])
        for j in J:g.edge(b,powers[j])
    return trim(g)
def main():
    periods=[]
    for t in [1,2,3,10,32,100]:
        g=periodic(t); assert bm(g)
        edges={tuple(sorted((u,v))) for u,v,_ in g.edges}
        assert all(pair in edges for pair in itertools.combinations(range(2,6),2))
        periods.append(dict(t=t,n=g.n,e=len(g.edges),tw=3,pw=3,clique=[2,3,4,5],planar=True))
    taps=[];bad=None
    for L,h in [(5,2),(6,2),(8,2),(12,3)]:
        labels=[x for x in itertools.combinations(range(L),h) if all(b>a+1 for a,b in zip(x,x[1:]))]
        combos=list(itertools.product(labels,repeat=2))
        if L>=12:combos=Random(20261201).sample(combos,300)
        good=0
        for I,J in combos:
            G=fib(I,J,L)
            if bm(G):good+=1
            elif bad is None:bad=dict(L=L,I=I,J=J,n=G.n,edges=G.edges)
            assert bm(fib(I,J,L,True))
        taps.append(dict(L=L,h=h,trials=len(combos),planar=good,single_planar=len(combos)))
    dictionaries=[]
    for q in [1,2,3]:
        R=5**q
        for L in [2,6,15,32]:
            # Keep contiguous digit ladders small at q=3, except in length 32.
            rng=Random(20261201+q*100+L)
            bound=R if q!=3 or L==32 else 32
            ds=[[rng.randrange(1,bound) for _ in range(L)] for _ in (0,1)]
            nums=sorted((sum(d*R**i for i,d in enumerate(s)) for s in ds),reverse=True)
            G=dictionary_graph(*nums,L,q)
            assert exact_response(G)==(tuple(nums),)
            lb,ub,order=eliminate(G)
            dictionaries.append(dict(q=q,L=L,a=nums[0],b=nums[1],V=G.n,E=len(G.edges),lb=lb,minfill=ub,order=order,planar=bm(G)))
    Path("topology.json").write_text(json.dumps(dict(periods=periods,taps=taps,first_nonplanar=bad,dictionaries=dictionaries)))
if __name__=="__main__":main()


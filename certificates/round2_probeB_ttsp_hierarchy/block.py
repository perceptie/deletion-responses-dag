"""Block compiler and checked elimination decompositions. Terminals are 0,1."""
import gzip
import json
import math
import subprocess
from collections import Counter, defaultdict, deque
from fractions import Fraction
from random import Random
from capacity import hull
from reference_compiler import Graph,compile_graph


def target(m):
    K=1<<m
    r=Random(20261201+m)
    noise=[0]+[r.randrange(K) for _ in range(m-2)]+[0]
    return tuple((8*K*m*(m+j),16*K*m*m-4*K*(m+j)**2+noise[j-1]) for j in range(1,m+1))


def compile_block(rows,A,mode,q,details=False):
    g=Graph()
    values=sorted({v for a,b in rows for v in (a,b%A) if v})
    assert all(b<A for a,b in rows)
    masks=[]
    if mode=="radix":
        entries=g.radix(values,max(values),1<<q)
    else:
        powers=[1]
        for j in range(1,max(values).bit_length()):
            powers.append(g.power_step(powers[-1]))
        entries={v:g.vertex() for v in values}
        for i in range(0,len(values),q):
            group=values[i:i+q]
            patterns=defaultdict(list)
            for j,w in enumerate(powers):
                mask=sum(((v>>j)&1)<<u for u,v in enumerate(group))
                if mask:patterns[mask].append(w)
            for mask,ws in patterns.items():
                u=g.vertex()
                masks.append(u)
                for w in ws:g.edge(u,w)
                for j,v in enumerate(group):
                    if mask & (1<<j):g.edge(entries[v],u)
    suffix_vertices=g.n
    for a,b in rows:
        core=g.guards(2)
        g.edge(core,entries[a])
        if b:
            mid=g.vertex()
            g.edge(core,mid,True)
            g.edge(mid,entries[b])
    special=set(entries.values())|set(masks)
    order=[u for u in reversed(range(2,g.n)) if u not in special]+sorted(special)+[0,1]
    result=(g,order,len(special)+3)
    return (*result,entries,masks,suffix_vertices) if details else result


def structural(g,order):
    # The bag of u is u plus its surviving neighbours after eliminating earlier vertices.
    pos={v:i for i,v in enumerate(order)}
    assert len(pos)==len(order)==g.n
    a=[set() for u in order]
    for u,v,o in g.edges:
        assert v not in a[u]
        a[u].add(v)
        a[v].add(u)
    a[0].add(1)
    a[1].add(0)
    bags={}
    parent={}
    for v in order:
        later=a[v].copy()
        bags[v]=later|{v}
        if later:
            parent[v]=min(later,key=pos.get)
        for u in later:
            a[u].remove(v)
            a[u].update(later-{u})
    assert all(nb-{v}<=bags[parent[v]] for v,nb in bags.items() if v in parent)
    assert all({u,v}<=bags[min((u,v),key=pos.get)] for u,v,o in g.edges)
    return max(map(len,bags.values()))-1


def checks(g,mode=True):
    data=f"{g.n} {len(g.edges)} {int(mode)}\n"+"".join(f"{u} {v}\n" for u,v,o in g.edges)
    out=subprocess.check_output(["./graph_checks"],input=data,text=True).split()
    if not mode:return bool(int(out[0]))
    order=list(map(int,out[1:-1]))
    width=structural(g,order)
    assert width==int(out[-1])
    return bool(int(out[0])),order,width


def combine(blocks):
    G=Graph()
    for g in blocks:
        ids=[0,1]+[G.vertex() for _ in range(g.n-2)]
        for u,v,o in g.edges:
            G.edge(ids[u],ids[v],bool(o))
    return G


def exact_response(g):
    adj=[[] for u in range(g.n)]
    indeg=[0]*g.n
    for u,v,o in g.edges:
        adj[u].append((v,o))
        indeg[v]+=1
    assert [u for u in range(g.n) if not indeg[u]]==[0]
    assert [u for u in range(g.n) if not adj[u]]==[1]
    q=deque([0])
    order=[]
    while q:
        u=q.popleft()
        order.append(u)
        for v,o in adj[u]:
            indeg[v]-=1
            if not indeg[v]:q.append(v)
    assert len(order)==g.n
    traces=[None]*g.n
    traces[1]={():1}
    for u in reversed(order[:-1]):
        full=Counter()
        for v,o in adj[u]:
            for w,c in traces[v].items():
                full[((o,)+w) if o else w]+=c
        traces[u]=full
    a=traces[0]
    b=Counter()
    for w,c in a.items():
        for i in range(len(w)):
            b[w[:i]+w[i+1:]]+=c
    return hull((a[w],b[w]) for w in a.keys()|b.keys())


def run():
    stats=[]
    baseline=[]
    cache={}
    with gzip.open("block_certificates.jsonl.gz","wt") as cert:
        for m in (16,32,64,128):
            F=target(m)
            A=F[-1][0]
            for s in (1,2,4,8,16,32,64,128):
                ss=min(m,s)
                if (m,ss) not in cache:
                    blocks=[]
                    block_stats=[]
                    for start in range(0,m,ss):
                        terms=F[start:start+ss]
                        choices=[("radix",j) for j in range(1,len(terms).bit_length()+1)]
                        choices.extend([("group",1),("group",2)])
                        opts=[]
                        for kind,q in choices:
                            g,o,ub=compile_block(terms,A,kind,q)
                            opts.append((g.n+len(g.edges),kind,q,g,o,ub))
                        _,kind,q,g,o,ub=min(opts,key=lambda z:z[:3])
                        ew=structural(g,o)
                        planar,mo,mw=checks(g)
                        assert ew<=ub<=5*len(terms)+3
                        block_stats.append(dict(start=start,mode=kind,q=q,explicit=ew,minfill=mw,
                                                bound=ub,planar=planar,V=g.n,E=len(g.edges)))
                        cert.write(json.dumps(dict(m=m,s=ss,start=start,mode=kind,q=q,
                                        explicit_order=o,minfill_order=mo))+"\n")
                        blocks.append(g)
                    G=combine(blocks)
                    assert exact_response(G)==F
                    ew=max(x["explicit"] for x in block_stats)
                    mw=max(x["minfill"] for x in block_stats)
                    width=max(min(x["explicit"],x["minfill"]) for x in block_stats)
                    B=G.n+len(G.edges)
                    cache[m,ss]=dict(m=m,effective_s=ss,B=B,V=G.n,E=len(G.edges),explicit=ew,
                                     minfill=mw,width_ub=width,planar=checks(G,False),
                                     normalized=B*math.log2(width+2)/m**2,blocks=block_stats)
                stats.append(dict(s=s,**cache[m,ss]))
            ref,metrics=compile_graph(F,"DAG-Shared-Best")
            assert exact_response(ref)==F
            baseline.append(dict(m=m,B=metrics["B"],mode=metrics["choice"],planar=checks(ref,False)))
    with open("blocks.json","w") as f:
        json.dump(dict(rows=stats,baseline=baseline,seed_rule="20261201+m"),f)
if __name__=="__main__":
    run()

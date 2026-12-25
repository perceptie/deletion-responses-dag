"""Physical block graphs, verified elimination orders, and explicit sparse-counter realizations."""
import gzip
import heapq
import io
import json
import math
import random
import subprocess
from hashlib import sha256
from itertools import product

from common import ROOT, RESULTS, NA, WIDTHS, BLOCKS, FAMILIES, cpu, seed_for, digest, write_csv
from block import Graph, compile_block, structural, combine, exact_response

def target(m,kind,seed):
    K=1<<m
    rng=random.Random(seed)
    ds=[0]
    for i in range(1,m-1):
        if kind=="random":
            d=rng.randrange(K)
        elif kind=="zero":
            d=0
        elif kind=="square":
            d=i*i
        elif kind=="rotation":
            d=math.isqrt(2*(K*i)**2)-K*math.isqrt(2*i*i)
        elif kind=="sha256":
            d=int.from_bytes(sha256(str(i).encode("ascii")).digest(),"big")%K
        else:
            raise ValueError(kind)
        ds.append(d)
    ds.append(0)
    assert all(0<=x<K for x in ds)
    terms=tuple((8*K*m*(m+j),16*K*m*m-4*K*(m+j)**2+ds[j-1]) for j in range(1,m+1))
    return terms,ds

def encode(g,mode):
    return (f"{g.n} {len(g.edges)} {mode}\n"+"".join(f"{u} {v}\n" for u,v,_ in g.edges)).encode()

def check_topologies(parts,whole):
    inputs=b"".join(encode(g,1) for g in parts)+encode(whole,0)
    p=subprocess.run([ROOT/"build/graph_checks"],input=inputs,capture_output=True,check=True)
    lines=p.stdout.splitlines()
    assert len(lines)==len(parts)+1
    checks=[]
    for g,line in zip(parts,lines):
        _,*order,width=map(int,line.split())
        assert order[-2:]==[0,1] and structural(g,order)==width
        checks.append((order,width))
    return checks,int(lines[-1])

def pick_block(terms,A):
    choices=[("radix",q) for q in range(1,len(terms).bit_length()+1)]+[("group",1),("group",2)]
    best=None
    for mode,q in choices:
        g,order,ub=compile_block(terms,A,mode,q)
        key=(g.n+len(g.edges),mode,q)
        if best is None or key<best[0]:
            best=(key,g,order,ub)
    return best

def response_digest(points):
    return digest("".join(f"{a} {b}\n" for a,b in points).encode())

def metrics(g,terms):
    assert len({(u,v) for u,v,_ in g.edges})==len(g.edges)
    labels=[o for _,_,o in g.edges if o]
    assert len(set(labels))==len(labels)
    actual=exact_response(g)
    data="".join(f"{u} {v} {o}\n" for u,v,o in g.edges).encode()
    return dict(V=g.n,E=len(g.edges),B=g.n+len(g.edges),hull_width=len(actual),
                response_match=int(actual==terms),target_sha256=response_digest(terms),
                response_sha256=response_digest(actual),labeled_edges_sha256=digest(data))

def phase(m,s,kind,seed):
    terms,_=target(m,kind,seed)
    blocks=[pick_block(terms[i:i+s],terms[-1][0]) for i in range(0,m,s)]
    parts=[b[1] for b in blocks]
    g=combine(parts)
    checks,planar=check_topologies(parts,g)
    explicit=[]
    cert=[]
    for ((_,mode,q),part,order,bound),(minfill,mw) in zip(blocks,checks):
        e=structural(part,order)
        assert e<=bound
        explicit.append(e)
        cert.append(dict(mode=mode,q=q,V=part.n,explicit_order=order,minfill_order=minfill,
                         explicit_width=e,minfill_width=mw))
    ew=max(explicit)
    mw=max(w for _,w in checks)
    width=min(ew,mw)
    row=dict(family=kind,m=m,s=s,seed=seed if kind=="random" else NA,cpu=cpu(),**metrics(g,terms),
             explicit_tw_ub=ew,minfill_tw_ub=mw,tw_ub=width,
             normalized_budget=(g.n+len(g.edges))*math.log2(width+2)/m**2,is_planar=planar)
    return row,{"blocks":cert}

def zero_graph(m,terms):
    # Factor K from every coefficient. Compose the private TTSP realization
    # in series with a single silent K counter.
    g=Graph()
    join=g.vertex()
    for a,b in terms:
        core=g.guards(2)
        g.counter(core,join,a>>m)
        if b:
            mid=g.vertex()
            g.edge(core,mid,True)
            g.counter(mid,join,b>>m)
    g.counter(join,1,1<<m)
    return g,[]

def arithmetic_graph(m,kind,terms,ds):
    K=1<<m
    S=math.isqrt(2*K*K)
    g=Graph()
    k=g.vertex()
    g.counter(k,1,K)
    hubs=[0,1,k]
    if kind=="rotation":
        sq=g.vertex()
        g.counter(sq,1,S)
        hubs.append(sq)
    for j in range(1,m+1):
        i=j-1
        a=8*m*(m+j)
        b=16*m*m-4*(m+j)**2
        core=g.guards(2)
        g.counter(core,k,a)
        if not terms[i][1]:
            continue
        mid=g.vertex()
        g.edge(core,mid,True)
        h,r=0,ds[i]
        if kind=="rotation" and 0<i<m-1:
            b-=math.isqrt(2*i*i)
            h=i
            r=math.isqrt(2*(K*i)**2)-i*S
            assert 0<=r<i
        assert b>=0 and K*b+S*h+r==terms[i][1]
        if b:
            g.counter(mid,k,b)
        if h:
            g.counter(mid,sq,h)
        if r:
            g.counter(mid,1,r)
    return g,hubs

def sparse_order(g,hubs):
    # Find a width-2 order in the graph induced after removing the fixed hubs.
    # Replay this same order, followed by the hubs, on the complete graph.
    special=set(hubs)
    adj={v:set() for v in range(g.n) if v not in special}
    for u,v,_ in g.edges:
        if u in adj and v in adj:
            adj[u].add(v)
            adj[v].add(u)
    if not hubs:
        adj[0].add(1)
        adj[1].add(0)
    queue=[v for v,nb in adj.items() if len(nb)<=2]
    heapq.heapify(queue)
    order=[]
    while queue:
        v=heapq.heappop(queue)
        if v not in adj or len(adj[v])>2:
            continue
        nb=adj.pop(v)
        order.append(v)
        for u in nb:
            adj[u].remove(v)
            adj[u].update(nb-{u})
            if len(adj[u])<=2:
                heapq.heappush(queue,u)
    assert not adj
    return order+hubs

def collapse(m,kind):
    terms,ds=target(m,kind,None)
    g,hubs=zero_graph(m,terms) if kind=="zero" else arithmetic_graph(m,kind,terms,ds)
    order=sparse_order(g,hubs)
    width=structural(g,order)
    assert width<=2+len(hubs)<=6
    row=dict(family=kind,m=m,cpu=cpu(),**metrics(g,terms),tw_ub=width,
             structural_bound=2+len(hubs),hubs=" ".join(map(str,hubs)) or NA)
    return row,dict(elimination_order=order,hubs=hubs)

def run_case(case):
    m,s,kind,rep=case
    if s:
        seed=seed_for("C",m,rep) if kind=="random" else None
        row,certificate=phase(m,s,kind,seed)
        row["replicate"]=rep if kind=="random" else NA
    else:
        row,certificate=collapse(m,kind)
    certificate.update(case=case,graph_sha256=row["labeled_edges_sha256"])
    payload=(json.dumps(certificate,separators=(",",":"))+"\n").encode()
    return row,gzip.compress(payload,compresslevel=2,mtime=0)

def benchmark(pool):
    grid=[(m,s,f,i) for m in WIDTHS for s in BLOCKS if s<=m
          for f in ("random",*FAMILIES) for i in (range(10) if f=="random" else (0,))]
    grid.extend((m,0,f,0) for m,f in product(WIDTHS,FAMILIES))
    outputs={"random":[],"explicit":[],"collapse":[]}
    with (RESULTS/"v4_tw_width_certificates.jsonl.gz").open("wb") as cert:
        for case,(row,z) in zip(grid,pool.imap(run_case,grid,chunksize=1)):
            _,s,f,_=case
            category="collapse" if not s else "random" if f=="random" else "explicit"
            outputs[category].append(row)
            cert.write(z)
    for category,rows in outputs.items():
        write_csv("v3c_tw_"+("random_raw" if category=="random" else category)+".csv",rows)


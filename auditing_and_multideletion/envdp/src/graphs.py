"""Simple DAGs with unique observed-edge labels, and explicit simple TTSP decomposition trees."""
from itertools import combinations, product
import random
import heapq


def legal(n,edges):
    return len({v for u,v,o in edges})==n-1 and len({u for u,v,o in edges})==n-1


def small_graphs():
    for n in range(2,6):
        pairs=list(combinations(range(n),2))
        for digits in product(range(3),repeat=len(pairs)):
            edges=[(u,v,c-1) for (u,v),c in zip(pairs,digits) if c]
            if legal(n,edges):yield n,edges


def random_graph(n,rng,monitor):
    pairs={(u,v) for u in range(n) for v in range(u+1,n) if rng.random()<min(.65,3.9/(n-1))}
    for v in range(1,n):
        if not any(b==v for a,b in pairs):pairs.add((rng.randrange(v),v))
    for u in range(n-1):
        if not any(a==u for a,b in pairs):pairs.add((u,rng.randrange(u+1,n)))
    return [(u,v,int(rng.random()<monitor)) for u,v in sorted(pairs)]


def topology(n,edges):
    edges=list(edges);inc=[0]*n;out=[[] for _ in range(n)]
    for u,v,o in edges:inc[v]+=1;out[u].append(v)
    ready=[v for v in range(n) if not inc[v]];heapq.heapify(ready);rank={}
    while ready:
        u=heapq.heappop(ready);rank[u]=len(rank)
        for v in out[u]:
            inc[v]-=1
            if not inc[v]:heapq.heappush(ready,v)
    assert len(rank)==n
    return sorted((rank[u],rank[v],o) for u,v,o in edges)


def oracle(n,edges,r=2):
    # Literal paths, deletion subsets, then actual words; counts a path once per word
    # since a path has no repeated edge labels. Independent of gaps and convolution.
    out=[[] for _ in range(n)];counts={}
    for k,(u,v,o) in enumerate(edges):out[u].append((v,k if o else None))
    def dfs(u,w):
        if u==n-1:
            for j in range(min(r,len(w))+1):
                for drop in combinations(w,j):
                    key=tuple(i for i in w if i not in drop)
                    a=counts.setdefault(key,[0]*(r+1));a[j]+=1
        else:
            for v,i in out[u]:dfs(v,w if i is None else w+(i,))
    dfs(0,())
    return counts


def context(n,edges,slot,insert):
    m,inner=insert
    u,v,_=edges[slot]
    mp=[u]+list(range(n,n+m-2))+[v]
    return n+m-2,topology(n+m-2,edges[:slot]+edges[slot+1:]+[(mp[a],mp[b],o) for a,b,o in inner])


def random_tree(n,rng):
    # Iterative replacement of a uniformly sampled live edge. A triangle or two-edge path
    # adds exactly one vertex; every final leaf gets its own observed label.
    nodes=[None];leaves=[0]
    for _ in range(n-2):
        j=rng.randrange(len(leaves));pos=leaves[j];leaves[j]=leaves[-1];leaves.pop()
        a=len(nodes);nodes.extend([None,None]);leaves.extend([a,a+1])
        if rng.randrange(2):
            b=len(nodes);nodes.extend([None,('S',a,a+1)]);nodes[pos]=('P',b,b+1);leaves.append(b)
        else:nodes[pos]=('S',a,a+1)
    obs=rng.uniform(.2,.8)
    def build(i):
        x=nodes[i]
        if x is None:return int(rng.random()<obs)
        return (x[0],build(x[1]),build(x[2]))
    return build(0)


def serial(a,b):return ('S',a,b)
def parallel(a,b):return ('P',a,b)


def counter(k):
    assert k>0
    t=0
    for bit in bin(k)[3:]:
        t=serial(t,parallel(0,serial(0,0)))
        if bit=='1':t=parallel(0,t)
    return t


def adversary(n, seed):
    rng=random.Random(seed)
    items=[4*(1<<i)+rng.randrange(3) for i in range(n)]
    s=sum(items);target=s//2;m=16*3*s**3;b=m+target-s;q=4*m*m*b
    stages=[];tree=None
    for item in items:
        arms=[(q,6*m*m*item),(2*b*(2*m*m+2*m*item+item*item),0)]
        enc=[]
        for p,z in arms:
            core=counter(p)
            if z:core=parallel(core,serial(counter(z),1))
            enc.append(serial(serial(1,core),1))
        stage=parallel(*enc);tree=stage if tree is None else serial(tree,stage);stages.append(arms)
    return tree,items,target,stages


def encode_tree(t):
    # Children precede parent in this representation. Physical DAG is constructed
    # independently from these child indices and then topologically renumbered.
    ops=[];edges=[];n=2
    def rec(t,u,v):
        nonlocal n
        if isinstance(t,int):
            edges.append((u,v,t));ops.append((str(t),-1,-1));return len(ops)-1
        op,a,b=t
        if op=='S':
            w=n;n+=1;l=rec(a,u,w);r=rec(b,w,v)
        else:l=rec(a,u,v);r=rec(b,u,v)
        ops.append((op,l,r));return len(ops)-1
    rec(t,0,1)
    assert len({(u,v) for u,v,o in edges})==len(edges)
    return ops,n,topology(n,edges)


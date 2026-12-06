"""Constructive ray packings on physical simple monitored DAGs, plus TTSP digit search."""
import json
from itertools import product
from math import log2,gcd
from random import Random
from reference_compiler import Graph
from block import exact_response


def trim(g):
    a=[[] for _ in range(g.n)]
    forward=[[] for _ in range(g.n)]
    for u,v,o in g.edges:
        a[v].append(u)
        forward[u].append(v)
    seen={1}
    queue=[1]
    for u in queue:
        for v in a[u]:
            if v not in seen:
                seen.add(v)
                queue.append(v)
    reachable={0}
    queue=[0]
    for u in queue:
        for v in forward[u]:
            if v not in reachable:
                reachable.add(v)
                queue.append(v)
    seen.intersection_update(reachable)
    ids={v:i for i,v in enumerate(sorted(seen))}
    out=Graph(n=len(seen))
    for u,v,o in g.edges:
        if u in seen and v in seen:out.edge(ids[u],ids[v],bool(o))
    return out


def dictionary_graph(a,b,L,q):
    radix=5**q
    assert 0<b<=a<radix**L
    g=Graph()
    obs=g.vertex()
    g.edge(0,obs,True)
    def table(start):
        one=g.vertex()
        g.edge(start,one)
        lib=[None,one]
        for d in range(2,radix):
            u=g.vertex()
            g.edge(start,u)
            g.edge(lib[-1],u)
            lib.append(u)
        return lib
    D,E=table(0),table(obs)
    state=None
    for j in reversed(range(L)):
        target=1 if not j else g.vertex()
        if state is not None:
            hist=[state]
            # Input carries one copy, degree 1 produces another, degree 2 doubles.
            for d in [1,2]+[2,2,3]*(q-1)+[2,2]:
                u=target if len(hist)==3*q+1 else g.vertex()
                for v in hist[-d:]:g.edge(v,u)
                hist.append(u)
            assert hist[-1]==target
        for n,lib in [(a,D),(b,E)]:
            digit=(n//radix**j)%radix
            if digit:g.edge(lib[digit],target)
        state=target
    return trim(g)


def stern(bits):
    g=Graph()
    u=g.vertex()
    g.edge(u,1)
    v=1
    a=b=1
    for bit in bits:
        z=g.vertex()
        g.edge(z,u)
        g.edge(z,v)
        if bit:
            u,a=z,a+b
        else:
            v,b=z,a+b
    if a<b:u,v,a,b=v,u,b,a
    g.edge(0,u)
    g.edge(0,v,True)
    return g,a,b


def ttsp(g):
    succ=[set() for _ in range(g.n)]
    pred=[set() for _ in range(g.n)]
    for u,v,_ in g.edges:
        succ[u].add(v)
        pred[v].add(u)
    left=g.n
    while True:
        v=next((v for v in range(2,g.n) if len(succ[v])==len(pred[v])==1),None)
        if v is None:break
        u=pred[v].pop()
        w=succ[v].pop()
        pred[w].remove(v)
        succ[u].remove(v)
        pred[w].add(u)
        succ[u].add(w)
        left-=1
    return left==2 and succ[0]=={1}


def entropy(p):
    return -sum(v*log2(v) for v in p if v)


def binary_pressure(pattern):
    # Canonical greedy digits below w_i have polynomial H_i=sum z^(j-1) H_(i-j).
    # Per-period Perron factor via power iteration; handles constant and periodic d.
    def rate(z):
        x=[1.]*max(pattern)
        for j in range(80):
            for d in pattern:x=[sum((z**i)*x[i] for i in range(d)),*x[:-1]]
            factor=x[0]
            x=[v/factor for v in x]
        return factor
    lo,hi=0.,1.
    for j in range(60):
        m=(lo+hi)/2
        if 2*log2(rate(2**-m))>m*sum(d+1 for d in pattern):lo=m
        else:hi=m
    return (lo+hi)/2


def tt_digits(max_b=30,max_r=16):
    dp=[[set(),set()] for _ in range(max_b+1)]
    dp[3][1]={(1,0),(0,1)}
    cost={(0,0):0}
    for b in range(3,max_b+1):
        for i in range(3,b):
            for serial in [True,False]:
                j=b+(1 if serial else 2)-i
                if not 3<=j<=i:continue
                for u in range(2):
                    for v in range(2):
                        if not serial and u and v:continue
                        dest=dp[b][0 if serial else u|v]
                        for a,h in dp[i][u]:
                            for c,k in dp[j][v]:
                                if serial and h*k:continue
                                pair=(a*c,a*k+c*h) if serial else (a+c,h+k)
                                if max(pair)<=max_r:dest.add(pair)
        for pair in dp[b][0]|dp[b][1]:cost.setdefault(pair,b-2)
    out=[]
    for r in range(2,max_r+1):
        if (r,0) not in cost:continue
        C=cost[r,0]+1
        # Missing entries use an explicit parallel group of one direct and h-1
        # two-edge paths (each path silent or singly observed); shifting by B-2.
        w=[[cost.get((a,b),3*(a+b)-2) for b in range(r)] for a in range(r)]
        p=[1/r]*r
        t=p.copy()
        for _ in range(60):
            total=C+sum(p[a]*t[b]*w[a][b] for a in range(r) for b in range(r))
            v=(entropy(p)+entropy(t))/total
            pp=[2**(-v*sum(t[b]*w[a][b] for b in range(r))) for a in range(r)]
            p=[x/sum(pp) for x in pp]
            tt=[2**(-v*sum(p[a]*w[a][b] for a in range(r))) for b in range(r)]
            t=[x/sum(tt) for x in tt]
        # Rational distributions preserve a constructive, reproducible bound.
        def rational(x):
            counts=[round(z*100000) for z in x]
            counts[0]+=100000-sum(counts)
            return counts
        pc,tc=rational(p),rational(t)
        p=[v/100000 for v in pc]
        t=[v/100000 for v in tc]
        rate=(entropy(p)+entropy(t))/(C+sum(p[a]*t[b]*w[a][b] for a in range(r) for b in range(r)))
        out.append(dict(radix=r,multiplier_cost=C,rate=rate,p_counts=pc,q_counts=tc,costs=w))
    return out


def run():
    rng=Random(20261201)
    dictionary=[]
    for q in (1,2,3):
        for L in (1,2,5,10):
            R=5**q
            for case in range(8):
                a=rng.randrange(R**(L-1),R**L)
                b=rng.randint(1,a)
                g=dictionary_graph(a,b,L,q)
                assert exact_response(g)==((a,b),)
                assert g.n+len(g.edges)<=L*(10*q+3)+6*R+6
                dictionary.append(dict(q=q,L=L,a=a,b=b,B=g.n+len(g.edges)))
    stern_rows=[]
    for depth in range(1,12):
        rays=set()
        all_pairs=set()
        sp=0
        for w in product((0,1),repeat=depth):
            g,a,b=stern(w)
            assert gcd(a,b)==1 and g.n+len(g.edges)==6+3*depth
            pair=(a,b) if w[-1] else (b,a)
            all_pairs.add(pair)
            if not w[-1]:continue
            assert exact_response(g)==((a,b),)
            rays.add((a,b))
            sp+=ttsp(g)
        assert len(all_pairs)==2**depth and len(rays)==2**(depth-1)
        stern_rows.append(dict(depth=depth,oriented_pairs=len(all_pairs),affine_rays=len(rays),ttsp=sp))
    taps=[]
    for pattern in ((2,),(3,),(4,),(2,2,3),(1,3),(2,3)):
        taps.append(dict(indegrees=pattern,alpha=binary_pressure(pattern)))
    tt=tt_digits()
    phi=(1+5**.5)/2
    def fib_rate(p):
        return 2*(1-p)*entropy([p/(1-p),1-p/(1-p)])/(3+2*p)
    lo,hi=0.,.5
    for _ in range(65):
        x,y=(2*lo+hi)/3,(lo+2*hi)/3
        if fib_rate(x)<fib_rate(y):lo=x
        else:hi=y
    p=(lo+hi)/2
    assert abs(fib_rate(p)-taps[0]["alpha"])<1e-10
    with open("packing.json","w") as f:
        json.dump(dict(dictionary=dictionary,stern=stern_rows,taps=taps,fib_p=p,ttsp_digits=tt,
                       dag_capacity=log2(5)/5,ttsp_capacity_ub=2*log2(5)/11),f)

if __name__=="__main__":
    run()

"""Exact TTSP path/graph/response DP and exhaustive small topologically ordered DAGs."""
import json
import math
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
from functools import lru_cache


def hull(lines):
    best = {}
    for a,b in lines:
        best[a] = max(b,best.get(a,-1))
    H = []
    for a,b in sorted(best.items()):
        while H:
            c,d,start = H[-1]
            crossing = Fraction(d-b,a-c)
            if crossing > start:
                break
            H.pop()
        H.append((a,b,crossing if H else Fraction(1)))
    return tuple((a,b) for a,b,x in H)


def tt_paths(N):
    F = [[0,0] for _ in range(N+1)]
    F[3][1]=1
    for b in range(4,N+1):
        for i in range(3,b):
            for series in (True,False):
                j=b+(1 if series else 2)-i
                if not 3<=j<=i:
                    continue
                for u,p in enumerate(F[i]):
                    for v,q in enumerate(F[j]):
                        if p*q and (series or not (u and v)):
                            flag = 0 if series else u|v
                            F[b][flag]=max(F[b][flag],p*q if series else p+q)
    assert all(max(F[b])**11 <= 5**(b-1) for b in range(3,32))
    return F


def dag_paths(N):
    best=[(0,())]*(N+1)
    visits=0
    def walk(values,choices,cost):
        nonlocal visits
        visits+=1
        if choices and values[-1]>best[cost][0]:
            best[cost]=(values[-1],choices)
        tail=0
        for d in range(1,min(len(values),N-cost-1)+1):
            tail+=values[-d]
            walk(values+[tail],choices+(d,),cost+d+1)
    walk([1],(),1)
    return best,visits


def count_graphs(max_h):
    # h=V+E-2; product tracks canonical multiset of series-root atoms.
    series=[0]*(max_h+1)
    total=series.copy()
    nons=series.copy()
    multi=[1]+[0]*max_h
    for h in range(1,max_h+1):
        series[h]=sum(nons[i]*total[h-1-i] for i in range(1,h-1))
        types=series[h]
        if types:
            old=multi.copy()
            coeff=1
            for k in range(1,max_h//h+1):
                coeff=coeff*(types+k-1)//k
                for j in range(max_h-k*h+1):
                    multi[j+k*h]+=coeff*old[j]
        total[h]=multi[h]+2*multi[h-1]
        nons[h]=total[h]-series[h]
    return total,series


def radius(series):
    def evaluate(z):
        lo,hi=0,10.
        for _ in range(65):
            x=(lo+hi)/2
            if 2*z*x*x+z*z*x**3>1: hi=x
            else: lo=x
        y=(lo+hi)/2
        tail=sum(sum(s*(z**d)**i for i,s in enumerate(series)) / d for d in range(2,55))
        return math.log1p(y)-math.log1p(2*z)-z*y*y/(1+z*y)-tail
    lo,hi=.15,.55
    for _ in range(60):
        z=(lo+hi)/2
        if evaluate(z)>0: lo=z
        else: hi=z
    return (lo+hi)/2


def pairprod(p,q):
    a,b = p
    c,d = q
    return (a*c,a*d+b*c)


def combine(left,right,series):
    l,L=left
    r,R=right
    if series:
        empty=pairprod(l,r)
        words={pairprod(p,q) for p in L for q in (r,*R)}
        words.update(pairprod(l,q) for q in R)
    else:
        empty=(l[0]+r[0],l[1]+r[1])
        words=set(L)|set(R)
    words.discard((0,0))
    return empty,frozenset(words)


def tt_responses(N):
    F=[[set(),set()] for _ in range(N+1)]
    F[3][1]={((1,0),frozenset()),((0,1),frozenset({(1,0)}))}
    output=[set() for _ in F]
    for b in range(3,N+1):
        for i in range(3,b):
            for series in (True,False):
                j=b+(1 if series else 2)-i
                if not 3<=j<=i:continue
                for u in range(2):
                    for v in range(2):
                        if not series and u and v:continue
                        dest=F[b][0 if series else u|v]
                        for L in F[i][u]:
                            for R in F[j][v]:
                                dest.add(combine(L,R,series))
        output[b]={hull((e,*w)) for sp in F[b] for e,w in sp}
    return output


def dag_responses(N):
    results=[set() for _ in range(N+1)]
    counts=Counter()
    for n in range(2,(N+1)//2+1):
        edges=list(combinations(range(n),2))
        for m in range(n-1,min(len(edges),N-n)+1):
            for es in combinations(edges,m):
                if len({u for u,v in es})!=n-1 or len({v for u,v in es})!=n-1:
                    continue
                adj=[[] for _ in range(n)]
                for i,(u,v) in enumerate(es):
                    adj[u].append((v,1<<i))
                paths=[]
                def walk(u,mask):
                    if u==n-1:paths.append(mask)
                    for v,bit in adj[u]:
                        walk(v,mask|bit)
                walk(0,0)
                for obs in range(1<<m):
                    a=Counter(p&obs for p in paths)
                    b=Counter()
                    for w,c in a.items():
                        x=w
                        while x:
                            bit=x & -x
                            b[w^bit]+=c
                            x-=bit
                    results[n+m].add(hull((a[w],b[w]) for w in a.keys()|b.keys()))
                counts[n+m]+=1<<m
    return results,counts


def rays_by_budget(sets):
    result={}
    all_H=set()
    for b in range(3,len(sets)):
        all_H.update(sets[b])
        def ray(p):
            a,c=p
            g=math.gcd(a,c)
            return a//g,c//g
        aff={ray(h[0]) for h in all_H if len(h)==1}
        word={ray(p) for h in all_H for p in h}
        result[b]=dict(responses=sorted(all_H),aff=sorted(aff),word=sorted(word),
                       K_min=len(aff),K_max=min(len(word),len(all_H)))
    return result


def run():
    f=tt_paths(100)
    d,visits=dag_paths(32)
    tr=tt_responses(18)
    dr,counts=dag_responses(14)
    assert all(tr[b]<=dr[b] for b in range(3,15))
    tg,ss=count_graphs(90)
    rho=radius(ss)
    with open("capacity.json","w") as out:
        json.dump(dict(ttsp_path_exact=f,dag_path_exact=d,dag_search_nodes=visits,
                       ttsp_graph_exact={b:tg[b-2] for b in range(3,61)},
                       ttsp_rho=rho,ttsp_lambda=-math.log2(rho),
                       ttsp=rays_by_budget(tr),dag=rays_by_budget(dr),dag_graph_encodings=counts),out)
if __name__=="__main__":
    run()

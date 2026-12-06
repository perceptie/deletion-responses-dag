"""Exact boundary convolution, unit-multiplicity sector DP, and continuum approximation audit."""
from collections import Counter,defaultdict
from fractions import Fraction
from itertools import combinations
from pathlib import Path
import json,random,sys,time
from geometry import cumulative,layers,hull3,thin,worst,brute_hull,upper2,dot
from graphs import small_graphs,random_graph,oracle,adversary,encode_tree

ROOT=Path(__file__).resolve().parent
sys.setrecursionlimit(15000)

def gaps(n,edges,r):
    zero=(0,)*(r+1);one=(1,)+(0,)*r
    left={0};right={n-1};inc=[[] for _ in range(n)];adj=[[] for _ in range(n)]
    for u,v,o in edges:
        adj[u].append((v,o))
        if o:left.add(v);right.add(u);inc[v].append((u,v))
    cols=[[] for _ in range(n)]
    for u in sorted(left):
        d={u:one}
        for v in range(u,n):
            p=d.get(v)
            if p is None:continue
            if v in right:cols[v].append((u,p))
            for w,o in adj[v]:
                val=(0,)+p[:-1] if o else p
                if any(val):d[w]=tuple(a+b for a,b in zip(d.get(w,zero),val))
    return inc,cols

def conv(p,g):
    a,b,c=p;x,y,z=g
    return (a*x,b*x+a*y,c*x+b*y+a*z)

def envelope(n,inc,cols,bins=None):
    L=[() for _ in range(n)];R=[() for _ in range(n)];L[0]=((1,0,0),)
    sizes=[];before=0
    def prune(points):
        nonlocal before
        h=hull3(cumulative(p) for p in points if any(p));before=max(before,len(h))
        if bins:h=thin(h,bins)
        sizes.append(len(h))
        return tuple(layers(q) for q in h)
    for v in range(n):
        if inc[v]:L[v]=prune(p for u,_ in inc[v] for p in R[u])
        if cols[v]:R[v]=prune(conv(p,g) for u,g in cols[v] for p in L[u])
    return tuple(sorted(map(cumulative,R[-1]))),max(sizes),sum(sizes),before

def unit_dp(n,inc,cols,E):
    # Per (a0,a1) retain only maximum a2; positive gaps with g0=1 preserve a1
    # plus g1 when a0=1. Failed gaps have exact first-layer contribution g1.
    L=[{} for _ in range(n)];R=[{} for _ in range(n)];L[0]={(1,0):0}
    def insert(d,a,b,c):
        if a or b or c:
            assert 0<=a<=1 and 0<=b<=E
            d[a,b]=max(c,d.get((a,b),-1))
    for v in range(n):
        for u,_ in inc[v]:
            for (a,b),c in R[u].items():insert(L[v],a,b,c)
        for u,(x,y,z) in cols[v]:
            assert x<=1
            for (a,b),c in L[u].items():
                insert(R[v],a*x,a*y+b*x,a*z+b*y+c*x)
    # Each a0 plane has a planar chain; lower plane points can win only
    # when already strict at weight of A0=0. Integer b permits bucket order.
    table=R[-1]
    planes=[[(a+b,a+b+c) for (a,b),c in table.items() if a==j] for j in (0,1)]
    hi=upper2(planes[1]);joint=upper2(planes[0]+planes[1])
    lower=set(planes[0])-set(planes[1])
    return tuple(sorted([(1,*p) for p in hi]+[(0,*p) for p in joint if p in lower])),table

def strand_checks(n,e,counts,cols):
    cg={(u,v):g for v,col in enumerate(cols) for u,g in col}
    O=sum(x[2] for x in e);measures=Counter()
    for w,(a,b,c) in counts.items():
        coords=[0]+[e[i][1] for i in w];tails=[e[i][0] for i in w]+[n-1]
        gs=[cg[u,v] for u,v in zip(coords,tails)]
        failed=[g for g in gs if not g[0]]
        if a:
            assert not failed and b==sum(g[1] for g in gs)<=O
            measures['full']+=1
        elif b:
            assert len(failed)==1
            g=failed[0];assert b==g[1] and c==g[2]+g[1]*sum(x[1] for x in gs if x[0])
            measures['one_failed_a1_positive']+=1
        else:
            if len(failed)==1:
                assert failed[0][1]==0 and c==failed[0][2]
                measures['one_failed_first_at_two']+=1
            else:
                assert len(failed)==2 and c==failed[0][1]*failed[1][1]
                measures['two_failed']+=1
    return measures

def independent(points):
    # Geometrically independent reference first removes pairwise dominated vectors.
    pts=set(points)
    return brute_hull([p for p in pts if not any(p!=q and all(a<=b for a,b in zip(p,q)) for q in pts)])

def random_cases(unit):
    for i in range(2000 if unit else 1000):
        seed=(440000 if unit else 410000)+i; rng=random.Random(seed)
        n=6+i%(9 if unit else 7)
        while True:
            e=random_graph(n,rng,rng.uniform(.62,.92) if unit else rng.uniform(.12,.52))
            c=oracle(n,e)
            if (max(p[0] for p in c.values())==1)==unit:break
        yield n,e,c,seed

def main():
    out={};bad=[];rows=(ROOT/'r2_cases.jsonl').open('w')
    for family in ('small','multi','unit','adversary'):
        stats=Counter();sectors=Counter();worsterr=Fraction(0);worstcase=None;local=0;winner=None
        max_oracle=0;hist=Counter();adrows=[]
        if family=='small':cases=((n,e,oracle(n,e),i) for i,(n,e) in enumerate(small_graphs()))
        elif family=='adversary':
            def advcases():
                for k in range(4,13):
                    tree,*_=adversary(k);_,n,e=encode_tree(tree);yield n,e,None,k
            cases=advcases()
        else:cases=random_cases(family=='unit')
        for n,e,ct,id_ in cases:
            inc,cols=gaps(n,e,2);exact,peak,states,_=envelope(n,inc,cols)
            bins=60*(2*n+1)
            approx,ap,astates,pre= envelope(n,inc,cols,bins)
            err,ray=worst(exact,approx);stats['cases']+=1;stats['exact_states']+=states;stats['approx_states']+=astates
            stats['positive_error']+=int(err>0);stats['compressed_cases']+=int(astates<states)
            if err>worsterr:worsterr=err;worstcase=(id_,ray)
            if peak>local:local=peak;winner=id_
            hist[peak]+=1
            ok=True;unit=False
            if ct is not None:
                ref=independent(map(cumulative,ct.values()));max_oracle=max(max_oracle,len(ref));unit=max(p[0] for p in ct.values())==1
                ok=ref==exact
                stats['envelope_pass' if ok else 'envelope_fail']+=1
                if unit:
                    candidate,table=unit_dp(n,inc,cols,len(e));truth={}
                    for a,b,c in ct.values():truth[a,b]=max(truth.get((a,b),-1),c)
                    good=candidate==ref and table==truth
                    stats['unit_pass' if good else 'unit_fail']+=1
                    try:sectors.update(strand_checks(n,e,ct,cols))
                    except AssertionError:good=False
                    if not good:
                        data=dict(family=family,id=id_,n=n,edges=e,literal=[[w,v] for w,v in ct.items()],dp=[[*k,v] for k,v in table.items()])
                        (ROOT/'unit_counterexample.json').write_text(json.dumps(data,indent=2));raise RuntimeError("Unit sector counterexample")
                if not ok:bad.append(dict(family=family,id=id_,n=n,edges=e,literal=[[w,v] for w,v in ct.items()],reference=ref,exact=exact))
            if err>Fraction(1,11):bad.append(dict(family=family,id=id_,n=n,edges=e,exact=exact,approx=approx,error=str(err)))
            row=dict(family=family,id=id_,V=n,E=len(e),unit=unit,peak=peak,approx_peak=ap,states=states,approx_states=astates,
                     sink=len(exact),approx_sink=len(approx),loss=str(err),worst_ray=ray,match=ok if ct is not None else None)
            rows.write(json.dumps(row)+'\n')
            if family=='adversary':adrows.append(row);rows.flush()
        out[family]=dict(stats=stats,sectors=sectors,local_peak=local,local_peak_id=winner,peak_hist=hist,max_oracle_sink=max_oracle,
            worst_loss=str(worsterr),worst_case=worstcase,adversary=adrows)
        (ROOT/'r2_summary.json').write_text(json.dumps(out,indent=2)+'\n');rows.flush()
    rows.close();(ROOT/'r2_failures.json').write_text(json.dumps(bad,indent=2)+'\n')
if __name__=='__main__':main()


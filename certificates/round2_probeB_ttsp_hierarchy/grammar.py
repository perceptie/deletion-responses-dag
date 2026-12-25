"""Exact digit costs and uniquely decodable restricted affine-context searches."""
import csv
import functools
import gzip
import json
import math
from pathlib import Path
from fractions import Fraction
from collections import defaultdict

def read_tsv(name):
    with open(name) as f:
        return list(csv.DictReader(f,delimiter="\t"))

def root(weight):
    lo,hi=0.,1.
    for _ in range(60):
        mid=(lo+hi)/2
        if weight(2**-mid)>1:lo=mid
        else:hi=mid
    return (lo+hi)/2

def digit_dp(limit=25):
    # For all paths carrying at most one label (including distinct labels).
    # Use min-cost witnesses only. Pruning coordinates is safe here when
    # multiplying by zero: an all-marked right factor can discard the other
    # intercept only if it was already zero (clean restriction).
    best=[{},{}]; costs={(0,0):0}
    layers=[]
    for B in range(61):
        layer=[set(),set()]
        if B==3:layer[1].update([(0,1),(1,0)])
        for series in [True,False]:
            for i in range(3,B):
                j=B+(1 if series else 2)-i
                if not i<=j<B:continue
                for f in range(2):
                    for g in range(2):
                        if f*g and not series:continue
                        dest=layer[0 if series else f|g]
                        for a,b in layers[i][f]:
                            for c,d in layers[j][g]:
                                if series and b*d:continue
                                pair=(a*c,a*d+b*c) if series else (a+c,b+d)
                                if max(pair)<=limit:dest.add(pair)
        for f in range(2):
            layer[f].difference_update(best[f])
            for p in layer[f]:
                best[f][p]=B
                costs.setdefault(p,B-2)
        layers.append(layer)
        if all((a,b) in costs for a in range(limit+1) for b in range(limit+1)):break
    return best,costs,B

def main():
    clean,cc,last=digit_dp()
    # Unrestricted empty coefficients. First occurrences up to B=54 are exact.
    costs=[{},{}]
    source=Path("digit_minima.tsv")
    if not source.exists():source=Path("empty_minimum.tsv")
    with (source.open() if source.exists() else gzip.open("empty_minimum.tsv.gz","rt")) as f:
        for r in csv.DictReader(f,delimiter="\t"):
            a,b,k,i=[int(r[z]) for z in ["a","b","budget","flag"]]
            if max(a,b)<=100:costs[i][a,b]=k
    mc=lambda a,b:min(x.get((a,b),999) for x in costs)
    modules={}
    for r in read_tsv("modules.tsv"):
        k,flag,a,b,m,s=map(int,r.values())
        if a>0 and m<=a and s<=a+b:
            key=(a,b)
            modules[key]=min(modules.get(key,999),k-1)
    radices=[2,3,4,5,6,8,9,10,12,16,25]
    horner=[]
    for k in radices:
        c=mc(k,0)-1
        # A pure-silent graph of minimum budget has this cost: just retain silent paths.
        spread=[[0 if u==v==0 else mc(u,v)-2 for v in range(k)] for u in range(k)]
        restricted=[[cc[u,v] for v in range(k)] for u in range(k)]
        def get(table):
            return root(lambda x:sum(x**(c+j) for row in table for j in row))
        horner.append(dict(k=k,mult=c,rate=get(spread),clean_rate=get(restricted),exact=spread,clean=restricted))
    # For a context with fixed shear, peel its final operation.  The input
    # has a direct edge in the worst case. Costs are exact in this finite
    # operation grammar, which includes all series factors of budget <=20
    # with dominant empty line, plus every empty-word parallel offset.
    def ops(cap):
        return [(p,q,c) for (p,q),c in modules.items() if p<=cap and q<=cap and (p,q)!=(1,0)]
    pfactors=ops(32)
    @functools.lru_cache(None)
    def ctx(p,q,u,v,end,initial):
        if (p,q,u,v)==(1,0,0,0):
            return 0 if end==initial else 2 if initial==1 and end==0 else 999
        best=2+ctx(p,q,u,v,1,initial) if not end else 999
        if not end:
            for h,j,c in pfactors:
                if p%h or u%h:continue
                pp,uu=p//h,u//h
                t=q-j*pp; z=v-j*uu
                if t<0 or z<0 or t%h or z%h:continue
                best=min(best,c+min(ctx(pp,t//h,uu,z//h,f,initial) for f in (0,1)))
        for a in range(u+1):
            for b in range(v+1):
                if not(a or b):continue
                for f,g in ([(0,0)] if not end else [(0,1),(1,0)]):
                    c=costs[g].get((a,b),999)-2
                    if c<best:best=min(best,c+ctx(p,q,u-a,v-b,f,initial))
        return best
    # Include larger silent multipliers explicitly through exact minimal budget.
    for k in range(2,37):
        if mc(k,0)<999 and all(i[:2]!=(k,0) for i in pfactors):pfactors.append((k,0,mc(k,0)-1))
    # If shear differs by a multiple of p, b mod p still equals v.
    # Select a single realization per symbol; numerical root from integer costs.
    rows=[]; tables={}
    for p in [2,3,4,5,6,8,9,10,12,15,16,18,20,24,25,27,30,32,36]:
        qlist=[0,p,2*p] if p<=6 else [0]
        tables[p]=[]
        for u in range(p):
            for v in range(p):
                opt=min((ctx(p,q,u,v,f,1),q,f) for q in qlist for f in (0,1))
                tables[p].append((u,v,*opt))
        rows.append(dict(p=p,costs=tables[p],rate=root(lambda x:sum(x**r[2] for r in tables[p]))))
    # Two-state forward deterministic choice (same un-sheared arithmetic
    # digit in both states); finite-horizon positive Bellman map.
    state_rows=[]
    for p in [2,3,4,5,6,8,10,12,16,25]:
        mats=[[[ctx(p,0,u,v,f,i) for f in (0,1)] for u in range(p) for v in range(p)] for i in (0,1)]
        def pressure(x):
            g=[1.,1.]
            for _ in range(45):
                z=[sum(max(x**a*g[0],x**b*g[1]) for a,b in row) for row in mats]
                scale=max(z);g=[v/scale for v in z]
            return scale
        state_rows.append(dict(p=p,rate=root(pressure),costs=mats))
    # Adaptive low-digit prefix tree: a leaf at depth h describes a congruence
    # class modulo base^h. Expand by each allowed next radix; stop on a disjoint
    # partition. Canonical translations permit mixed radix branches.
    adaptive=[]
    for start in [2,3,4,5]:
        def weight(x,cert=False):
            decision={}
            @functools.lru_cache(None)
            def value(p,u,v):
                c=tables[p][u*p+v][2]
                opts=[(x**c,0)]
                for t in [2,3,5]:
                    if p*t in tables:
                        opts.append((sum(value(p*t,u+p*i,v+p*j) for i in range(t) for j in range(t)),t))
                w,decision[p,u,v]=max(opts);return w
            w=sum(value(start,u,v) for u in range(start) for v in range(start))
            def leaves(p,u,v):
                t=decision[p,u,v]
                if not t:return [(p,*tables[p][u*p+v])]
                return [r for i in range(t) for j in range(t) for r in leaves(p*t,u+p*i,v+p*j)]
            if cert:return [r for u in range(start) for v in range(start) for r in leaves(start,u,v)]
            return w
        a=root(weight); adaptive.append(dict(start=start,rate=a,leaves=weight(2**-a,True)))
    def recipe(p,q,u,v,end):
        c=ctx(p,q,u,v,end,1)
        if (p,q,u,v)==(1,0,0,0):
            return [] if end else [["S",1,0,2]]
        if not end:
            if c==2+ctx(p,q,u,v,1,1):
                return recipe(p,q,u,v,1)+[["S",1,0,2]]
            for h,j,d in pfactors:
                if p%h or u%h:continue
                pp,uu=p//h,u//h;t=q-j*pp;z=v-j*uu
                if min(t,z)<0 or t%h or z%h:continue
                for f in (0,1):
                    if c==d+ctx(pp,t//h,uu,z//h,f,1):
                        return recipe(pp,t//h,uu,z//h,f)+[["S",h,j,d]]
        for a in range(u+1):
            for b in range(v+1):
                if not (a or b):continue
                for f,g in ([(0,0)] if not end else [(0,1),(1,0)]):
                    d=costs[g].get((a,b),999)-2
                    if c==d+ctx(p,q,u-a,v-b,f,1):
                        return recipe(p,q,u-a,v-b,f)+[["P",a,b,d,g]]
        raise ValueError((p,q,u,v,end,c))
    best=max(adaptive,key=lambda r:r["rate"])
    recipes=[recipe(p,q,u,v,f) for p,u,v,c,q,f in best["leaves"]]
    shifted=[]
    for p in [2,3,4,5,6]:
        # With fixed base and canonical u, a predecessor slope is recovered
        # first; choose q mod p consistently across all v for each u.
        menus=[]
        for u in range(p):
            menus.append([[min((ctx(p,q,u,v,f,1),q) for f in (0,1) for q in range(j,2*p+1,p)) for v in range(p)] for j in range(p)])
        shifted.append(dict(p=p,rate=root(lambda x:sum(max(sum(x**c for c,q in opt) for opt in menu) for menu in menus)),menus=menus))
    Path("grammar.json").write_text(json.dumps(dict(clean_complete_B=last,horner=horner,contexts=rows,states=state_rows,adaptive=adaptive,recipes=recipes,fixed_shear_cosets=shifted)))
if __name__=="__main__":main()


"""Exact rational oracle utilities, sparse gap graph and normalized support thinning."""
from fractions import Fraction as F
from decimal import Decimal, localcontext
from functools import lru_cache


def hull(lines):
    last = {}
    for p,q in lines:
        last[p] = max(q,last.get(p,-1))
    active = []
    for p,q in sorted(last.items()):
        while active:
            a,b,x = active[-1]
            at = F(b-q,p-a)
            if at > x:
                break
            active.pop()
        active.append((p,q,at if active else F(1)))
    return tuple((p,q) for p,q,_ in active)


def starts(h):
    return [F(1)] + [F(q-r,b-a) for (a,q),(b,r) in zip(h,h[1:])]


def ratio(h,k):
    if h==k:
        return F(1)
    a=b=0
    hx,kx=starts(h),starts(k)
    peak=F(h[-1][0],k[-1][0])
    for x in sorted(set(hx+kx)):
        while a+1<len(hx) and hx[a+1]<=x:
            a+=1
        while b+1<len(kx) and kx[b+1]<=x:
            b+=1
        p,q=h[a]
        m,n=k[b]
        peak=max(peak,(p*x+q)/(m*x+n))
    return peak


@lru_cache(None)
def delta(v,eps):
    # Round strictly down far below the precision of the reported bounds.
    with localcontext() as ctx:
        ctx.prec=80
        value=(1+Decimal(eps.numerator)/eps.denominator).ln()/(2*v)
        return F(int(value*10**65),10**65)


def thin(h,d):
    if len(h)<=2:
        return h
    smax=sum(h[0]); pmax=h[-1][0]
    pos=[]
    for (p,q),x in zip(h,starts(h)):
        tau=(x-1)*pmax/(smax+(x-1)*pmax)
        slope=F(p,pmax)-F(p+q,smax)
        pos.append(tau+slope/2)
    kept=[]
    first=0
    for i in range(1,len(h)+1):
        if i==len(h) or (pos[i]-pos[first])**2>4*d:
            kept.append(h[first])
            if i-1!=first:
                kept.append(h[i-1])
            first=i
    assert len(kept)<=2 or (len(kept)-2)**2*d<=4
    return tuple(kept)


class Gap:
    def __init__(self,n,e):
        self.n=n
        self.inc=[[] for _ in range(n)]
        adj=[[] for _ in range(n)]
        self.left={0}
        self.right={n-1}
        for u,v,o in e:
            adj[u].append((v,o))
            if o:
                self.left.add(v);self.right.add(u)
                self.inc[v].append(u)
        self.rows={u:[] for u in self.left}
        self.cols={v:[] for v in self.right}
        # Iterate only zero/one-observation reachable vertices.
        from heapq import heappush, heappop
        for u in self.left:
            ways={u:[1,0]};q=[u]
            while q:
                v=heappop(q)
                a,b=ways[v]
                if v in self.right:
                    self.rows[u].append((v,a,b))
                    self.cols[v].append((u,a,b))
                for w,o in adj[v]:
                    da,db=(0,a) if o else (a,b)
                    if da or db:
                        if w not in ways:
                            ways[w]=[0,0];heappush(q,w)
                        ways[w][0]+=da;ways[w][1]+=db

    def maxima(self):
        # Prefix/suffix witnesses, unit intercepts, and zero-gap maximum.
        n=self.n
        pre={0:(1,())}; pg={}
        one={0:(0,())}; og={}
        for v in range(n):
            if self.inc[v]:
                pre[v]=max((pg[u][0],pg[u][1]+((u,v),)) for u in self.inc[v])
                opts=[(og[u][0],og[u][1]+((u,v),)) for u in self.inc[v] if u in og]
                if opts: one[v]=max(opts)
            if v in self.right:
                pg[v]=max((pre[u][0]*a,pre[u][1]) for u,a,b in self.cols[v] if a)
                opts=[(one[u][0]+b,one[u][1]) for u,a,b in self.cols[v] if a==1 and u in one]
                if opts: og[v]=max(opts)
        # For large words this reference implementation stores explicit tuples.
        out={}
        for v,us in enumerate(self.inc):
            for u in us: out.setdefault(u,[]).append(v)
        suf={n-1:(1,())};sg={}
        for u in reversed(range(n)):
            if u in out:
                suf[u]=max((sg[v][0],((u,v),)+sg[v][1]) for v in out[u])
            if u in self.left:
                sg[u]=max((a*suf[v][0],suf[v][1]) for v,a,b in self.rows[u] if a)
        z=0;word=None
        for u,row in self.rows.items():
            for v,a,b in row:
                if a==0:
                    val=pre[u][0]*b*suf[v][0]
                    if val>z:
                        z,word=val,pre[u][1]+suf[v][1]
        return pg[n-1][0],z,word,og.get(n-1)

    def envelope(self,z,eps=None,track=None):
        L={0:((1,0),)}; R={}
        d=delta(self.n,eps) if eps else None
        def prune(gen):
            h=hull(gen)
            if d:
                k=thin(h,d)
                if track is not None:
                    track["calls"]+=1
                    track["max_kept"]=max(track["max_kept"],len(k))
                    if k!=h:
                        track["thinned"]+=1
                        assert ratio(h,k)<=1+d
                return k
            return h
        for v in sorted(self.left|self.right):
            if self.inc[v]:
                L[v]=prune(pair for u in self.inc[v] for pair in R[u])
            if v in self.right:
                R[v]=prune((p*a,q*a+p*b) for u,a,b in self.cols[v] if a for p,q in L[u])
        return hull([*R[self.n-1],(0,z)])


def canonical(stages):
    # Independently enumerate every branch pattern without any hull pruning.
    pairs=[(1,0)]
    for stage in stages:
        pairs=[(p*a,q*a+p*b) for p,q in pairs for a,b in stage]
    return hull(pairs)


def trace_oracle(n,es):
    """Count every full word on an expanded physical graph without expanding equal paths."""
    from collections import Counter
    tables=[Counter() for _ in range(n)];tables[0][()]=1
    adj=[[] for _ in range(n)]
    for u,v,o in es: adj[u].append((v,o))
    for u in range(n-1):
        for v,o in adj[u]:
            if o:
                for w,a in tables[u].items(): tables[v][w+((u,v),)]+=a
            else:
                tables[v].update(tables[u])
        tables[u].clear()
    a=tables[-1]; b=Counter()
    for w,c in a.items():
        for i in range(len(w)): b[w[:i]+w[i+1:]]+=c
    return hull((a[w],b[w]) for w in a.keys()|b.keys())

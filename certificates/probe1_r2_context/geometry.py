"""Positive-orthant support geometry. All predicates and error certificates are integer exact."""
from bisect import bisect_left
from fractions import Fraction
from functools import lru_cache
from math import gcd


def cumulative(p):
    a, b, c = p
    return (a, a+b, a+b+c)


def layers(q):
    x, y, z = q
    return (x, y-x, z-y)


def upper2(pts):
    """Strict vertices for nonnegative queries, including unbounded rays of the hypograph."""
    out = []
    for p in sorted(set(pts), reverse=True):
        if out and (p[0] == out[-1][0] or p[1] <= out[-1][1]):
            continue
        while len(out) >= 2:
            a, b = out[-2:]
            if (a[0]-b[0]) * (p[1]-b[1]) < (b[1]-a[1]) * (b[0]-p[0]):
                break
            out.pop()
        out.append(p)
    return tuple(out)


def skyline(pts):
    pts = sorted(set(pts), reverse=True)
    keys = sorted({-p[1] for p in pts})
    tree = [-1]*(len(keys)+1)
    kept = []
    for p in pts:
        i = 1+bisect_left(keys,-p[1]); j=i
        while j:
            if tree[j] >= p[2]:
                break
            j -= j & -j
        if j:
            continue
        kept.append(p)
        while i<len(tree):
            tree[i]=max(tree[i],p[2]); i+=i&-i
    return kept


def primitive(p):
    g = gcd(gcd(abs(p[0]),abs(p[1])),abs(p[2]))
    return tuple(v//g for v in p)


def dot(a,b):
    return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]


def region(p, others):
    # Homogeneous vertices of a closed polygon in the query simplex.
    poly=[(1,0,0),(0,1,0),(0,0,1)]
    for q in others:
        if q==p: continue
        d=tuple(a-b for a,b in zip(p,q))
        vals=[dot(d,v) for v in poly]
        if min(vals)>=0: continue
        if max(vals)<=0: return []   # No open 2D set remains.
        out=[]
        for i,b in enumerate(poly):
            a=poly[i-1]; fa,fb=vals[i-1],vals[i]
            if fa*fb<0:
                out.append(primitive(tuple(abs(fb)*u+abs(fa)*v for u,v in zip(a,b))))
            if fb>=0: out.append(b)
        poly=out
    return poly


def hull3(pts):
    pts=skyline(pts)
    if len(pts)<3: return tuple(sorted(pts))
    known=set()
    for i,j in [(0,1),(0,2),(1,2)]:
        proj={(p[i],p[j]):p for p in pts}
        known.update(proj[u] for u in upper2(proj))
    # A lowest x-plane point must win already at weight x=0. After skyline,
    # points with identical projection in y,z cannot have different x.
    low=min(p[0] for p in pts)
    rest=[p for p in pts if p not in known and p[0]!=low]
    if not rest: return tuple(sorted(known))
    competitors=list(known)+rest
    return tuple(sorted(known|{p for p in rest if region(p,competitors)}))


def thin(points, bins):
    if len(points)<3: return points
    mx=tuple(map(max,zip(*points)))
    buckets={}
    for p in points:
        key=tuple(v*bins//(m or 1) for v,m in zip(p,mx))
        old=buckets.get(key)
        if old is None or p>old: buckets[key]=p
    axes={max(points,key=lambda p:(p[i],p)) for i in range(3)}
    return hull3(set(buckets.values())|axes)


def worst(exact, approx):
    """max (h_exact-h_approx)/h_exact on nonzero support over the entire orthant."""
    if exact==approx: return Fraction(0), (1,0,0)
    assert approx and exact
    rays={v for p in approx for v in region(p,approx)}
    best=Fraction(0); witness=(1,0,0)
    for v in rays:
        a=max(dot(v,p) for p in approx); e=max(dot(v,p) for p in exact)
        if e and (e-a)*best.denominator>best.numerator*e:
            best=Fraction(e-a,e);witness=v
    return best,witness


def brute_hull(pts):
    # Independent supporting directions in affine query coordinates. For a strict
    # winner, the intersection of its closed halfplanes has positive area.
    from itertools import combinations
    pts=set(pts)
    keep=[]
    for p in pts:
        planes=[(1,0,0),(0,1,0),(0,0,1)]+[tuple(a-b for a,b in zip(p,q)) for q in pts if q!=p]
        rays=set()
        for a,b in combinations(planes,2):
            v=(a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
            if v==(0,0,0): continue
            if max(v)<=0:v=tuple(-x for x in v)
            if min(v)<0 or any(dot(v,c)<0 for c in planes): continue
            rays.add(primitive(v))
        if len(rays)>=3:
            # A degenerate segment can have redundant boundary intersections.
            u=next(iter(rays));rays.remove(u);v=next(iter(rays))
            normal=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
            if any(dot(normal,w) for w in rays):keep.append(p)
    return tuple(sorted(keep))


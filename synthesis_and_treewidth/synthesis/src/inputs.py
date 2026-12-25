"""Exact grid samplers. Consecutive intersections are 1+e/d in increasing order."""
import heapq
from fractions import Fraction
from functools import lru_cache
from math import gcd
from random import Random

MASTER_SEED = 20261130


def terms_from_gaps(A, tail, gaps):
    lines = [(A,tail)]
    for d,e in reversed(gaps):
        a,b = lines[-1]
        lines.append((a-d,b+d+e))
    return tuple(reversed(lines))


@lru_cache(None)
def worst_gaps(k,A,h):
    """Maximize sum(a+b), equivalently minimize sum((k-j)*e[j]).
    At fixed e the minimal allowed d vector follows backwards.
    Best-first enumeration of excess vectors proves optimality at the first hit.
    """
    if k == 0:
        return ()
    if k > A or k > h:
        return None
    start = (1,)*k
    queue, seen = [(k*(k+1)//2,start)], {start}
    while queue:
        cost, es = heapq.heappop(queue)
        ds = [1]*k
        for j in reversed(range(k-1)):
            ds[j] = es[j]*ds[j+1]//es[j+1]+1
        if sum(ds) <= A:
            return tuple(zip(ds,es))
        if sum(es) < h:
            for j in range(k):
                new = es[:j]+(es[j]+1,)+es[j+1:]
                if new not in seen:
                    seen.add(new)
                    heapq.heappush(queue,(cost+k-j,new))
    return None


def fixed(m,A,rho,seed,worst=False):
    h = A*rho
    base = worst_gaps(m-1,A,h)
    if base is None:
        return None
    gaps = list(base)
    if not worst and gaps:
        rng = Random(seed)
        # Independently dilate individual primitive vectors, preserving order.
        D,E = map(sum,zip(*gaps))
        order = list(range(len(gaps)))
        rng.shuffle(order)
        for j in order:
            d,e = gaps[j]
            extra = rng.randrange(1+min((A-D)//d,(h-E)//e))
            D,E = D+extra*d,E+extra*e
            gaps[j] = (d*(1+extra),e*(1+extra))
        # A common shift of all crossing offsets spends any excess intercept.
        shift = rng.randrange(1+(h-E)//D)
        gaps = [(d,e+shift*d) for d,e in gaps]
    return terms_from_gaps(A,h-sum(e for d,e in gaps),gaps)


@lru_cache(None)
def primitive(k):
    # Smallest k distinct primitive vectors by intercept-drop cost d+e.
    values = []
    total = 2
    while len(values) < k:
        values.extend((d,total-d) for d in range(1,total) if gcd(d,total)==1)
        total += 1
    return tuple(sorted(values[:k],key=lambda de:Fraction(de[1],de[0])))


def convex(m,ell,seed):
    rng = Random(seed)
    base = list(primitive(m-1))
    low = sum(d+e for d,e in base)+1
    if low >= 1 << ell:
        return None
    A = rng.randint(max(1<<(ell-1),low),(1<<ell)-1)
    room = A-low
    order = list(range(m-1))
    rng.shuffle(order)
    for index,j in enumerate(order):
        d,e = base[j]
        cap = room//(d+e)
        extra = rng.randrange(1+min(cap, max(1,3*cap//(m-index))))
        base[j] = (d*(1+extra),e*(1+extra))
        room -= (d+e)*extra
    return terms_from_gaps(A,rng.randint(0,room),base)


def separating(m,seed):
    K = 1 << m
    rng = Random(seed)
    delta = [0]+[rng.randrange(K) for _ in range(m-2)]+[0]
    return tuple((8*K*m*(m+j),16*K*m*m-4*K*(m+j)**2+delta[j-1])
                 for j in range(1,m+1))


def depth_cases():
    """1,200 distinct transition instances plus 400 distinct validation controls."""
    cases = []
    seen = set()
    def add(lines):
        terms = tuple(lines)
        if terms not in seen:
            cases.append(terms)
            seen.add(terms)
    for t in (((4,0),),((1,9),),((2,3),(4,0)),((3,3),(4,1)),
              ((0,9),(4,0)),((0,9),(4,1)),((2,6),(4,0)),((2,2),(3,0)),
              ((4,4),(5,2)),((3,9),(5,6),(7,1)),
              ((20,15),(21,13),(22,10),(23,6))):
        add(t)
    # Exactly 5/2: slopes 17,18,19,21; choose F(1)=30 via offsets 1,2,5.
    add(((17,13),(18,11),(19,8),(21,1)))
    rng = Random(MASTER_SEED)
    for n in range(1,42):
        add(((n,0),))
        add(((n,9*n),))
        add(((0,2*n+1),(n,0)))
    iteration = 0
    while len(cases) < 1600:
        m = 2 + iteration%7
        # Control both sides of equality at +/-1, and wider ratios.
        regime = (iteration//7)%8
        iteration += 1
        gaps = [(d*k,e*k) for (d,e),k in zip(primitive(m-1),
                [rng.randint(1,4) for _ in range(m-1)])]
        A = sum(d for d,e in gaps)+rng.randint(3,58)
        lines = terms_from_gaps(A,0,gaps)
        S = sum(a for a,b in lines)
        F0 = lines[0][0]+lines[0][1]
        if regime < 3:
            endpoint = S+regime-1
        else:
            target = Fraction(rng.randint(10,250),100)
            endpoint = (S*target.denominator+target.numerator-1)//target.numerator
        if endpoint <= F0:
            continue
        terms = tuple((a,b+endpoint-F0) for a,b in lines)
        if Fraction(1,10) <= Fraction(S,endpoint) <= Fraction(5,2):
            add(terms)
    return cases

#!/usr/bin/env python3
"""Enumerate deletion outcomes for the serial comparisons in Sections 1 and 2.

Uses only Python 3.9+ and the standard library. Labels identify edges.
Silent edges do not appear in the path words. No measurement files are read.
"""
from collections import defaultdict
from fractions import Fraction as Q
from itertools import combinations, combinations_with_replacement, product, accumulate


def counts(paths, r):
    levels = defaultdict(lambda: [0]*(r+1))
    for word in paths:
        assert len(set(word)) == len(word)
        for j in range(min(r, len(word))+1):
            for missed in combinations(range(len(word)), j):
                record = tuple(x for a,x in enumerate(word) if a not in missed)
                levels[record][j] += 1
    return {key: tuple(accumulate(x)) for key,x in levels.items()}


def after(paths, extension, r):
    hull = counts([x+y for x,y in product(paths, extension)], r)
    return max(x[-1] for x in hull.values())


def six_paths(r):
    a,b,c,d,e,f = [tuple((k,j) for j in range(r)) for k in range(6)]
    # Two arms followed by three. Each arm has at least max(2,r) edges.
    p = [x+y for x,y in product((a,()),(b,(),()))]
    q = [x+y for x,y in product((a,c),((),(),()))]
    for paths in (p,q):
        assert len(paths)==6 and len(set(sum(paths,())))==2*r
    x,y = counts(p,r),counts(q,r)
    assert x[()]==(2,)*r+(5,) and y[()]==(0,)*r+(6,)
    assert y[a]==y[c]==(3,)*(r+1)
    assert all(all(u<=v for u,v in zip(t,x[()])) for t in x.values())
    assert all(max(t)<=3 for word,t in y.items() if word)
    assert [(after(p,s,r),after(q,s,r)) for s in [[()],[(),d],[d,e,f]]] == [(5,6),(7,6),(6,9)]


def five_vertices():
    # A priority layout and one possible uniform draw, both at the rounded 40% budget.
    edges = (1,2,4,12,13,14,23,34)  # 1 means 0 -> 1, etc.
    def paths(v):
        if v==4:
            yield ()
        for e in edges:
            if e//10==v:
                for w in paths(e%10):
                    yield (e,)+w
    routes = tuple(paths(0))
    assert len(routes)==5
    budget = (40*len(edges)+50)//100
    loads = {e: sum(e in w for w in routes) for e in edges}
    ranked = sorted(edges, key=loads.get, reverse=True)
    assert loads[ranked[budget-1]] > loads[ranked[budget]]
    layouts = (set(ranked[:budget]), {1,4,34})
    assert layouts[0]=={1,23,34} and budget==len(layouts[1])
    for marked,expected,z in zip(layouts,((1,2,4,7),(2,3,5,8)),(11,10)):
        words = [tuple(e for e in w if e in marked) for w in routes]
        pts = counts(words,2).values()
        assert tuple(map(max,zip(*pts)))+(max(map(sum,pts)),)==expected
        assert after(words,[(),(),(41,42),(43,44),(45,46)],2)==z


def realizes(p,q):
    """Check profiles and simultaneous equality at the rational tail weights 1/q_i."""
    m = len(p)
    r = m-1
    P,Qwords = [],[]
    for i,(target,n) in enumerate(zip(p,q)):
        a = target-(p[i-1] if i else 0)
        width = 1+max(a,n)
        arm_length = 2*m+(m-i)*abs(a-n)
        # In branch i each path traverses a common chain of m edges and one arm.
        flags = [[i]*h+[m]*(width-h) for h in [a,n]]
        diff = m+sum(flags[1])-sum(flags[0])
        flags[int(diff<0)][-1] += abs(diff)
        assert max(map(max,flags)) <= arm_length
        assert sum(flags[0]) == m+sum(flags[1])
        for side,words in enumerate((P,Qwords)):
            chain = tuple((i,-1,t) for t in range(side*m))
            for arm,k in enumerate(flags[side]):
                words.append(chain+tuple((i,arm,t) for t in range(k)))
    hist_p, hist_q = (counts(w,r) for w in (P,Qwords))
    assert hist_p[()] == p and () not in hist_q
    xp,xq = tuple(hist_p.values()), tuple(hist_q.values())
    assert tuple(map(max,zip(*xp))) == p and tuple(map(max,zip(*xq))) == q
    tails = [Q(1,z) for z in q]+[Q(0)]
    d = [a-b for a,b in zip(tails,tails[1:])]
    h = lambda points: max(sum(x*y for x,y in zip(v,d)) for v in points)
    assert min(d)>=0 and h(xq)==1
    sharp = sum(Q(p[i]-(p[i-1] if i else 0),q[i]) for i in range(m))
    assert h(xp) == sharp
    # At these rational weights one unit of bypass flow ties Q's best
    # ordinary record and augments P's co-maximizing empty record.
    through = [max(h(rows), 1 + h((hist.get((), (0,)*m),)))
               for hist, rows in [(hist_p, xp), (hist_q, xq)]]
    assert through[0] / through[1] == 1 + sharp


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions.")
    for r in range(1,6):
        six_paths(r)
    five_vertices()
    tested = 0
    for r in range(4):
        profiles = list(combinations_with_replacement(range(1,4),r+1))
        for p,q in product(profiles,repeat=2):
            realizes(p,q)
            tested += 1
    print("Six-path reversals at radii 1–5 and five-vertex priority reversal verified.")
    print("Profile constructions verified:",tested)

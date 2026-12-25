#!/usr/bin/env python3
"""Check the simultaneous serial and bypass ranges of Supplement A.

Use actual traces on a common set of paths. Derive the two ranges directly
from support vectors, including the extra coordinate for a bypass.
"""
from fractions import Fraction as Q
from itertools import combinations, combinations_with_replacement, product
from math import lcm
from check_constructions import counts


def det(matrix):
    if not matrix:
        return 1
    return sum((-1)**j * x * det([r[:j] + r[j+1:] for r in matrix[1:]])
               for j, x in enumerate(matrix[0]) if x)


def dot(v, d):
    return sum(x*y for x, y in zip(v, d))


def upper(p, q):
    """Enumerate the rays of each denominator region by maximal minors."""
    n = len(q[0])
    axes = [tuple(int(j == i) for i in range(n)) for j in range(n)]
    values = []
    for row in q:
        walls = axes + [tuple(x-y for x, y in zip(row, v)) for v in q if v != row]
        for active in combinations(walls, n-1):
            normal = tuple((-1)**j * det([v[:j] + v[j+1:] for v in active])
                           for j in range(n))
            for sign in (-1, 1):
                d = tuple(sign*x for x in normal)
                if any(d) and all(dot(w, d) >= 0 for w in walls):
                    values.append(Q(max(dot(v, d) for v in p), dot(row, d)))
    return max(values)


def ranges(p, q, r):
    def vectors(paths):
        c = counts(paths, r)
        hull = tuple(sorted(set(c.values())))
        empty = c.get((), (0,)*(r+1))
        augmented = tuple(x+(0,) for x in hull) + (empty+(1,),)
        return hull, augmented

    serial, contexts = zip(vectors(p), vectors(q))
    return tuple(z for x, y in (serial, contexts) for z in (1/upper(y, x), upper(x, y)))


def make(r, low, high, ctx_low, ctx_high):
    """Realize rational endpoints on the same TTSP graph at equal cost."""
    a, b = ctx_high-1, 1/ctx_low-1
    if b == 1/low:
        assert a < high
        return make(r, 1/high, 1/low, 1/ctx_high, 1/ctx_low)[::-1]
    mult = max(Q(1), high/low, a/(1-b*low))
    values = [high, Q(1), low*mult, mult, a, a+b*low*mult]
    denominator = lcm(*(x.denominator for x in values))
    u, m, v, n, c, k = (int(x * denominator) for x in values)
    assert c <= u <= v and c <= k <= n and m <= n
    # Each tuple is (monitored edges in P, monitored edges in Q) on one arm.
    # Both layouts use the same physical length, padded silently to max(2,P,Q).
    prefixes = []
    lengths = []
    for group, (x, y, labels) in enumerate([(u, m, 0), (v, n, r)]):
        for j in range(max(x, y)):
            prefixes.append(tuple(("chain", group, z) for z in range(r+1)))
            lengths.append((labels if j < x else r+1, labels if j < y else r+1))
    for j in range(k):
        prefixes.append(())
        lengths.append((0 if j < c else r+1, r))
    diff = sum(y-x for x, y in lengths)
    prefixes.append(())
    lengths.append((r+1+max(0, diff), r+1+max(0, -diff)))

    def layout(side):
        return [p+tuple(("arm", j, e) for e in range(lengths[j][side]))
                for j, p in enumerate(prefixes)]
    p, q = layout(0), layout(1)
    assert len(set().union(*p)) == len(set().union(*q))
    return p, q


def five_paths():
    p = [("a", "b")]*3 + [(), ("c", "d")]
    q = [("a", "b")]*3 + [("c",), ("e",)]
    assert ranges(p, q, 1) == (1, 1, Q(3, 4), Q(4, 3))
    for suffix, bypasses, expected in [((), 2, (3, 4)), (("g",), 3, (4, 3))]:
        results = []
        for layout in (p, q):
            paths = [w+suffix for w in layout] + [()]*bypasses
            results.append(max(x[-1] for x in counts(paths, 1).values()))
        assert tuple(results) == expected


def samples():
    ratios = (Q(1, 2), Q(1), Q(3, 2), Q(2))

    def options(x):
        v = max(Q(0), x-1)
        return v, (v+x)/2, x

    for low, high in combinations_with_replacement(ratios, 2):
        for a, b in product(options(high), options(1/low)):
            if a == high and b == 1/low:
                continue
            yield low, high, 1/(1+b), 1+a


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions.")
    five_paths()
    print("Five-path tie and both strict rankings verified.")
    for r in (1, 2):
        tested = 0
        for endpoints in samples():
            p, q = make(r, *endpoints)
            actual = ranges(p, q, r)
            assert actual == endpoints, (endpoints, actual)
            tested += 1
        print("radius", r, "simultaneous range constructions", tested)

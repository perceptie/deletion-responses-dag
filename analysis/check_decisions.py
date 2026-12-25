#!/usr/bin/env python3
"""Finite checks for Theorem 6 and Supplement B.4, using integers only.

Exercise both reductions on all Boolean relations on two bits. For the
unrestricted extension compare complete response envelopes, independently
of the directions proposed in the proof. Also expand short guarded traces
and enumerate deletions, counting silent paths by their multiplicities.
Test the sharp single-sensor bound by direct enumeration in two bundles.
"""
from collections import Counter
from itertools import combinations, product


def encode(mask, k):
    """Forbid each false row by a clause. The first k input bits form u."""
    rejected = [a for a in range(4) if not (mask >> a) & 1]
    scale = 4 << k
    unit = [scale * 10**j for j in range(len(rejected))]
    high = scale * 10**len(rejected)
    target = 11 * high + 4 * sum(unit)
    items = []
    for index in range(2):
        for bit in (0, 1):
            item = (10 if index == 0 else 1) * high
            item += sum(v for row, v in zip(rejected, unit)
                        if bit != ((row >> (1-index)) & 1))
            if index < k and bit:
                item += 1 << (k-1-index)
            items.append(item)
    for v in unit:
        items.extend((v, 2*v))
    return items, target


def stages(items, peak):
    total = sum(items)
    m = 32 * total**3
    b = m + peak - total
    # At each stage index 0 denotes omission and 1 denotes selection.
    pairs = [((2*m*m*b, 4*m*m*a), (b*(2*m*m + 2*m*a + a*a), 0))
             for a in items]
    return m, b, pairs


def lines(pairs, allowed, multiplier):
    """Compute every guard line by multiplying degree-one polynomials."""
    assert len(pairs) == len(allowed)
    states = [(multiplier, 0)]
    for stage, choices in zip(pairs, allowed):
        states = [(p*a, p*b + q*a) for p, q in states for bit in choices
                  for a, b in (stage[bit],)]
    return states


def value(arr, n, d):
    return max(p*n + q*d for p, q in arr)


def reverses(left, right):
    """Sweep both upper hulls in slope order for all x >= 1."""
    def hull(arr):
        out = []
        for p, q in sorted(set(arr)):
            while out:
                a, b, n, d = out[-1]
                if a < p and (b-q)*d > n*(p-a):
                    break
                out.pop()
            start = (out[-1][1]-q, p-out[-1][0]) if out else (1, 1)
            out.append((p, q, *start))
        return out
    p, q = hull(left), hull(right)
    i = 0
    for a, b, n, d in q:
        # The maximum of (left - right) on each denominator segment
        # occurs at an endpoint, since the difference there is convex.
        while i+1 < len(p) and p[i+1][2]*d <= p[i+1][3]*n:
            i += 1
        if p[i][0]*n + p[i][1]*d > a*n + b*d:
            return True
    return p[-1][0] > q[-1][0]


def reductions():
    cases = fixed = any_suffix = 0
    for mask, k in product(range(16), (1, 2)):
        items, target = encode(mask, k)
        feasible = {x >> (2-k) for x in range(4) if (mask >> x) & 1}
        sums = {0}
        for a in items:
            sums |= {s+a for s in sums}
        end = target + (1 << k) - 1
        assert {s-target for s in sums if target <= s <= end} == feasible
        assert all(abs(s-end) >= (1 << k) for s in sums if not target <= s <= end)
        pick = [(0, 1)] * len(items)
        if feasible:
            m, _, pairs = stages(items, end)
            force = pick[:]
            force[2*k-2], force[2*k-1] = (0,), (1,)
            p = lines(pairs, force, 8*m*m+1)
            q = lines(pairs, pick, 8*m*m)
            assert value(p, 1, 0) < value(q, 1, 0)
            assert value(p, 1, 1) < value(q, 1, 1)
            yes = bool(max(feasible) & 1)
            gap = value(p, 2, 1) - value(q, 2, 1)
            assert gap != 0 and (gap > 0) == yes
            if yes:
                assert value(p, 2, 1)*8*m*m == value(q, 2, 1)*(8*m*m+1)
            fixed += 1
        all_items = items + [target] + [1 << i for i in range(k)]
        m, b, pairs = stages(all_items, end)
        p = lines(pairs, [(0,)]*len(items) + [(1,)] + [(0, 1)]*k, 8*m*m)
        q = lines(pairs, pick + [(0,)]*(k+1), 8*m*m+1)
        assert value(p, 1, 0) < value(q, 1, 0)
        assert value(p, 1, 1) < value(q, 1, 1)
        assert reverses(p, q) == (len(feasible) < (1 << k))
        any_suffix += 1
        for u in range(1 << k):
            num = 2 * (m + target + u - sum(all_items))
            marked = num - b
            assert 0 < marked <= b
            for side in (p, q):
                assert value(side, num, b) >= marked * value(side, 1, 1)
            gap = value(p, num, b) - value(q, num, b)
            assert gap != 0 and (gap > 0) == (u not in feasible)
            cases += 1
    print("fixed fork:", fixed, "arbitrary suffix:", any_suffix, "target queries:", cases)


def expanded_traces():
    """The marked fork stays unchanged as the deletion allowance increases."""
    def traces(pairs, r):
        partial = [((), 1)]
        for i, choices in enumerate(pairs):
            pieces = []
            for bit, (a, b) in enumerate(choices):
                def block(j):
                    return tuple((i, bit, j, t) for t in range(r))
                pieces.append((block(0)+block(2), a))
                if b:
                    pieces.append((block(0)+block(1)+block(2), b))
            partial = [(u+v, x*y) for u, x in partial for v, y in pieces]
        return partial

    def records(paths, r, fork):
        counts = Counter()
        for u, weight in paths:
            for tag in ((), ("fork",)) if fork else ((),):
                word = u + tag
                for j in range(r+1):
                    for gone in combinations(range(len(word)), j):
                        counts[tuple(v for idx, v in enumerate(word) if idx not in gone)] += weight
        return counts

    tests = 0
    for items, r in product(((1,), (2, 3), (3, 3)), range(1, 5)):
        _, _, pairs = stages(items, min(items))
        pred = lines(pairs, [(0, 1)] * len(items), 1)
        paths = traces(pairs, r)
        for j in range(r+1):
            by_word = records(paths, j, False)
            assert () not in by_word
            assert max(by_word.values()) == value(pred, 1, int(j == r))
        actual = records(paths, r, True)
        assert max(actual.values()) == value(pred, 2, 1)
        tests += 1
    print("guarded examples with expanded labels:", tests)


def one_sensor():
    """List every deletion outcome on the two bundles of Supplement A."""
    from check_constructions import counts, after
    tested = 0
    for r, n in product(range(1, 5), (2, 3, 4, 7, 12)):
        a, b, c, d = [tuple((i, j) for j in range(r)) for i in range(4)]
        p = [x+y for x, y in product((a, ()), [b] + [()]*(n-1))]
        q = [x for x in (c, d) for _ in range(n)]
        cp, cq = counts(p, r), counts(q, r)
        assert cp[()] == (n-1,)*r + (2*n-1,)
        assert all(all(x <= y for x, y in zip(v, cp[()])) for v in cp.values())
        assert tuple(map(max, zip(*cq.values()))) == (n,)*r + (2*n,)
        for silent, marked in product(range(4), repeat=2):
            if silent + marked == 0:
                continue
            suffix = [()]*silent + [("fork",)]*marked
            left = after(p, suffix, r)
            right = after(q, suffix, r)
            assert (2*n-1)*right <= 2*n*left <= (3*n-2)*right
            assert 2*left < 3*right
            if (n, silent, marked) == (4, 1, 2):
                assert [max(v[r]+2*v[r-1] for v in y.values()) for y in (cp, cq)] == [13, 12]
                assert (left, right) == (14, 16)
            for paths, score in ((cp, left), (cq, right)):
                assert score == max(max(silent*v[r]+marked*v[r-1], marked*v[r])
                                    for v in paths.values())
            if silent == marked == 1:
                assert (left, right) == (3*n-2, 2*n)
            tested += 1
    print("one-sensor and silent extensions:", tested)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    reductions()
    expanded_traces()
    one_sensor()

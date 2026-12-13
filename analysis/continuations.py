"""Worst ambiguity ratios under common extensions and contexts, without timing.

Run from the repository root with python3 -B analysis/continuations.py.
Regenerate only continuations.csv with --write. Inputs are archived integer hulls.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import accumulate, combinations
from math import gcd
import csv
import gzip
import json
import placement as data


def dot(x, y):
    return sum(a*b for a, b in zip(x, y))


def support(points, v):
    return max(dot(x, v) for x in points)


def rays(points):
    """Primitive rays of the normal fan restricted to the nonnegative orthant."""
    n = len(points[0])
    assert n in (2, 3)
    axes = [tuple(int(i == j) for j in range(n)) for i in range(n)]
    result = set(axes)
    for p in points:
        planes = axes + [tuple(a-b for a, b in zip(p, q)) for q in points if p != q]
        for active in combinations(planes, n-1):
            if n == 2:
                (a, b), = active
                v = (b, -a)
            else:
                (a, b, c), (x, y, z) = active
                v = (b*z-c*y, c*x-a*z, a*y-b*x)
            if max(v) <= 0:
                v = tuple(-x for x in v)
            if min(v) < 0 or not any(v) or any(dot(v, h) < 0 for h in planes):
                continue
            g = gcd(*v)
            result.add(tuple(x//g for x in v))
    return result


def interval(p, u):
    """On a cone of the denominator, the largest ratio occurs at a ray.

    Reverse the roles for the lower endpoint. Use both ray sets in one pass.
    """
    candidates = sorted((Fraction(support(p, v), support(u, v)), v)
                        for v in rays(p) | rays(u))
    return candidates[0], candidates[-1]


def single_sensor(p, q):
    """Attainable ratios using at most one new sensor (Supplement A.3).

    A suffix with a silent paths and b paths through a single label has
    two types of records. Losing the label gives a*A_r(w)+b*A_{r-1}(w)
    at a specified internal record w. Retaining it gives b*A_r(w).
    Both families give linear forms in the same nonnegative pair (a,b).
    """
    def lift(points):
        return sorted({(v[-1], v[-2]) for v in points} | {(0, max(v[-1] for v in points))})

    def ceiling(x, y):
        m, n = (tuple(map(max, zip(*a))) for a in (x, y))
        t = min(Fraction(1), Fraction(n[-1], n[-2])-1)
        return (m[-1] + t*m[-2]) / n[-1]

    left, right = lift(p), lift(q)
    (lo, v), (hi, w) = interval(left, right)
    baseline = Fraction(support(left, (1,0)), support(right, (1,0)))
    fixed = Fraction(support(left, (1,1)), support(right, (1,1)))
    lower, upper = 1/ceiling(q, p), ceiling(p, q)
    assert lower <= lo <= min(baseline, fixed) <= max(baseline, fixed) <= hi <= upper
    return dict(single_lower=lo, single_upper=hi,
                single_lower_ab=" ".join(map(str, v)), single_upper_ab=" ".join(map(str, w)),
                single_profile_lower=lower, single_profile_upper=upper,
                unextended=baseline, fixed_fork=fixed)


def profile_bound(p, q):
    """Sharp serial upper bound when only the two lists of H_j are given."""
    assert len(p) == len(q) and min(p+q) > 0
    assert sorted(p) == list(p) and sorted(q) == list(q)
    return sum(Fraction(x-y,z) for x,y,z in zip(p,(0,)+p[:-1],q))


def relation(lo, hi):
    if lo == hi == 1:
        return "equal"
    if hi < 1:
        return "lower"
    if lo > 1:
        return "higher"
    if lo == 1:
        return "higher_or_equal"
    if hi == 1:
        return "lower_or_equal"
    return "reversal"


def context_upper(upper, denominator, empty_a, empty_b):
    """Sharp maximum with bypasses. All vectors use cumulative coordinates."""
    gap = tuple(a-b for a, b in zip(empty_a, empty_b))
    return max(upper, 1 + max(Fraction(max(0, dot(gap, v)), support(denominator, v))
                              for v in rays(denominator)))


def empty_counts(n, edges):
    # Vertices have topological indices in both generators.
    counts = [[0, 0, 0] for _ in range(n)]
    counts[0][0] = 1
    for x, y, label in sorted(edges):
        assert x < y
        for j in range(label, 3):
            counts[y][j] += counts[x][j-label]
    return tuple(accumulate(counts[-1]))


def load_hulls(row, hashes):
    case = (row["family"], int(row["size_index"]), round(100*float(row["eta"])),
            int(row["rep"]), 40, row["placement"])
    n, edges, _, top, field = data.models.generate(case)
    assert (n, len(edges), top, field) == tuple(int(row[k]) for k in
                                              ("V", "E", "topology_seed", "sensor_seed"))
    assert data.digest(n, edges) == row["graph_sha256"]
    assert sum(x[2] for x in edges) == int(row["observed"]) == (40*len(edges)+50)//100
    with gzip.open(data.ROAD / "results" / (row["id"]+".json.gz"), "rt") as src:
        saved = json.load(src)
    assert saved["instance"]["graph_sha256"] == row["graph_sha256"]
    hulls = []
    for method in ("Exact1", "Exact2"):
        h = saved["hulls"][method]
        raw = "".join(" ".join(map(str, x))+"\n" for x in sorted(h)).encode()
        assert sha256(raw).hexdigest() == hashes[row["id"], method]
        # Exact1 stores layers. Exact2 already stores cumulative counts.
        points = [(a, a+b) for a, b in h] if method == "Exact1" else [tuple(v) for v in h]
        assert all(tuple(sorted(v)) == v and v[0] >= 0 for v in points)
        assert max(v[0] for v in points) == int(row["A"]) > 0
        assert max(v[1] for v in points) == int(row["x1"])
        hulls.append(points)
    return [(a, b) for a, b, _ in edges], hulls, empty_counts(n, edges)


def analyse():
    by_key = defaultdict(dict)
    for row in data.read("instances.csv"):
        if row["placement"] == "bernoulli":
            continue
        key = row["family"], int(row["V"]), row["eta"], int(row["rep"])
        assert row["placement"] not in by_key[key]
        by_key[key][row["placement"]] = row
    hashes = {(r["id"], r["method"]):r["hull_sha256"] for r in data.read("runs.csv")
              if r["status"] == "ok" and r["method"] in ("Exact1", "Exact2")}
    with (data.HERE / "pairs.csv").open() as src:
        pairs = list(csv.DictReader(src))
    assert len(by_key) == len(pairs) == 720
    for key, row in zip(sorted(by_key), pairs):
        assert key == (row["family"], int(row["V"]), row["eta"], int(row["rep"]))
        pe, p, ep = load_hulls(by_key[key]["path-priority"], hashes)
        ue, u, eu = load_hulls(by_key[key]["uniform-budget"], hashes)
        assert pe == ue
        identical = (by_key[key]["path-priority"]["graph_sha256"] ==
                     by_key[key]["uniform-budget"]["graph_sha256"])
        for policy, h in (("priority", p), ("uniform", u)):
            for name, v in (("A", (1,0,0)), ("one", (0,1,0)), ("two", (0,0,1)), ("weighted", (1,1,1))):
                assert support(h[1], v) == int(row[name+"_"+policy])
        for r in (1, 2):
            (lo, v), (hi, w) = interval(p[r-1], u[r-1])
            # No information about a shared maximizing word is used in these bounds.
            profiles = [tuple(max(col) for col in zip(*h[r-1])) for h in (p,u)]
            left, right = profiles
            profile_lo = 1 / profile_bound(right, left)
            profile_hi = profile_bound(left, right)
            assert profile_lo <= lo <= hi <= profile_hi
            a, b = ep[:r+1], eu[:r+1]
            low = 1 / context_upper(1/lo, p[r-1], b, a)
            high = context_upper(hi, u[r-1], a, b)
            assert low <= min(lo, 1) and high >= max(hi, 1)
            # Supplement A: sharp outer bounds conditional on the serial
            # endpoints. The two empty-record profiles cannot attain both.
            assert lo/(1+lo) <= low and high <= 1+hi
            assert low > lo/(1+lo) or high < 1+hi
            if r == 1:
                lower, upper = lo, hi
            else:
                assert lo <= lower <= upper <= hi
            if identical:
                assert lo == hi == low == high == 1
            single = single_sensor(p[r-1], u[r-1])
            assert lo <= single["single_lower"] <= single["single_upper"] <= hi
            assert profile_lo <= single["single_profile_lower"]
            assert single["single_profile_upper"] <= profile_hi
            yield dict(family=key[0], V=key[1], eta=key[2], rep=key[3], r=r,
                       lower=lo, upper=hi, lower_ray=" ".join(map(str, v)),
                       upper_ray=" ".join(map(str, w)), relation=relation(lo, hi),
                       profile_lower=profile_lo, profile_upper=profile_hi, identical_layout=int(identical),
                       **single,
                       empty_priority=" ".join(map(str, a)), empty_uniform=" ".join(map(str, b)),
                       context_min=low, context_max=high)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions when verifying the saved responses.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace only continuations.csv")
    args = parser.parse_args()
    rows = list(analyse())
    data.compare("continuations.csv", rows, args.write)
    print("Family, radius, relation counts (priority relative to uniform)")
    for family in ("G1", "G2"):
        for radius in (1, 2):
            print(family, radius, dict(Counter(x["relation"] for x in rows
                  if x["family"] == family and x["r"] == radius)))
    for radius in (1, 2):
        sample = [x for x in rows if x["r"] == radius]
        # Compare the fixed fork with all single-sensor extensions.
        cross = [x for x in sample if x["single_lower"] < 1 < x["single_upper"]]
        fixed = [x for x in sample if (x["fixed_fork"]-1)*(x["unextended"]-1) < 0]
        assert all(x in cross for x in fixed)
        print("radius", radius, "one-sensor reversals:", len(cross),
              "including fixed fork versus unextended:", len(fixed))
        for x in cross:
            if x not in fixed:
                print("missed by the fixed fork:", *(x[k] for k in
                      ("family", "V", "eta", "rep", "unextended", "fixed_fork", "single_lower",
                       "single_upper", "single_lower_ab", "single_upper_ab")))
        ties = [x for x in sample if x["family"]=="G2" and x["relation"]=="equal"]
        print("G2 serial ties:", len(ties), "of which identical layouts:",
              sum(x["identical_layout"] for x in ties))
        for label, key, test in (("priority better", "upper", lambda v: v < 1),
                                 ("uniform better", "lower", lambda v: v > 1)):
            print("radius", radius, label, "strict profile certificates:",
                  sum(test(x["profile_"+key]) for x in sample), "of",
                  sum(test(x[key]) for x in sample))
    # Compare the interval with the three coordinate queries at radius two.
    with (data.HERE / "pairs.csv").open() as src:
        matched = list(csv.DictReader(src))
    two = [x for x in rows if x["r"] == 2]
    n = Counter()
    assert len(two) == len(matched)
    for row, x in zip(matched, two):
        assert all(str(x[k]) == row[k] for k in ("family", "V", "eta", "rep"))
        a, b, c, w = (Fraction(int(row[k+"_priority"]), int(row[k+"_uniform"]))
                      for k in ("A", "one", "two", "weighted"))
        axis_lo, axis_hi = min(a,b,c), max(a,b,c)
        lo, hi = x["lower"], x["upper"]
        assert lo <= axis_lo <= axis_hi <= hi and lo <= w <= hi
        reversal = lo < 1 < hi
        n["interval reversals"] += reversal
        n["A vs H2"] += (a-1)*(c-1) < 0
        n["H2 vs W2"] += (c-1)*(w-1) < 0
        missed = int(lo < axis_lo) + int(axis_hi < hi)
        n["missing at least one endpoint"] += missed > 0
        n["missing both endpoints"] += missed == 2
        n["reversals with a missed endpoint"] += reversal and missed > 0
        if a == b == c and lo != hi:
            n["equal coordinate ratios, nonconstant interval"] += 1
    print("Radius two:", dict(n))
    print("Strict reversals with bypasses, by radius:", dict(Counter(x["r"] for x in rows
          if x["context_min"] < 1 < x["context_max"])))
    outside = [x for x in rows if x["context_min"] < min(1, x["lower"])
               or x["context_max"] > max(1, x["upper"])]
    print("Context ranges extending beyond the serial interval and one:", len(outside))
    for x in outside:
        print(*(x[k] for k in ("family", "V", "eta", "rep", "r", "lower", "upper",
                              "context_min", "context_max")))

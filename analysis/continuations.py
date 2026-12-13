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
        for policy, h in (("priority", p), ("uniform", u)):
            for name, v in (("A", (1,0,0)), ("one", (0,1,0)), ("two", (0,0,1)), ("weighted", (1,1,1))):
                assert support(h[1], v) == int(row[name+"_"+policy])
        for r in (1, 2):
            (lo, v), (hi, w) = interval(p[r-1], u[r-1])
            a, b = ep[:r+1], eu[:r+1]
            low = 1 / context_upper(1/lo, p[r-1], b, a)
            high = context_upper(hi, u[r-1], a, b)
            assert low <= min(lo, 1) and high >= max(hi, 1)
            if r == 1:
                lower, upper = lo, hi
            else:
                assert lo <= lower <= upper <= hi
            yield dict(family=key[0], V=key[1], eta=key[2], rep=key[3], r=r,
                       lower=lo, upper=hi, lower_ray=" ".join(map(str, v)),
                       upper_ray=" ".join(map(str, w)), relation=relation(lo, hi),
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
    print("Strict reversals with bypasses, by radius:", dict(Counter(x["r"] for x in rows
          if x["context_min"] < 1 < x["context_max"])))

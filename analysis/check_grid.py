"""Check Fig. 9(a), row 12 by listing all paths and all two-loss records.

Run separately with python3 -B analysis/check_grid.py. This independent
calculation uses only instances.csv. It does not use the graph generator,
the response hulls or the results of the paired analyses.
"""
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from math import comb
from pathlib import Path
import csv


def seed(*args):
    raw = "/".join(map(str, (20261206,) + args)).encode()
    return int.from_bytes(sha256(raw).digest()[:8], "big")


def paths(x, y):
    return comb(x+y, x)


def layout(row):
    """Compute the path loads with binomial coefficients on the plain grid."""
    field = seed("G1", 1, 11, "sensors")
    assert field == int(row["sensor_seed"])
    edges, score = [], {}
    for u in range(6*22):
        y, x = divmod(u, 6)
        for v in (u+1, u+6):
            g, f = divmod(v, 6)
            if f < x or g == 22:
                continue
            edges.append((u, v))
            load = paths(x, y)*paths(5-f, 21-g) if row["placement"] == "path-priority" else 0
            score[u, v] = (-load, seed(field, u, v))
    k = (40*len(edges)+50)//100
    selected = sorted(edges, key=score.get)[:k]
    mask = {e: 1 << j for j, e in enumerate(selected)}
    raw = f"132 {len(edges)}\n" + "".join(
        f"{u} {v} {int((u, v) in mask)}\n" for u, v in edges)
    assert sha256(raw.encode()).hexdigest() == row["graph_sha256"]
    return mask


def deletions(word, k):
    """Clear k bits in increasing order. Topology fixes the order of labels."""
    if k == 0:
        yield word
        return
    bits = word
    while bits:
        z = bits & -bits
        bits ^= z
        if k == 1:
            yield word ^ z
        else:
            higher = bits
            while higher:
                b = higher & -higher
                higher ^= b
                yield word ^ z ^ b


def enumerate_records(row):
    mask = layout(row)
    traces = Counter()
    for east in combinations(range(26), 5):
        word = u = 0
        for j in range(26):
            v = u + (1 if j in east else 6)
            word |= mask.get((u, v), 0)
            u = v
        assert u == 131
        traces[word] += 1
    n = sum(traces.values())
    assert n == paths(5, 21)
    groups = defaultdict(list)
    for word, freq in traces.items():
        groups[bin(word).count("1")].append((word, freq))

    # Process one record length at a time. Pack the three exact counts
    # in radix n+1, as each deletion count contributes at most n paths.
    radix = n+1
    points, records = set(), 0
    for length in range(max(groups)+1):
        table = Counter()
        for k in (0, 1, 2):
            for word, freq in groups.get(length+k, ()):
                inc = freq * radix**k
                for record in deletions(word, k):
                    table[record] += inc
        records += len(table)
        for packed in set(table.values()):
            upper, z = divmod(packed, radix)
            t, s = divmod(upper, radix)
            points.add((z, z+s, z+s+t))
    assert max(x[0] for x in points) == int(row["A"])
    assert max(x[1] for x in points) == int(row["x1"])
    print(row["placement"], "paths", n, "distinct traces", len(traces),
          "distinct records", records, "different count vectors", len(points))
    return points


def scores(points, a, b):
    empty = max(a*x[2] + b*x[1] for x in points)
    kept = b * max(x[2] for x in points)
    return empty, kept, max(empty, kept)


def main():
    source = Path(__file__).resolve().parents[1] / "corridor_case_study" / "instances.csv"
    with source.open() as f:
        data = {r["placement"]: r for r in csv.DictReader(f)
                if r["family"] == "G1" and int(r["V"]) == 132 and float(r["eta"]) == 0
                and int(r["rep"]) == 11 and r["placement"] != "bernoulli"}
    p, q = (enumerate_records(data[x]) for x in ("path-priority", "uniform-budget"))
    for a, b in ((1, 0), (1, 1), (3, 4)):
        print("a,b", a, b, "P and Q (empty, kept, max)", scores(p, a, b), scores(q, a, b))
    assert scores(p, 1, 0)[2] < scores(q, 1, 0)[2]

    # One P record maximizes both coordinates. Its 'kept' alternative
    # cannot beat Q. For a>0 solve all linear inequalities in b/a.
    top = tuple(map(max, zip(*p)))
    assert top in p and max(y[2] for y in q) > top[2]
    lower = Fraction(0)
    upper = Fraction(top[2], max(y[2] for y in q) - top[1])
    for _, q1, q2 in q:
        gap = top[1] - q1
        if gap > 0:
            lower = max(lower, Fraction(q2 - top[2], gap))
        elif gap < 0:
            upper = min(upper, Fraction(q2 - top[2], gap))
        else:
            assert top[2] > q2
    print("Strict reversal if and only if", lower, "< b/a <", upper)
    yes = []
    for n in range(1, 8):
        for a in range(n+1):
            b = n-a
            larger = scores(p, a, b)[2] > scores(q, a, b)[2]
            assert larger == (a > 0 and lower < Fraction(b, a) < upper)
            if larger:
                yes.append((a, b))
    assert yes == [(3, 4)]
    print("Reversals with up to seven suffix paths:", yes)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions.")
    main()

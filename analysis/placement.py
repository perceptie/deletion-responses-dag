#!/usr/bin/env python3
"""Post hoc, untimed contrasts and constructive one-deletion certificates.

From the repository root run python3 -B analysis/placement.py. Use --write
to regenerate the two derived CSV files. The four original suites are read-only.
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
ROAD = HERE.parent / "corridor_case_study"
sys.path.insert(0, str(ROAD))
import models


def read(name):
    with (ROAD / name).open(encoding="utf8") as src:
        yield from csv.DictReader(src)


def digest(n, edges):
    graph = f"{n} {len(edges)}\n" + "".join(f"{u} {v} {o}\n" for u, v, o in edges)
    return hashlib.sha256(graph.encode()).hexdigest()


def arms(n, edges):
    """Recover each parallel bundle directly from the unlabelled corridor."""
    adj = [[] for _ in range(n)]
    for j, (u, v, _) in enumerate(edges):
        adj[u].append((j, v))
    merges = {v for v, d in Counter(v for _, v, _ in edges).items() if d > 1}
    u = 0
    while u != n - 1:
        if len(adj[u]) == 1:   # forced tail
            u = adj[u][0][1]
            continue
        bundle = []
        for j, v in adj[u]:
            path = [j]
            while len(adj[v]) == 1:
                # A merge followed by a forced tail also ends a bundle.
                if v in merges:
                    break
                h, v = adj[v][0]
                path.append(h)
            bundle.append((v, path))
        assert len({v for v, _ in bundle}) == 1
        u = bundle[0][0]
        yield sorted((p for _, p in bundle), key=lambda p: (len(p), p))


def exact_one(edges, stages):
    """Enumerate nondominated (exact, one miss) pairs by serial convolution."""
    state = [(1, 0)]
    for bundle in stages:
        sizes = Counter(sum(edges[i][2] for i in path) for path in bundle)
        pairs = [(sizes[0], sizes[1])]
        if len(bundle) > sizes[0]:
            # Nonempty records are private. Any partial nonempty
            # record (0,1) is dominated in cumulative counts by (1,0).
            pairs.append((1, 0))
        scores = sorted({(a*c, a*d + b*c) for a, b in state for c, d in pairs},
                        reverse=True)
        state, best = [], -1
        for a, b in scores:
            if a + b > best:
                state.append((a, b))
                best = a + b
    return max(a for a, _ in state), max(a + b for a, b in state)


def construct(n, edges, budget, b):
    stages = list(arms(n, edges))
    targets = [p for group in stages for p in group[1:]]
    assert len(targets) == b and all(len(p) >= 2 for p in targets)
    selected = {p[j] for p in targets for j in (0, 1)}
    assert len(selected) == 2*b
    if budget < len(selected):
        return stages, None
    spare = [i for i in range(len(edges)) if i not in selected]
    selected.update(spare[:budget - len(selected)])
    marked = [(u, v, int(i in selected)) for i, (u, v, _) in enumerate(edges)]
    assert sum(o for _, _, o in marked) == budget
    assert exact_one(marked, stages) == (1, 1)
    return stages, digest(n, marked)


def case(r):
    with gzip.open(ROAD / "results" / (r["id"] + ".json.gz"), "rt") as f:
        saved = json.load(f)
    assert saved["instance"]["graph_sha256"] == r["graph_sha256"]
    hull = saved["hulls"]["Exact2"]
    assert max(map(sum, hull)) == int(r["d111"])
    assert max(a + b for a, b in saved["hulls"]["Exact1"]) == int(r["x1"])
    return (int(r["x1"]), max(p[2] for p in hull), int(r["d111"]))


def analyse():
    bound = {r["id"]: int(r["x1"]) for r in read("runs.csv")
             if r["method"] == "CycleBound" and r["placement"] == "uniform-budget"}
    cells = defaultdict(dict)
    for r in read("instances.csv"):
        if r["placement"] != "bernoulli":
            key = r["family"], int(r["V"]), r["eta"], int(r["rep"])
            assert r["placement"] not in cells[key]
            cells[key][r["placement"]] = r
    assert len(cells) == 720
    pairs, constructions = [], []
    topologies = {}
    for (fam, n, eta, rep), rows in sorted(cells.items()):
        p, u = rows["path-priority"], rows["uniform-budget"]
        assert all(p[k] == u[k] for k in ("E", "b", "observed", "sensor_seed", "topology_seed"))
        q = int(p["observed"])
        assert q == (40*int(p["E"])+50)//100
        ap, au = int(p["A"]), int(u["A"])
        d, residue = divmod(bound[u["id"]], au)
        assert residue == 0 and d >= 1
        d -= 1
        ceilings = (au*(1+d), au*(1+d+math.comb(d, 2)), au*(3+2*d+math.comb(d, 2)))
        record = dict(family=fam, V=n, eta=eta, rep=rep, sensors=q, A_priority=ap,
                      A_uniform=au, d_uniform=d)
        for name, x, y, lo, hi in zip(("one", "two", "weighted"), case(p), case(u),
                                      (ap, ap, 3*ap), ceilings):
            assert x >= lo and y <= hi
            record.update({name+"_priority": x, name+"_uniform": y,
                           name+"_certified_worse": int(lo > hi)})
        pairs.append(record)
        if fam == "G2":
            b = int(p["b"])
            for row in (u, p):
                size, edges, *_ = models.generate(
                    (fam, int(row["size_index"]), round(float(eta)*100), rep, 40, row["placement"]))
                assert size == n and digest(n, edges) == row["graph_sha256"]
                if row is u:
                    stages, witness = construct(n, edges, q, b)
                    base = [(i, j) for i, j, _ in edges]
                assert base == [(i, j) for i, j, _ in edges]
                assert exact_one(edges, stages) == (int(row["A"]), int(row["x1"]))
            topology = tuple(sorted(base))
            # Count labelled topologies only once across paired seed settings.
            assert topologies.setdefault(topology, witness) == witness
            constructions.append(dict(V=n, eta=eta, rep=rep, E=p["E"], sensors=q,
                threshold=2*b, feasible=int(q >= 2*b), uniform=u["x1"], priority=p["x1"],
                witness_sha256=witness or "NA"))
    assert len(constructions) == 360
    return pairs, constructions, topologies


def timed_corridors():
    """Compare kernel and process times on the same 20 Bernoulli trials."""
    times = defaultdict(dict)
    for row in read("runs.csv"):
        if (row["family"] == "G2" and int(row["V"]) == 2048
                and float(row["eta"]) == .15 and row["placement"] == "bernoulli"
                and float(row["theta"]) == .4 and row["method"] in ("Exact1", "SP")):
            assert row["status"] == "ok" and row["method"] not in times[row["id"]]
            times[row["id"]][row["method"]] = row
    assert len(times) == 20
    for field in ("kernel_ms", "wall_ms"):
        general, sp = ([float(t[method][field]) for t in times.values()]
                       for method in ("Exact1", "SP"))
        print(field, "Exact1/SP medians:", median(general), median(sp),
              "SP faster:", sum(s < g for s, g in zip(sp, general)), "of", len(times))


def compare(name, records, write):
    buf = io.StringIO()
    dest = csv.DictWriter(buf, fieldnames=list(records[0]), lineterminator="\n")
    dest.writeheader()
    dest.writerows(records)
    target = HERE / name
    if write:
        target.write_text(buf.getvalue(), encoding="utf8")
    elif target.read_text(encoding="utf8") != buf.getvalue():
        raise ValueError(f"Derived records differ: {target.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace only the two derived CSV files")
    args = parser.parse_args()
    pairs, plans, topologies = analyse()
    compare("pairs.csv", pairs, args.write)
    compare("corridors.csv", plans, args.write)
    print("Matched deployments:", len(pairs), "corridors:", len(plans),
          "constructed:", sum(t["feasible"] for t in plans))
    print("Distinct numbered corridor topologies:", len(topologies),
          "feasible:", sum(v is not None for v in topologies.values()))
    print("Weighted worse but unweighted better:",
          sum(t["weighted_priority"] > t["weighted_uniform"] and
              t["two_priority"] < t["two_uniform"] for t in pairs))
    timed_corridors()
    for name in ("one", "two", "weighted"):
        print(name, "worse:", sum(t[name+"_priority"] > t[name+"_uniform"] for t in pairs),
              "certified:", sum(t[name+"_certified_worse"] for t in pairs))
    for fam, n in sorted({(t["family"], t["V"]) for t in pairs}):
        group = [t for t in pairs if (t["family"], t["V"], t["eta"]) == (fam, n, "0.15")]
        assert len(group) == 20
        print(fam, n, end="")
        for name in ("one", "two", "weighted"):
            ratios = [Fraction(t[name+"_priority"], t[name+"_uniform"]) for t in group]
            print(f"  {name} {float(median(ratios)):.5g} {median(map(math.log2,ratios)):+.3f}"
                  f" ({sum(x>1 for x in ratios)} worse, {sum(x==1 for x in ratios)} ties,"
                  f" {sum(t[name+'_certified_worse'] for t in group)} certified)", end="")
        print()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled.")
    main()

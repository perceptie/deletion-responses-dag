"""Rebuild synthesis summary CSV tables from completed raw results."""
import csv
import json
import math
import statistics as st
from collections import Counter, defaultdict
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"


def table(header, rows):
    return "\n".join("|" + "|".join(map(str, row)) + "|" for row in [header, ["---"] * len(header), *rows])


def save(name, rows):
    with (OUT / name).open("w") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def fit(xs, ys):
    x, y = list(map(math.log, xs)), list(map(math.log, ys))
    xm, ym = st.mean(x), st.mean(y)
    beta = sum((a - xm) * (b - ym) for a, b in zip(x, y)) / sum((a - xm) ** 2 for a in x)
    b0 = ym - beta * xm
    tot = sum((b - ym) ** 2 for b in y)
    return beta, math.exp(b0), 1 - sum((b - b0 - beta * a) ** 2 for a, b in zip(x, y)) / tot


def main():
    inputs = [json.loads(l) for l in (OUT / "inputs.jsonl").open()]
    info = {t["id"]: t for t in inputs}
    assert len(info) == len(inputs)
    graph = defaultdict(dict)
    metrics = []
    for row in csv.DictReader((OUT / "graphs.csv").open()):
        for k in ("V", "E", "B", "c", "depth", "O", "materialized"):
            row[k] = int(row[k])
        assert row["B"] == row["V"] + row["E"] and row["c"] == row["E"] - row["V"] + 1
        assert row["mode"] not in graph[row["id"]]
        graph[row["id"]][row["mode"]] = row
        metrics.append(row)
    assert set(info) == set(graph)
    assert all(len(graph[t["id"]]) == {"2A": 9, "2B": 6, "2C": 4, "2D": 9, "control": 9}[t["exp"]] for t in inputs)
    normT, normD = "TTSP-Norm", "DAG-Norm"
    best, rad, group = "DAG-Shared-Best", "DAG-Shared-Radix", "DAG-Shared-Group"
    checks = [t for t in inputs if t["exp"] in ("2D", "control")]
    assert len(checks) == len({tuple(map(tuple, t["terms"])) for t in checks}) == 1600
    assert all(r["verified"] == "1" for t in checks for r in graph[t["id"]].values())
    materialized = sum(r["materialized"] for r in metrics)
    verified = sum(r["verified"] == "1" for r in metrics)

    # 2A fixed-width grid & fits
    fa = [t for t in inputs if t["exp"] == "2A"]
    cells = defaultdict(list)
    for t in fa:
        cells[t["axis"], t["m"], t["A"], int(Q(t["rho"])), t["kind"]].append(t)
    slopecells = []
    for (axis, m, A, r, kind), ts in cells.items():
        for mode in graph[ts[0]["id"]]:
            vals = [graph[t["id"]][mode] for t in ts]
            slopecells.append(dict(
                axis=axis, m=m, A=A, rho=r, kind=kind, mode=mode, n=len(ts),
                distinct=len({tuple(map(tuple, t["terms"])) for t in ts}),
                **{"mean_" + k: str(Q(sum(v[k] for v in vals), len(vals))) for k in ("V", "E", "B", "O", "depth", "c")},
            ))
    save("fixed_grid.csv", slopecells)
    fits = []
    for m in (1, 2, 4, 8):
        for A in (16, 256, 65536):
            for mode in (normD, normT):
                xs = [512, 1024, 2048, 4096]
                ys = [st.mean(graph[t["id"]][mode]["V"] for t in cells["rho", m, A, x, "random"]) for x in xs]
                beta, scale, r2 = fit(xs, ys)
                fits.append(dict(m=m, A=A, mode=mode, rho_min=512, rho_max=4096, beta=beta, multiplier=scale, R2=r2))
    save("fixed_fit.csv", fits)
    for t in fa:
        if t["m"] == 1 and Q(t["rho"]) > 0:
            r = int(Q(t["rho"]))
            expected = 4 * t["ell"] + math.isqrt(4 * r - 1)
            assert graph[t["id"]][normD]["V"] == expected and graph[t["id"]][normT]["V"] == 4 * t["ell"] + r
    corrected = []
    for A in (16, 256, 65536):
        ell = A.bit_length()
        xs = [512, 1024, 2048, 4096]
        for mode, offset in ((normD, 4 * ell - 1), (normT, 4 * ell)):
            ys = [graph[cells["rho", 1, A, r, "random"][0]["id"]][mode]["V"] - offset for r in xs]
            beta, multiplier, r2 = fit(xs, ys)
            corrected.append(dict(A=A, mode=mode, known_additive_offset=offset, beta=beta, multiplier=multiplier, R2=r2, measured_vertex_residual=ys))
    save("fixed_fit_adjusted.csv", corrected)

    # 2B growing width
    bdata = []
    for axis in ("separating", "convex"):
        for m in (3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128):
            ts = [t for t in inputs if t["exp"] == "2B" and t["axis"] == axis and t["m"] == m]
            vs = [graph[t["id"]] for t in ts]
            ratios = [Q(v[normT]["B"], v[best]["B"]) for v in vs]
            wins = sum(v[best]["B"] < min(v[normT]["B"], v[normD]["B"]) for v in vs)
            totals = {mode: sum(v[mode]["B"] for v in vs) for mode in (normT, normD, rad, group, best)}
            bdata.append(dict(
                axis=axis, m=m, n=len(ts), wins=wins,
                median_ratio=str(st.median(ratios)), min_ratio=str(min(ratios)), max_ratio=str(max(ratios)),
                **{mode: str(Q(total, len(ts))) for mode, total in totals.items()},
                H=ts[0].get("family_entropy_bits", ""), W_S_bound=ts[0].get("W_TTSP_lower", ""),
                W_D_bound=ts[0].get("W_DAG_lower", ""), W_D_ceil=ts[0].get("W_DAG_lower_ceil", ""),
            ))
    save("growing_width.csv", bdata)
    cross = {axis: min(v["m"] for v in bdata if v["m"] >= 4 and v["axis"] == axis and v["wins"] == 30) for axis in ("separating", "convex")}

    # 2C sharing phase
    cdata = []
    for m in (4, 8, 16, 32, 64, 128, 256):
        for ell in (4, 8, 12, 16, 24, 32, 48, 64, 96, 128):
            ts = [t for t in inputs if t["exp"] == "2C" and t["m"] == m and t["ell"] == ell]
            ratios = [Q(graph[t["id"]][rad]["B"], graph[t["id"]][group]["B"]) for t in ts]
            cdata.append(dict(
                m=m, ell=ell, n=len(ts), radix_wins=sum(q < 1 for q in ratios),
                group_wins=sum(q > 1 for q in ratios), ties=sum(q == 1 for q in ratios),
                median=str(st.median(ratios)) if ratios else "",
                minimum=str(min(ratios)) if ratios else "",
                maximum=str(max(ratios)) if ratios else "",
            ))
    save("sharing_phase.csv", cdata)
    pairs = []
    for t in inputs:
        if t["exp"] == "2C":
            v = graph[t["id"]]
            pairs.append(dict(id=t["id"], m=t["m"], ell=t["ell"], B_radix=v[rad]["B"], B_group=v[group]["B"], B_TTSP=v[normT]["B"], radix_over_group=str(Q(v[rad]["B"], v[group]["B"]))))
    save("sharing_pairs.csv", pairs)
    feasible = [c for c in cdata if c["n"]]
    mixed = sum(c["radix_wins"] > 0 and c["group_wins"] > 0 for c in feasible)

    # 2D depth savings
    depth = [t for t in checks if t["exp"] == "2D"]
    savings = []
    for t in depth:
        v = graph[t["id"]]
        for nm, mn in ((normT, "TTSP-MinDepth"), (normD, "DAG-MinDepth"), (best, "DAG-Shared-MinDepth")):
            savings.append(dict(id=t["id"], d_star=t["d_star"], mode=mn, vertices_saved=v[nm]["V"] - v[mn]["V"], budget_saved=v[nm]["B"] - v[mn]["B"], depth_before=v[nm]["depth"], depth_after=v[mn]["depth"]))
    save("depth_savings.csv", savings)

    rays = list(csv.DictReader((OUT / "frontier_rays.csv").open()))
    assert len(rays) == 198
    print("report", len(inputs), len(metrics), materialized, verified, "crossovers", cross, "phase", len(feasible), mixed)


if __name__ == "__main__":
    main()

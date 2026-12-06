"""Read-only canonical fingerprints of deterministic experimental records."""
import csv
import hashlib
import json
from pathlib import Path


def fingerprint(path, drop=(), keep=()):
    if path.suffix == ".csv":
        with path.open() as stream:
            rows = [{k: v for k, v in row.items() if k not in drop and (not keep or k in keep)} for row in csv.DictReader(stream)]
    elif path.suffix == ".jsonl":
        with path.open() as stream:
            rows = [json.loads(line) for line in stream]
    else:
        rows = [json.loads(path.read_text())]
    lines = sorted(json.dumps(r, sort_keys=True, separators=(",", ":")) for r in rows)
    return hashlib.sha256(("\n".join(lines) + "\n").encode()).hexdigest()


def specification():
    s = "synthesis_and_treewidth/synthesis/results/"
    a = "auditing_and_multideletion/auditing/results/"
    t = "synthesis_and_treewidth/treewidth/results/"
    v = "auditing_and_multideletion/envdp/results/"
    rows = []

    def add(folder, files, drop=(), keep=()):
        rows.extend((folder + f, drop, keep) for f in files)

    add(s, ["graphs.csv"], ("cpu_ms", "wall_ms"))
    add(s, ["inputs.jsonl", "frontier_rays.csv", "frontier_points.csv", "infeasible.json"])
    add(t, ["v3c_tw_random_raw.csv", "v3c_tw_explicit.csv", "v3c_tw_collapse.csv"], ("cpu",))
    add(v, ["v3a_sp_raw.csv", "v3a_sp_sanity.csv"], ("cpu", "kernel_ms", "peak_rss_kib"))
    add(a, ["dense_summary.json", "suite1_summary.json", "structural_detail.json", "reduction_mixed.jsonl", "suite1_small_cases.csv"])
    add(a, ["3d_curves.csv", "3d_frontier.csv"], ("ms", "rss_kib"))
    add(a, ["3a_raw.csv", "3b_raw.csv"], keep=("sha256", "seed", "config", "method", "V", "E", "family", "size", "ablation"))
    add(a, ["3c_raw.csv"], keep=("sha256", "seed", "config", "family", "V", "E", "accept", "expected", "A", "Z", "B1", "delta", "correct", "H"))
    for probe, files in {
        "probe1_r2_context": ["context.json", "r3.json", "r2_cases.jsonl", "r2_failures.json", "r2_summary.json"],
        "probe2_tw_capacity": ["codec.json", "extremal.json", "capacity.json"],
        "round2_probeA_general_r": ["contexts.json", "unit.json", "circuit_check.json", "physical.json", *[f"full_{i}.json" for i in range(1, 11)]],
        "round2_probeB_ttsp_hierarchy": ["grammar.json", "certify.json", "digit_search.json", "bounded_verify.json", "topology.json", "distributed.json", "families.json"],
    }.items():
        for f in files:
            rows.append(("certificates/" + probe + "/" + f, (), ()))
    return rows


def check(root):
    expected = json.loads((root / "baseline_sha256.json").read_text())
    assert set(expected) == {path for path, *_ in specification()}
    for path, drop, keep in specification():
        assert fingerprint(root / path, drop, keep) == expected[path], f"deterministic fields differ: {path}"
    return len(expected)

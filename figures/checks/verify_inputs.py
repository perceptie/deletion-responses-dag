"""Recompute all eight data extracts from the frozen 23 December input tables."""
import argparse
import csv
import hashlib
import io
import json
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from collect_data import collect

ROOT = Path(__file__).resolve().parent / "raw"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(rel, sha=None):
    path = (ROOT / rel.removeprefix("figures/")).resolve()
    path.relative_to(ROOT)
    data = path.read_bytes()
    if sha is not None and digest(data) != sha:
        raise ValueError(f"Input hash mismatch: {rel}")
    return data


def verify_plot_inputs():
    manifest = checked("figures/inputs/INPUTS.sha256")
    files = {}
    for line in manifest.decode().splitlines():
        sha, name = line.split()
        name = name.removeprefix("./")
        files[name] = checked("figures/inputs/" + name, sha)
    assert len(files) == 13  # twelve inputs and the licence
    saved = set()

    def compare(tag, values):
        raw = json.dumps(values, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
        path = ROOT.parents[1] / "AMC/data" / (tag + ".json")
        if path.read_bytes() != raw.encode("utf-8"):
            raise ValueError(f"Unmatched plot data for {tag}")
        print(tag, digest(raw.encode("utf-8")))
        saved.add(tag)

    collect(checked, compare)
    groups = defaultdict(dict)
    raw = files["corridor_case_study/runs.csv"]
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
        if (row["placement"], row["theta"], row["eta"]) != ("bernoulli", "0.4", "0.15"):
            continue
        method = row["method"]
        if method not in ("Exact1", "F1_10", "SP", "Exact2", "F2_10"):
            continue
        key = row["family"], int(row["V"]), method
        pair = row["id"], row["graph_sha256"]
        assert row["status"] == "ok" and pair not in groups[key]
        groups[key][pair] = [int(row["rep"]), row["kernel_ms"], row["wall_ms"]]
    assert len(groups) == 54
    values = []
    for (family, size, method), rows in sorted(groups.items()):
        ref = groups[family, size, "Exact1"]
        assert rows.keys() == ref.keys()
        assert all(v[0] == ref[i][0] for i, v in rows.items())
        assert sorted(v[0] for v in rows.values()) == list(range(20))
        values.append([family, size, method, sorted(rows.values())])
    compare("timing", values)
    assert saved == {p.stem for p in (ROOT.parents[1] / "AMC/data").glob("*.json")} and len(saved) == 8
    print("All eight plot inputs reproduced. Timing groups: 54, with 20 paired instances each.")



if __name__ == '__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    verify_plot_inputs()
    for name in ('pairs.csv','continuations.csv'):
        assert (ROOT/'inputs/analysis'/name).read_bytes()==(ROOT.parents[1]/'AMC/data'/name).read_bytes()

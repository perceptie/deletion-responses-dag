"""Portable launch routines for the sealed synthesis sources."""
import argparse
import csv
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter


def pin(queue):
    os.sched_setaffinity(0, {queue.get()})


def sanity():
    from compiler import compile_graph
    from verify import inspect, is_ttsp
    for mode, size, ttsp in [("TTSP-MinDepth",(11,19),True), ("DAG-MinDepth",(7,15),False)]:
        g, _ = compile_graph(((1,9),),mode)
        lines, depth, _, _ = inspect(g)
        if ((g.n,len(g.edges)), depth, lines, is_ttsp(g)) != (size, 1, ((1,9),), ttsp):
            raise ValueError(f"synthesis graph or envelope mismatch: {mode}")
    print("PASS x+9: TTSP (11,19,1), DAG (7,15,1); both physical envelopes match")


def verify_receipt(root):
    # Recreate the historical receipt's file view without changing a delivered byte.
    # Use copies so an accidental write by a checker cannot affect the original.
    original = Path(__file__).with_name("synthesis_run_all.sh.original")
    receipt = json.loads((root/"results/delivery_sha256.json").read_text())
    with tempfile.TemporaryDirectory(prefix="dag_receipt_") as scratch:
        stage = Path(scratch)
        for name in [*receipt, "results/delivery_sha256.json"]:
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError(f"invalid receipt path: {name}")
            dest = stage/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original if name=="run_all.sh" else root/name, dest)
        subprocess.run([sys.executable, "-B", stage/"src/receipt.py", "--verify"], check=True)
    sanity()


def suite_run(root, jobs, *, pinned=True):
    # Use the archived case generator and per-case compiler verbatim. Only the
    # original host-bound outer driver and environment inventory are replaced.
    from suite import MASTER_SEED, cases, run_case
    out = root/"results"
    if not pinned:
        if (root / "hardware_manifest.json").exists():
            raise FileExistsError("Use an empty output directory for recomputation")
        out.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    before = perf_counter()
    workload, holes = cases()
    (out/"infeasible.json").write_text(json.dumps(holes, indent=2))
    cols = ("id mode V E B c O depth choice materialized cpu_ms wall_ms c_LB V_LB "
            "B_LB c_ratio V_ratio B_ratio actual_words empty_a empty_b verified").split()
    with (out/"inputs.jsonl").open("w") as inp, (out/"graphs.csv").open("w",newline="") as stream:
        rows = csv.DictWriter(stream,fieldnames=cols)
        rows.writeheader()
        pool_options = {}
        if pinned:
            from multiprocessing import SimpleQueue
            cpus = sorted(os.sched_getaffinity(0))
            assert len(cpus) == jobs
            queue = SimpleQueue()
            for cpu in cpus:
                queue.put(cpu)
            pool_options = dict(initializer=pin, initargs=(queue,))
        with ProcessPoolExecutor(max_workers=jobs, **pool_options) as pool:
            for count, (info, records) in enumerate(pool.map(run_case,workload,chunksize=4),1):
                inp.write(json.dumps(info,separators=(",",":"))+"\n")
                rows.writerows(records)
                if count%500==0:
                    print(f"completed {count}/{len(workload)}",flush=True)
    manifest = dict(hostname="local-worker", affinity_pinned=pinned, os=platform.platform(), python=platform.python_version(),
                    logical_cpus=os.cpu_count(), pool_workers=jobs, seed=MASTER_SEED,
                    started_utc=started, finished_suite_utc=datetime.now(timezone.utc).isoformat(),
                    suite_seconds=round(perf_counter()-before,3),
                    source_sha256={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in sorted((root/"src").glob("*.py"))},
                    portable_driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (root/"hardware_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(f"finished {len(workload)} inputs",flush=True)


def summarize(root):
    report = root / "results" / "synthesis_summary.txt"
    hw = json.loads((root / "hardware_manifest.json").read_text())
    report.write_text(
        f"Host {hw['hostname']}, Python {hw['python']}, {hw['pool_workers']} workers, "
        f"seed {hw['seed']}, suite_seconds={hw['suite_seconds']:.1f}\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["verify","suite","summary","recompute"],
                        help="suite pins Linux workers. recompute checks results without pinning in a fresh source tree. verify needs a historical delivery receipt.")
    parser.add_argument("root", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    root = args.root.resolve()
    sys.path.insert(0,str(root/"src"))
    if args.action=="recompute":
        if not __debug__:
            parser.error("Recomputation requires Python assertions")
        sanity()
        suite_run(root, args.jobs, pinned=False)
    elif args.action=="verify":
        verify_receipt(root)
    elif args.action=="summary":
        summarize(root)
    else:
        suite_run(root,args.jobs)

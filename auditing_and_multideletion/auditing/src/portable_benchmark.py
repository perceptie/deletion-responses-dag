"""Schedule local full recomputations and record their actual environment."""
import argparse
import hashlib
import json
import os
import platform
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def available_cores():
    if not hasattr(os,"sched_getaffinity"):
        return [None] * (os.cpu_count() or 1)
    cores = {}
    for cpu in sorted(os.sched_getaffinity(0)):
        topo = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        try:
            key = ((topo/"physical_package_id").read_text(), (topo/"core_id").read_text())
        except OSError:
            key = cpu
        cores.setdefault(key,cpu)
    return list(cores.values())


def cpu_record():
    if hasattr(os, "sched_getaffinity"):
        return sorted(os.sched_getaffinity(0))
    return []


def schedule(script, jobs):
    path = ROOT/"src"/script
    total = int(subprocess.check_output([sys.executable,path,"count"],text=True))
    tasks = list(range(total))
    random.Random(87201).shuffle(tasks)
    cpus = available_cores()[:jobs]
    def batch(index):
        env = {**os.environ, "OMP_NUM_THREADS":"1"}
        if cpus[index] is not None:
            env["AUDIT_TRIAL_CPU"] = str(cpus[index])
        for job in tasks[index::len(cpus)]:
            subprocess.run([sys.executable,path,str(job)], env=env,check=True)
    with ThreadPoolExecutor(max_workers=len(cpus)) as workers:
        list(workers.map(batch,range(len(cpus))))


def reductions(jobs):
    from multiprocessing import Pool
    from reduction_detail import cases, run
    work = [(case, x) for case in cases() for x in [(1,1),(3,2),(2,1),(5,2),(3,1)]]
    with Pool(jobs) as pool, (ROOT/"results/reduction_mixed.jsonl").open("w") as output:
        for record in pool.imap(run,work,chunksize=5):
            output.write(json.dumps(record)+"\n")


def pin_trial():
    if os.getenv("AUDIT_TRIAL_CPU") is not None and hasattr(os,"sched_setaffinity"):
        os.sched_setaffinity(0,{int(os.environ["AUDIT_TRIAL_CPU"])})


def manifest():
    info = dict(hostname=platform.node(), system=platform.platform(), python=sys.version,
                observed_utc=datetime.now(timezone.utc).isoformat(), logical_cpus=os.cpu_count(),
                affinity_logical_cpus=cpu_record(), cap_mib=int(os.getenv("AUDIT_LIMIT_MIB","768")),
                compiler=subprocess.check_output([os.getenv("CXX","c++"),"--version"],text=True).splitlines()[0],
                solver_flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror"],
                audit_threads=int(os.environ["AUDIT_THREADS"]), core_threads=int(os.environ["CORE_THREADS"]),
                memory_limit_enforced=sys.platform.startswith("linux"),
                sources_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in sorted((ROOT/"src").iterdir()) if p.is_file()})
    (ROOT/"hardware_manifest.json").write_text(json.dumps(info, indent=2)+"\n")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices=("manifest","reductions","benchmark.py","core_bench.py"))
    parser.add_argument("--jobs",type=int,default=1)
    args = parser.parse_args()
    if args.action=="manifest":
        manifest()
    elif args.action=="reductions":
        reductions(args.jobs)
    else:
        schedule(args.action, args.jobs)

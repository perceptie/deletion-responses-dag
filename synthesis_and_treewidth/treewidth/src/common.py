"""Linux run layout, deterministic cases, and disjoint physical core selection."""
import csv
import hashlib
import json
import os
import platform
import random
import subprocess
import sys
import time
from multiprocessing import Pool, SimpleQueue
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
SIZES_A = (32, 64, 128, 256, 512, 1024, 2048, 4096)
STAGES = (4, 6, 8, 10, 12, 14, 16, 20)
SIZES_B = (16, 64, 256, 512)
WIDTHS = (16, 32, 64, 128)
BLOCKS = (1, 2, 4, 8, 16, 32, 64, 128)
FAMILIES = ("zero", "square", "rotation", "sha256")
NA = "NA"
if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)
sys.setrecursionlimit(30000)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def seed_for(*keys):
    return int.from_bytes(hashlib.sha256("/".join(map(str, ("p01-v3", *keys))).encode()).digest()[:8], "big")

def subset_seeds(n):
    # Distinct weight vectors, sampling seeds without inspecting any solver output.
    used, seeds = set(), []
    for i in range(1000):
        seed = seed_for("subset", n, i)
        rng = random.Random(seed)
        weights = tuple(4*(1<<j) + rng.randrange(3) for j in range(n))
        if weights not in used:
            used.add(weights)
            seeds.append(seed)
        if len(seeds) == 10:
            return seeds
    raise RuntimeError("Could not generate 10 distinct weight vectors")

def graph_bytes(n, edges):
    return (f"{n} {len(edges)}\n" + "".join(f"{u} {v} {o}\n" for u,v,o in edges)).encode()

def write_csv(name, rows):
    rows = list(rows)
    with (RESULTS/name).open("w", newline="") as out:
        writer = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def pin(q):
    cpu = q.get()
    os.sched_setaffinity(0, {cpu})
    assert os.sched_getaffinity(0) == {cpu}

def pool_for(cores):
    q = SimpleQueue()
    for c in cores:
        q.put(c)
    return Pool(len(cores), initializer=pin, initargs=(q,))

def cpu():
    mask = os.sched_getaffinity(0)
    assert len(mask) == 1
    return next(iter(mask))

def load_snapshot():
    return dict(time_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                loadavg=os.getloadavg(), meminfo=Path("/proc/meminfo").read_text())

def ticks():
    values = {}
    for line in Path("/proc/stat").read_text().splitlines():
        key, *fields = line.split()
        if key.startswith("cpu") and key[3:].isdigit():
            data = list(map(int,fields[:8]))
            values[int(key[3:])] = (sum(data), data[3]+data[4])
    return values

def select_cores(jobs):
    available = sorted(os.sched_getaffinity(0))
    first = ticks()
    time.sleep(2)
    last = ticks()
    busy = {c:1-(last[c][1]-first[c][1])/max(1,last[c][0]-first[c][0]) for c in first}
    groups = {}
    for c in available:
        topo = Path(f"/sys/devices/system/cpu/cpu{c}/topology")
        pair = tuple(int((topo/key).read_text()) for key in ("physical_package_id","core_id"))
        groups.setdefault(pair,[]).append(c)
    ranked = sorted(groups.values(), key=lambda g:(sum(busy[c] for c in g),min(g)))
    cores = sorted(min(g,key=lambda c:(busy[c],c)) for g in ranked[:jobs])
    assert len(cores)==jobs
    return cores, busy, groups

def prepare(jobs):
    if not 1 <= jobs <= 48:
        raise ValueError("jobs must be between 1 and 48")
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[name]="1"
    os.environ["TMPDIR"]=str(ROOT/"tmp")
    os.environ["PYTHONDONTWRITEBYTECODE"]="1"
    def command(*cmd):
        return subprocess.check_output(cmd,text=True).strip()
    cores, busy, groups = select_cores(jobs)
    boost = [l for l in Path("/usr/include/boost/version.hpp").read_text().splitlines()
             if l.startswith(("#define BOOST_VERSION ", "#define BOOST_LIB_VERSION "))]
    return dict(host=platform.node(), os_release=Path("/etc/os-release").read_text(),
                uname=list(platform.uname()), lscpu=command("lscpu"), python=sys.version,
                compiler=command("g++","--version"), compiler_flags="-std=c++17 -O3 -Wall -Wextra -Werror",
                boost=boost, parent_affinity=sorted(os.sched_getaffinity(0)), jobs=jobs,
                benchmark_cpus=cores, eligible_core_siblings=list(groups.values()),
                preflight_busy_fraction_2s=busy, launch=load_snapshot(),
                thread_env={k:os.environ[k] for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")},
                timeout_b_wall_seconds=30, address_space_b_bytes=2**31)


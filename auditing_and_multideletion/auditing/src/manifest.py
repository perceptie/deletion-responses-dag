"""Collect the hardware and interpreter actually used by this audit."""
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import hashlib
from datetime import datetime, timezone


def output(*argv):
    return subprocess.check_output(argv, text=True).strip()


root = Path(__file__).resolve().parents[1]
previous_path=root/"hardware_manifest.json"
previous=json.loads(previous_path.read_text()) if previous_path.exists() else {}
cpu = json.loads(output("lscpu", "-J"))["lscpu"]
info = {
    "observed_utc": datetime.now(timezone.utc).isoformat(),
    "hostname": "linux-workstation",
    "cwd": ".", "kernel": platform.release(),
    "os_pretty_name": platform.freedesktop_os_release()["PRETTY_NAME"],
    "os_release": platform.freedesktop_os_release(),
    "kernel_release": platform.release(),
    "architecture": platform.machine(), "python": sys.version,
    "compiler_available": output("g++", "--version").splitlines()[0],
    "cpu": {item["field"].rstrip(":"): item["data"] for item in cpu},
    "affinity_logical_cpus": sorted(os.sched_getaffinity(0)),
    "memtotal_proc": Path("/proc/meminfo").read_text().splitlines()[0],
    "suite1_arithmetic": "Python arbitrary-precision exact integers",
    "first_observed_utc": previous.get("first_observed_utc",previous.get("observed_utc")),
    "compiler_flags": ["-std=c++17","-O3","-fopenmp"],
    "benchmark_arithmetic": "Boost.Multiprecision cpp_int; exact rational envelope comparisons",
    "boost_version_header": next(line for line in Path("/usr/include/boost/version.hpp").read_text().splitlines() if line.startswith("#define BOOST_LIB_VERSION")),
    "process_limits": {"brute_seconds":10,"other_seconds":30,"address_space_mib":768,"cores_per_trial":1},
    "linux_load_at_manifest": list(os.getloadavg()),
    "python_sources": {x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted((root/"src").glob("*.py"))},
    "cxx_sources": {x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted((root/"src").glob("*.cpp"))},
}
if info["first_observed_utc"] is None:info["first_observed_utc"]=info["observed_utc"]
(root / "hardware_manifest.json").write_text(json.dumps(info, indent=2) + "\n")

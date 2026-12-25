"""Record the measured launch boundary and final Linux hardware/OS state."""
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def command(*cmd):
    return subprocess.check_output(cmd, text=True).strip()


def js(path):
    return json.loads((ROOT / path).read_text())


def main():
    cpu_info = json.loads(command("lscpu", "-J"))
    physical = {}
    for cpu in sorted(os.sched_getaffinity(0)):
        path = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        key = "/".join((path / k).read_text().strip() for k in ("physical_package_id", "core_id"))
        physical.setdefault(key, []).append(cpu)
    synth = js("synthesis_and_treewidth/synthesis/hardware_manifest.json")
    tw = js("synthesis_and_treewidth/treewidth/hardware_manifest.json")["runs"][0]
    env = js("auditing_and_multideletion/envdp/hardware_manifest.json")["runs"][0]
    hardware = dict(
        host="linux-workstation",
        lscpu=cpu_info,
        physical_core_siblings=physical,
        physical_cores=len(physical),
        logical_cpus=os.cpu_count(),
        kernel=command("uname", "-srmo"),
        os_release=Path("/etc/os-release").read_text(),
        python=sys.version,
        compiler=command("g++", "--version"),
        boost=[
            s
            for s in Path("/usr/include/boost/version.hpp").read_text().splitlines()
            if s.startswith(("#define BOOST_VERSION ", "#define BOOST_LIB_VERSION "))
        ],
        flags=["-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror"],
        first_timed_suite_utc=synth["started_utc"],
        synthesis_end=synth["finished_suite_utc"],
        synthesis_cpus=list(range(48)),
        treewidth_cpus=tw["benchmark_cpus"],
        envdp_cpus=env["benchmark_cpus"],
        audit_trial_cpus=list(range(32)),
        certificate_cpus={
            "context": 48,
            "codec": 49,
            "circuits": 50,
            "finite": 51,
            "dense": 52,
            "dictionary": 53,
            "topology": 54,
            "grammar": 55,
        },
        corridor_cpus=sorted(
            {
                int(row["cpu"])
                for row in __import__("csv").DictReader(
                    (ROOT / "corridor_case_study/instances.csv").open()
                )
            }
        ),
        preflight=js("preflight.json"),
        boundaries={"treewidth": tw["suite_boundaries"], "envdp": env["suite_boundaries"]},
        recorded_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        end_load_average=os.getloadavg(),
        end_meminfo=Path("/proc/meminfo").read_text(),
        measurement="Single-thread kernels inherit one physical CPU. Parallel jobs still share LLC, DRAM, NUMA and frequency/power budgets.",
    )
    hardware["corridor_limit_seconds"] = 30
    hardware["corridor_memory_cap_mib"] = {"r1": 768, "r2": 2048}
    hardware["offline_3a_hull_replay_cpus"] = list(range(32, 55))
    (ROOT / "hardware_manifest.json").write_text(json.dumps(hardware, indent=2) + "\n")


if __name__ == "__main__":
    main()

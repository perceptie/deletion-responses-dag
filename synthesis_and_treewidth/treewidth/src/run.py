"""Run each suite on the same set of distinct physical cores on Linux."""
import argparse
import json
from common import ROOT, prepare, pool_for, load_snapshot

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("suites",nargs="+",choices=["A","B","C"])
    cli.add_argument("--jobs",type=int,default=8)
    args=cli.parse_args()
    (ROOT/"tmp").mkdir(exist_ok=True)
    (ROOT/"results").mkdir(exist_ok=True)
    path=ROOT/"hardware_manifest.json"
    manifest=json.loads(path.read_text()) if path.exists() else {"runs":[]}
    machine=prepare(args.jobs)
    machine["suites"]=args.suites
    machine["suite_boundaries"]={}
    manifest["runs"].append(machine)
    def save():
        path.write_text(json.dumps(manifest,indent=2)+"\n")
    save()
    with pool_for(machine["benchmark_cpus"]) as pool:
        for suite in args.suites:
            marks=machine["suite_boundaries"][suite]={"start":load_snapshot()}
            print("Starting",suite,machine["benchmark_cpus"],flush=True)
            if suite=="C":
                from bench_c import benchmark
                benchmark(pool)
            else:
                from bench_ab import benchmark
                benchmark(pool,suite)
            marks["end"]=load_snapshot()
            save()
            print("Finished",suite,flush=True)
if __name__=="__main__":
    main()


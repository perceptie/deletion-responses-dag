"""Aggregate every configuration, using successful matched seeds for speedups."""
import csv
import gzip
import hashlib
import json
import math
import os
import statistics as st
import sys
from collections import Counter,defaultdict
from fractions import Fraction
from pathlib import Path
from benchmark import design,key
from core_bench import design as core_design

if hasattr(sys,"set_int_max_str_digits"):sys.set_int_max_str_digits(0)
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/"results"


def csvfile(name,rows):
    keys=dict.fromkeys(k for row in rows for k in row)
    with (R/name).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)


def pct(xs,p):
    i=(len(xs)-1)*p;j=math.floor(i);return xs[j]+(xs[min(j+1,len(xs)-1)]-xs[j])*(i-j)


def stats(xs):
    xs=sorted(xs)
    if not xs:return dict(N=0,mean="",std="",median="",Q1="",Q3="",IQR="",min="",max="")
    q1,q3=pct(xs,.25),pct(xs,.75)
    return dict(N=len(xs),mean=st.mean(xs),std=st.stdev(xs) if len(xs)>1 else 0.,
                median=st.median(xs),Q1=q1,Q3=q3,IQR=q3-q1,min=xs[0],max=xs[-1])


def fmt(x):
    if x=="" or x is None:return "—"
    return f"{float(x):.5g}"


def table(head,rows):
    return "\n".join(["| "+" | ".join(head)+" |","|"+"|".join(["---"]*len(head))+"|",
                     *["| "+" | ".join(map(str,row))+" |" for row in rows]])


def main():
    cells=defaultdict(list);ab=[];basic=[];cores=[];bad=[]
    for f,n,param,p in design():
        for seed in range(30):
            path=R/"trials"/(key(f,n,param,p,seed)+".json")
            data=json.loads(path.read_text());desc=data["instance"];methods=data["methods"]
            assert f!="er" or (desc.get("er_revision")==2 and 2*desc["E"]/desc["V"]==param)
            cfg=f"{f} {n} {param} {p}"; exact=methods["Exact"]
            if any(not v for v in data["verification"].values()):bad.append([path.name,data["verification"]])
            for name,m in methods.items():
                row={"family":f,"size":n,"param":param,"p_obs":p,"seed":seed,"V":desc["V"],"E":desc["E"],
                     "config":cfg,"method":name,"status":m["status"],"sha256":desc["sha256"],
                     "ablation":desc["ablation"],"cpu":(desc["cpu"][0] if desc["cpu"] else "")}
                if "process_ms" in m:row["process_ms"]=m["process_ms"];row["peak_rss_mib"]=m["peak_rss_kib"]/1024
                if m["status"]=="ok":
                    row["ms"]=m["ms"];row["bits_A"]=m["bits_A"]
                    if methods["BruteForce"]["status"]=="ok":
                        row["speedup_vs_BruteForce"]=methods["BruteForce"]["ms"]/m["ms"]
                    if exact["status"]=="ok":row["speedup_vs_Exact"]=exact["ms"]/m["ms"]
                    if name not in ("CycleBound","BruteForce","GapDAG"):row["max_states"]=m["max_states"]
                    row["output_width"]=m["width"]
                    if exact["status"]=="ok":
                        row["exact_width"]=exact["width"]
                        for i,x in enumerate(["1.01","2","10"]):row["cycle_ratio_x"+x]=exact["cycle_over_result"][i]
                if m.get("max_ratio_exact"):
                    rat=Fraction(m["max_ratio_exact"]);err=float(rat-1)
                    row.update(max_ratio_exact=m["max_ratio_exact"],max_ratio=float(rat),relative_excess=err,lower_envelope=m["lower_envelope"])
                    if not m["lower_envelope"] or (name.startswith("FPTAS") and rat>1+Fraction(name[5:])) or (not name.startswith("FPTAS") and rat!=1):
                        bad.append([path.name,name,"comparison"])
                if name=="Exact" and m["status"]=="ok":row.update(max_ratio_exact="1/1",max_ratio=1.,relative_excess=0)
                if m.get("comparison_error") or m["status"]=="error":bad.append([path.name,name,m.get("comparison_error") or m.get("detail")])
                if name not in ("NoPrune","Pareto"):
                    cells[("3A",cfg,name)].append(row);basic.append(row)
                if desc["ablation"] and name in ("NoPrune","Pareto","Exact","FPTAS0.1","FPTAS0.05","FPTAS0.01"):
                    ar={**row}
                    if m["status"]=="ok":
                        for base in ["NoPrune","Pareto"]:
                            if methods[base]["status"]=="ok":ar["speedup_vs_"+base]=methods[base]["ms"]/m["ms"]
                    ab.append(ar);cells[("3B",cfg,name)].append(ar)
    for f,n,frac in core_design():
        for s in range(30):
            data=json.loads((R/"core_trials"/f"{f}_{n}_{frac}_{s}.json").read_text())
            assert data["solver_revision"]==2
            if data.get("correct") is not True:bad.append(["3C",f,n,frac,s,data["status"]])
            row={**data,"peak_rss_mib":data["peak_rss_kib"]/1024,"config":f"{f} {n} {frac}"}
            cores.append(row);cells[("3C",row["config"],"recognize/extract")].append(row)
    curves=list(csv.DictReader((R/"3d_curves.csv").open()))
    frontier=list(csv.DictReader((R/"3d_frontier.csv").open()))
    for prefix,arr in [("curve",curves),("frontier",frontier)]:
        for d in arr:
            is_curve=prefix=="curve"
            cfg=f"k={d['k']} eps={d['eps_num']}/{d['eps_den']}" if is_curve else f"B={d['B']} eps=2^-{d['eps_power']}"
            ok=int(d["verified" if is_curve else "strict_separation"])
            if not ok:bad.append(["3D",cfg,d["seed"]])
            row={**d,"status":"ok","ms":float(d["ms"]),"peak_rss_mib":int(d["rss_kib"])/1024}
            for col in (["opt_size","bound"] if is_curve else ["lower","upper","physical_k","prefix_budget","suffix_budget_bound"]):
                row[col]=int(d[col])
            cells[("3D",cfg,prefix)].append(row)
    csvfile("3a_raw.csv",basic);csvfile("3b_raw.csv",ab);csvfile("3c_raw.csv",cores)
    metrics=("ms","process_ms","peak_rss_mib","max_states","exact_width","output_width","max_ratio","relative_excess",
             "cycle_ratio_x1.01","cycle_ratio_x2","cycle_ratio_x10","speedup_vs_NoPrune","speedup_vs_Pareto","speedup_vs_BruteForce","speedup_vs_Exact",
             "recognition_ms","extract_ms","verify_ms","edge_ratio","vertex_ratio","realized_fraction","opt_size","bound","lower","upper","physical_k","prefix_budget","suffix_budget_bound")
    counts = []; long = []
    for suite in ["3A", "3B", "3C", "3D"]:
        for (s, cfg, method), rows in cells.items():
            if s != suite:
                continue
            assert len(rows) == 30
            ct = Counter(r["status"] for r in rows)
            eligible = 30 - ct["inapplicable"]
            counts.append(dict(
                suite=s, config=cfg, method=method, N=30, eligible=eligible, completed=ct["ok"],
                success_rate=ct["ok"] / eligible if eligible else "", timeouts=ct["timeout"],
                memory_limit=ct["memory_limit"], inapplicable=ct["inapplicable"], errors=ct["error"],
            ))
            for m in metrics:
                xs = [r[m] for r in rows if m in r]
                if xs:
                    long.append(dict(suite=s, config=cfg, method=method, metric=m, **stats(xs)))
    csvfile("benchmark_completion.csv", counts)
    csvfile("benchmark_statistics.csv", long)
    checks = {
        "expected_benchmark_graphs_3A": 3210,
        "actual_3A": len(set((r["config"], r["seed"]) for r in basic)),
        "3B_graphs": len(set((r["config"], r["seed"]) for r in ab)),
        "3C_graphs": len(cores),
        "curve_rows": len(curves),
        "frontier_rows": len(frontier),
        "failed_comparisons": bad,
    }
    (R / "benchmark_validation.json").write_text(json.dumps(checks, indent=2) + "\n")
    validate_correctness_results()
    print(json.dumps(checks, ensure_ascii=False))
    if bad:
        raise ValueError("benchmark comparisons failed; see results/benchmark_validation.json")


def validate_correctness_results():
    for name in ("structural_detail.json", "dense_summary.json"):
        if json.loads((R / name).read_text())["failures"]:
            raise ValueError(f"failed checks in {name}")
    if json.loads((R / "suite1_failures.json").read_text()):
        raise ValueError("failed Suite 1 checks")
    if not json.loads((R / "literal_reduction.json").read_text())["passes"]:
        raise ValueError("physical reduction check failed")
    with (R / "reduction_mixed.jsonl").open() as stream:
        mixed = [json.loads(line) for line in stream]
    if len(mixed) != 500 or not all(
        r["pass_threshold"] and r["pass_all_subsets"] and r["pass_capped"] and r["all_words"] is not False
        for r in mixed
    ):
        raise ValueError("mixed reductions failed")


if __name__ == "__main__":
    main()

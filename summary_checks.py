"""Independently aggregate the published audit, TW and paired SP/radius-2 statistics."""
import csv
import math
import statistics
from collections import Counter,defaultdict
from fractions import Fraction
from pathlib import Path

ROOT=Path(__file__).resolve().parent
def read(p):
    with p.open() as f:return list(csv.DictReader(f))
def q(nums,p):
    pos=(len(nums)-1)*p
    low=int(pos);high=math.ceil(pos)
    return nums[low]+(nums[high]-nums[low])*(pos-low)
def check_close(a,b):
    assert math.isclose(float(a),float(b),rel_tol=1e-12,abs_tol=1e-16),(a,b)
def stats(values):
    vals=sorted(values);a,b=q(vals,.25),q(vals,.75)
    return dict(N=len(vals),mean=statistics.mean(vals),std=statistics.stdev(vals) if len(vals)>1 else 0.,
                median=statistics.median(vals),Q1=a,Q3=b,IQR=b-a,min=vals[0],max=vals[-1])
def audit():
    base=ROOT/"auditing_and_multideletion/auditing/results";groups=defaultdict(list)
    for suite,name in (("3A","3a_raw"),("3B","3b_raw"),("3C","3c_raw")):
        for row in read(base/(name+".csv")):groups[suite,row["config"],row.get("method","recognize/extract")].append(row)
    for method,name in (("curve","3d_curves"),("frontier","3d_frontier")):
        for row in read(base/(name+".csv")):
            key=f"k={row['k']} eps={row['eps_num']}/{row['eps_den']}" if method=="curve" else f"B={row['B']} eps=2^-{row['eps_power']}"
            row.update(status="ok",peak_rss_mib=str(int(row["rss_kib"])/1024))
            groups["3D",key,method].append(row)
    seen=set()
    for row in read(base/"benchmark_completion.csv"):
        key=tuple(row[k] for k in ("suite","config","method"))
        assert key not in seen;seen.add(key)
        c=Counter(x["status"] for x in groups[key])
        assert int(row["N"])==sum(c.values())==30 and int(row["eligible"])==30-c["inapplicable"]
        for dst,src in (("completed","ok"),("timeouts","timeout"),("memory_limit","memory_limit"),("inapplicable","inapplicable"),("errors","error")):
            assert int(row[dst])==c[src]
    assert seen==set(groups)
    metrics="ms process_ms peak_rss_mib max_states exact_width output_width max_ratio relative_excess cycle_ratio_x1.01 cycle_ratio_x2 cycle_ratio_x10 speedup_vs_NoPrune speedup_vs_Pareto speedup_vs_BruteForce speedup_vs_Exact recognition_ms extract_ms verify_ms edge_ratio vertex_ratio realized_fraction opt_size bound lower upper physical_k prefix_budget suffix_budget_bound".split()
    expected={(key,m) for key,rr in groups.items() for m in metrics if any(r.get(m) not in ("",None) for r in rr)}
    summary=read(base/"benchmark_statistics.csv")
    for row in summary:
        key=tuple(row[k] for k in ("suite","config","method"));metric=row["metric"]
        expected.remove((key,metric))
        vals=[float(x[metric]) for x in groups[key] if x.get(metric) not in ("",None)]
        for k,v in stats(vals).items():check_close(row[k],v)
    assert not expected
    return dict(completion_cells=len(groups),statistics=len(summary))

def flagship():
    e=ROOT/"auditing_and_multideletion/envdp/results";tw=ROOT/"synthesis_and_treewidth/treewidth/results"
    jobs=[(e,"v3a_sp_raw","v3a_sp_stats",("family","parameter","method")),
          (e,"v3b_r2_raw","v3b_r2_stats",("family","parameter","method")),
          (tw,"v3c_tw_random_raw","v3c_tw_random_stats",("m","s"))]
    total=0
    lookup={"q1":"Q1","q3":"Q3","iqr":"IQR","sd":"std","median":"median","mean":"mean"}
    for folder,raw,summary,keys in jobs:
        groups=defaultdict(list)
        for row in read(folder/(raw+".csv")):groups[tuple(row[k] for k in keys)].append(row)
        records=read(folder/(summary+".csv"))
        assert len(records)==len(groups)
        for row in records:
            key=tuple(row[k] for k in keys);allrows=groups[key]
            ok=[r for r in allrows if r.get("status","ok")=="ok"]
            assert len(allrows)==int(row["eligible"]) and len(ok)==int(row["completed"])
            for k,v in row.items():
                field,_,suffix=k.rpartition("_")
                if suffix in lookup and field in allrows[0]:
                    vals=[float(x[field]) for x in ok if x[field]!="NA"]
                    if not vals or suffix=="sd" and len(vals)<2:assert v=="NA"
                    else:check_close(v,stats(vals)[lookup[suffix]])
            if raw=="v3a_sp_raw":
                d1={r["seed"]:r for r in groups[(*key[:2],"EnvDP-Exact")]}
                d2={r["seed"]:r for r in groups[(*key[:2],"SP-EnvDP")]}
                for field,suffix in (("kernel_ms","speedup"),("peak_rss_kib","rss_ratio")):
                    check_close(row["paired_median_gap_over_sp_"+suffix],statistics.median(float(d1[i][field])/float(d2[i][field]) for i in d1))
            if raw=="v3b_r2_raw":
                errors=[Fraction(r["exact_error"]) for r in allrows if r["exact_error"]!="NA"]
                assert len(errors)==int(row["paired_error_count"])
                assert (Fraction(row["max_exact_rel_error"])==max(errors)) if errors else row["max_exact_rel_error"]=="NA"
        total+=len(records)
    return dict(flagship_summary_cells=total)


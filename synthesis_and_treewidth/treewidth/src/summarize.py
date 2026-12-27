"""Aggregate the raw per-seed rows. Quantiles use linear interpolation (type 7)."""
import csv
import math
from collections import defaultdict
from fractions import Fraction
from statistics import mean, median, stdev
from common import RESULTS, NA, write_csv

def read(name):
    with (RESULTS/name).open() as f:
        return list(csv.DictReader(f))

def quantile(values,p):
    ordered=sorted(values)
    x=(len(ordered)-1)*p
    lo=math.floor(x)
    return ordered[lo]+(x-lo)*(ordered[math.ceil(x)]-ordered[lo])

def describe(values):
    if not values:
        return {k:NA for k in ("median","q1","q3","iqr","mean","sd")}
    q1,q3=quantile(values,.25),quantile(values,.75)
    return dict(median=median(values),q1=q1,q3=q3,iqr=q3-q1,mean=mean(values),
                sd=stdev(values) if len(values)>1 else NA)

def fields(rows,names):
    out={}
    for key in names:
        values=[float(r[key]) for r in rows if r[key]!=NA]
        out.update({f"{key}_{k}":v for k,v in describe(values).items()})
    return out

def grouped(rows,*keys):
    groups=defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in keys)].append(r)
    return groups

def suite_a():
    stats=[]
    for (f,n),rows in grouped(read("v3a_sp_raw.csv"),"family","parameter").items():
        by_seed=grouped(rows,"seed")
        pairs=[{r["method"]:r for r in group} for group in by_seed.values()]
        ratios={}
        for metric,kind in (("kernel_ms","speedup"),("peak_rss_kib","rss_ratio")):
            ratios["paired_median_gap_over_sp_"+kind]=median(
                float(p["EnvDP-Exact"][metric])/float(p["SP-EnvDP"][metric]) for p in pairs)
        for (method,),rr in grouped(rows,"method").items():
            stats.append(dict(family=f,parameter=n,method=method,eligible=len(rr),completed=len(rr),
                              pairs=len(pairs),**fields(rr,["kernel_ms","peak_rss_kib","hull_width"]),**ratios))
    write_csv("v3a_sp_stats.csv",stats)
    return stats

def suite_b():
    stats=[]
    for (f,n,method),rr in grouped(read("v3b_r2_raw.csv"),"family","parameter","method").items():
        ok=[r for r in rr if r["status"]=="ok"]
        errors=[Fraction(r["exact_error"]) for r in rr if r["exact_error"]!=NA]
        states=[int(r["peak_states"]) for r in ok]
        stats.append(dict(family=f,parameter=n,method=method,eligible=len(rr),completed=len(ok),
                          completed_over_eligible=f"{len(ok)}/{len(rr)}",timeouts=sum(r["status"]=="timeout" for r in rr),
                          failures=sum(r["status"]=="error" for r in rr),**fields(ok,["kernel_ms"]),
                          max_peak_states=max(states,default=NA),median_peak_states=median(states) if states else NA,
                          paired_error_count=len(errors),max_exact_rel_error=str(max(errors)) if errors else NA,
                          max_exact_rel_error_decimal=float(max(errors)) if errors else NA))
    write_csv("v3b_r2_stats.csv",stats)
    return stats

def suite_c():
    stats=[]
    for (m,s),rr in grouped(read("v3c_tw_random_raw.csv"),"m","s").items():
        stats.append(dict(m=m,s=s,eligible=len(rr),completed=len(rr),
                          response_matches=sum(int(r["response_match"]) for r in rr),
                          planar_count=sum(int(r["is_planar"]) for r in rr),
                          **fields(rr,["V","E","B","explicit_tw_ub","minfill_tw_ub","tw_ub","normalized_budget"])))
    write_csv("v3c_tw_random_stats.csv",stats)
    return stats

if __name__=="__main__":
    suite_a()
    suite_b()
    suite_c()


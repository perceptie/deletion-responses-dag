"""Tidy raw runs, type-7 empirical quartiles and within-replicate contrasts."""
import csv
import gzip
import json
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

HERE=Path(__file__).resolve().parent
NA="NA"
def quant(xs,p):
    if not xs:return NA
    vals=sorted(xs)
    i,r=divmod((len(vals)-1)*p,4)
    return float(vals[i]) if not r else float((vals[i]*(4-r)+vals[i+1]*r)/4)
def describe(rows,metrics):
    out={}
    for m in metrics:
        vals=[x[m] for x in rows if x.get(m) not in (None,NA)]
        out.update({f"{m}_{k}":quant(vals,p) for k,p in (("q1",1),("median",2),("q3",3))})
    return out
def write(file,rows):
    with (HERE/file).open("w",newline="") as dst:
        keys=list(dict.fromkeys(k for r in rows for k in r))
        writer=csv.DictWriter(dst,keys,restval=NA,lineterminator="\n")
        writer.writeheader()
        writer.writerows(({k:NA if v is None else v for k,v in row.items()} for row in rows))
def records():
    for f in sorted((HERE/"results").glob("*.json.gz")):
        with gzip.open(f,"rt") as src:yield json.load(src)
def build():
    runs,instances,cells,methods,contrast=[],[],defaultdict(list),defaultdict(list),[]
    index={}
    for record in records():
        g=record["instance"];rs=record["methods"]
        key=(g["family"],g["V"],g["eta"],g["theta"],g["placement"])
        x1,x2=rs["Exact1"],rs["Exact2"]
        inst=dict(**g,unit=int(g["A"]==1),coverage=g["observed"]/g["E"],x1=x1.get("x1",NA),x2=x1.get("x2",NA),
                  x5=x1.get("x5",NA),d111=x2.get("d111",NA),d211=x2.get("d211",NA),
                  width1=x1.get("width",NA),width2=x2.get("width",NA))
        instances.append(inst);cells[key].append(inst);index[(*key,g["rep"])]=inst
        for m,row in rs.items():
            run=dict(**{k:g[k] for k in ("id","family","V","eta","theta","placement","rep","cpu","graph_sha256")},method=m,**row)
            run["rss_mib"]=row["rss_kib"]/1024 if "rss_kib" in row else NA
            exact=x2 if m in ("F2_05","F2_10","Exact2") else x1
            if row.get("kernel_ms") and exact.get("kernel_ms"):
                run["exact_over_method_time"]=exact["kernel_ms"]/row["kernel_ms"]
                run["exact_over_method_rss"]=exact["rss_kib"]/row["rss_kib"]
            runs.append(run);methods[(*key,m)].append(run)
    names=["family","V","eta","theta","placement"]
    out1=[];out2=[];exact_stats=[]
    for key,rr in sorted(cells.items()):
        out1.append(dict(zip(names,key))|dict(n=len(rr),unit=sum(r["unit"] for r in rr),
                   exact1=sum(r["x1"]!=NA for r in rr),exact2=sum(r["d111"]!=NA for r in rr),
                   **describe(rr,("b","coverage","A","x1","x2","x5","d111","d211","width1","width2"))))
        for metric in ("b","A","x1","x2","x5","d111","d211","width1","width2"):
            vals=sorted(r[metric] for r in rr if r[metric]!=NA)
            row=dict(zip(names,key))|dict(metric=metric,completed=len(vals))
            for label,quartile in (("q1",1),("median",2),("q3",3)):
                if vals:
                    i,t=divmod((len(vals)-1)*quartile,4)
                    row[label]=str(Fraction((4-t)*vals[i]+t*vals[min(i+1,len(vals)-1)],4))
                else:row[label]=NA
            row["iqr"]=str(Fraction(row["q3"])-Fraction(row["q1"])) if vals else NA
            exact_stats.append(row)
    for key,rr in sorted(methods.items()):
        ok=[r for r in rr if r["status"]=="ok"]
        losses=[Fraction(r["loss"]) for r in rr if r.get("loss",NA)!=NA]
        out2.append(dict(zip(names+["method"],key))|dict(n=len(rr),eligible=sum(r["status"]!="inapplicable" for r in rr),
                    done=len(ok),timeouts=sum(r["status"]=="timeout" for r in rr),
                    memory_limits=sum(r["status"]=="memory_limit" for r in rr),paired_loss=len(losses),
                    max_loss=str(max(losses)) if losses else NA,
                    **describe(ok,("kernel_ms","rss_mib","peak_states","exact_over_method_time","exact_over_method_rss"))))
    def compare(name,key,left,right):
        a={r["rep"]:r for r in cells[left]};b={r["rep"]:r for r in cells[right]}
        assert set(a)==set(b)==set(range(20))
        for metric in ("b","A","x1","x2","x5","d111","d211"):
            ratios=[Fraction(a[i][metric],b[i][metric]) for i in a if a[i][metric]!=NA and b[i][metric]!=NA]
            contrast.append(dict(contrast=name,**dict(zip(names,key)),metric=metric,paired=len(ratios),
                                 gt1=sum(x>1 for x in ratios),lt1=sum(x<1 for x in ratios),
                                 **describe([{"ratio":v} for v in ratios],("ratio",))))
    for key in sorted(cells):
        family,v,eta,theta,policy=key
        if policy=="bernoulli" and theta==.2:compare("theta20_over_theta80",key,key,(family,v,eta,.8,policy))
        if policy=="bernoulli" and eta==0:compare("eta30_over_eta0",key,(family,v,.3,theta,policy),key)
        if policy=="uniform-budget":compare("path_priority_over_uniform",key,(family,v,eta,theta,"path-priority"),key)
    return {"instances.csv":instances,"runs.csv":runs,"coverage.csv":out1,"performance.csv":out2,"paired_contrasts.csv":contrast,"exact_quartiles.csv":exact_stats}

if __name__=="__main__":
    for f,rows in build().items():write(f,rows)


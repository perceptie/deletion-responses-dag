"""Recheck the matched implementation times and Theorem 7 against the export.
This reuses check_rankings.maximum, not the authors' extreme-ray routine.
Pass the export root on the command line. Use -B, with assertions enabled.
The 3A ratios themselves are replayed by the separate release verifier.
"""
from collections import Counter, defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import json
from statistics import median
from check_rankings import ROOT, ROAD, maximum, rows

ONE = ROOT/"auditing_and_multideletion"/"auditing"/"results"
TWO = ROOT/"auditing_and_multideletion"/"envdp"/"results"

def group(records, fields):
    groups = defaultdict(dict)
    for entry in records:
        k = tuple(entry[name] for name in fields)
        assert entry['method'] not in groups[k]
        groups[k][entry['method']] = entry
    return groups

def report(label, ratios):
    print(label, "pairs",len(ratios),"ratio > 1",sum(v>1 for v in ratios),
          "median",format(float(median(ratios)),'.7g'))

def one_loss():
    fields=("family","size","param","p_obs","seed","sha256")
    big = group(rows(ONE/"3a_raw.csv"),fields)
    sub = group(rows(ONE/"3b_raw.csv"),fields)
    assert sub.keys()<=big.keys()
    counts = Counter()
    excesses = []
    for k,grouping in big.items():
        ref_ok = grouping["Exact"]["status"]=="ok"
        for method,r in grouping.items():
            if not method.startswith("FPTAS"):
                continue
            assert r["status"]=="ok"
            if not ref_ok:
                assert not r["max_ratio_exact"]
                counts[method,k[0]=="adversarial","no reference"]+=1
                continue
            eps = F(method[5:])
            excess = F(r["max_ratio_exact"])-1
            assert r["lower_envelope"]=="True"
            assert 0<=excess<=eps
            counts[method,k[0]=="adversarial","positive" if excess else "zero"]+=1
            excesses.append(excess)
    print("3A (method, subset sum, result)", dict(counts), len(excesses),
          "max excess", float(max(excesses)))
    keep = [(k,d) for k,d in sub.items() if k[:2]==("adversarial","16")]
    for k,d in keep:
        for name in ("Exact","FPTAS0.1"):
            assert (d[name]["status"],d[name]["ms"])==(big[k][name]["status"],big[k][name]["ms"])
        assert d["Pareto"]["status"]=="ok"
    assert all(d["Exact"]["status"] in ("ok","timeout") for k,d in keep)
    for num,den in (("Exact","Pareto"),("Exact","FPTAS0.1"),("Pareto","FPTAS0.1")):
        report("3B stages 16 "+num+" / "+den,
               [F(d[num]["ms"])/F(d[den]["ms"]) for k,d in keep if d[num]["status"]=="ok"])
    report("3B stages 16 Pareto / FPTAS0.1 only for Exact timeouts",
           [F(d["Pareto"]["ms"])/F(d["FPTAS0.1"]["ms"]) for k,d in keep if d["Exact"]["status"]=="timeout"])

def two_losses():
    configs = group(rows(TWO/"v3b_r2_raw.csv"),("graph_sha256",))
    stored = defaultdict(dict)
    with gzip.open(TWO/"v3b_hulls.txt.gz","rb") as f:
        for raw in f:
            head = json.loads(raw)
            key, name = (head["graph_sha256"],),head["method"]
            assert name not in stored[key]
            src = configs[key][name]
            assert src["status"]=="ok" and int(src["sink_width"])==head["count"]
            batch = [next(f) for _ in range(head["count"])]
            assert hashlib.sha256(b"".join(batch)).hexdigest()==src["hull_sha256"]
            stored[key][name]=[tuple(map(int,row.split())) for row in batch]
    assert stored.keys()==configs.keys()
    print("R2 order of Exact",dict(Counter(d["Exact"]["order"] for d in configs.values())))
    subset = {k[0] for k,d in configs.items() if d["Exact"]["family"]=="SUBSET-SUM"}
    sp = {s["graph_sha256"] for s in rows(TWO/"v3a_sp_raw.csv") if s["family"]=="SUBSET-SUM"}
    print("R2 and SP shared subset sum inputs",len(subset & sp),"of",len(sp))
    for name in ("FPTAS(0.1)","FPTAS(0.05)"):
        timing, losses = [],[]
        counts = Counter()
        for k,d in configs.items():
            ex, approx = d["Exact"],d[name]
            assert approx["status"]=="ok"
            if ex["status"]!="ok":
                assert ex["status"]=="timeout" and "Exact" not in stored[k] and approx["exact_error"]=="NA"
                counts[k[0] in subset,"no reference"]+=1
                continue
            eps = F(approx["epsilon"])
            X,Y = stored[k]["Exact"],stored[k][name]
            # Maximal excess uses only the (small) approximate hull as denominator.
            # If the vector lists coincide, every query agrees identically.
            if sorted(X)==sorted(Y):
                loss=F(0)
            else:
                loss=1-1/maximum(X,Y)
            assert loss==F(approx["exact_error"])
            assert 0<=loss<=eps/(1+eps)
            counts[k[0] in subset,"positive" if loss else "zero"]+=1
            losses.append(loss)
            if k[0] not in subset:
                assert ex["hull_sha256"]==approx["hull_sha256"]
                assert ex["peak_states"]==approx["peak_states"]
                timing.append(F(approx["kernel_ms"])/F(ex["kernel_ms"]))
        print("R2", name, "(subset sum, result)", dict(counts), len(losses),
              "max loss",float(max(losses)),"cutoff",eps/(1+eps))
        report("R2 ordinary "+name+" / Exact",timing)

def deployments():
    trials = group(rows(ROAD/"runs.csv"),("id","graph_sha256"))
    for r in (1,2):
        for precision in ("10","05"):
            name="F%d_%s"%(r,precision)
            paired = []
            for k,methods in trials.items():
                ex,ap=methods["Exact"+str(r)],methods[name]
                assert ex["status"]==ap["status"]=="ok"
                assert ex["hull_sha256"]==ap["hull_sha256"]
                assert ex["peak_states"]==ap["peak_states"]
                assert F(ap["loss"])==0
                paired.append(F(ap["kernel_ms"])/F(ex["kernel_ms"]))
            report("Deployment "+name+" / exact",paired)

if __name__=="__main__":
    one_loss()
    two_losses()
    deployments()

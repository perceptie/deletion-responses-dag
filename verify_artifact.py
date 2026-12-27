#!/usr/bin/env python3
"""Independently check acquisition, mathematical certificates, all algorithm pairs and all design cells."""
import argparse
import csv
import gzip
import hashlib
import itertools
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
SYN=ROOT/"synthesis_and_treewidth/synthesis"
TREE=ROOT/"synthesis_and_treewidth/treewidth"
AUD=ROOT/"auditing_and_multideletion/auditing"
ENV=ROOT/"auditing_and_multideletion/envdp"
CERT=ROOT/"certificates"
ROAD=ROOT/"corridor_case_study"
def j(path):return json.loads(path.read_text())
def csvrows(path,delimiter=","):
    with path.open() as f:return list(csv.DictReader(f,delimiter=delimiter))
def reference():
    sys.path.insert(0,str(CERT))
    import reference_verify
    return reference_verify

def sources():
    """Check fresh-run entry points even when all measurements already exist."""
    names = j(ROOT / "replay_inputs.json")["replay_inputs"]
    assert len(names) == len(set(names))
    driver = "synthesis_and_treewidth/synthesis/synthesis_portable.py"
    assert {driver, "hardware.py", "run_fresh.sh", "run_existing.sh",
            "start_synthesis.sh", "replay_inputs.json"} <= set(names)
    python_files = 0
    for name in names:
        path = (ROOT / name).resolve()
        assert ROOT in path.parents and path.is_file(), name
        if path.suffix == ".py":
            compile(path.read_bytes(), name, "exec")
            python_files += 1
    subprocess.run([sys.executable, "-B", str(ROOT / driver), "--help"],
                   check=True, stdout=subprocess.DEVNULL)
    return dict(replay_inputs=len(names), python_files=python_files)


def synthesis():
    from baseline import fingerprint
    pins=j(ROOT/"baseline_sha256.json")
    rr=csvrows(SYN/"results/graphs.csv")
    inputs=[json.loads(s) for s in (SYN/"results/inputs.jsonl").read_text().splitlines()]
    assert len(rr)==89754 and sum(r["verified"]=="1" for r in rr)==14700
    assert Counter(r["exp"] for r in inputs)=={"2A":7626,"2B":720,"2C":600,"2D":1200,"control":400}
    for r in inputs:
        if r["exp"] in ("2D","control"):
            assert r["forced_radix_overflow"]==r["forced_group_overflow"]==int(r["S_plus"]>r["F1"])
    assert fingerprint(SYN/"results/graphs.csv",("cpu_ms","wall_ms"))==pins["synthesis_and_treewidth/synthesis/results/graphs.csv"]
    rays=csvrows(SYN/"results/frontier_rays.csv")
    assert (len(rays),sum(int(r["graph_witnesses"]) for r in rays),sum(int(r["exact_word_enumerations"]) for r in rays))==(198,396,298)
    sys.path.insert(0,str(TREE/"src"))
    import verify
    assert reference().check_c(verify)==380
    return dict(inputs=len(inputs),compiled=len(rr),verified=14700,frontier_rays=len(rays),frontier_graphs=396,frontier_word_checks=298,physical_treewidth_graphs=380)

def auditing():
    r=AUD/"results"
    assert not j(r/"suite1_failures.json") and not j(r/"dense_summary.json")["failures"] and not j(r/"structural_detail.json")["failures"]
    s=j(r/"suite1_summary.json");small=s["small"]
    assert all(not g["failed"] for g in s.values())
    assert small["counts"]["legal"]==19910 and small["checks"]["E.equality_iff"]==6931 and small["checks"]["E.unique"]==918
    assert j(r/"dense_summary.json")["checks"]["sum_vertex_pairs"]==1556533
    threshold=[json.loads(z) for z in (r/"reduction_mixed.jsonl").read_text().splitlines()]
    assert len(threshold)==500 and len({(x["case"],tuple(x["x"])) for x in threshold})==500
    assert all(x["pass_threshold"] and x["pass_all_subsets"] and x["pass_capped"] for x in threshold)
    assert j(r/"literal_reduction.json")["passes"]
    reg=j(r/"solver_regressions.json")
    assert reg["failures"]==0 and reg["ttsp"]["critical_widths"]==[3,2,2] and reg["ttsp"]["fptas_widths"]["1e-22"]==3
    assert reg["cycle_rejections"]==4 and reg["method_tolerance_rejections"]==6
    validation=j(r/"benchmark_validation.json")
    assert not validation["failed_comparisons"] and [validation[k] for k in ("actual_3A","3B_graphs","3C_graphs","curve_rows","frontier_rows")]==[3210,390,1740,2520,30030]
    files=list((r/"trials").glob("*.json"))
    assert len(files)==3210
    pairs=0; losses=[]
    for f in files:
        rec=j(f);methods=rec["methods"]
        assert all(rec["verification"].values()) and len(rec["instance"]["cpu"])==1
        for name,v in methods.items():
            assert v["status"] in ("ok","timeout","memory_limit","inapplicable") and "comparison_error" not in v
            if methods["Exact"]["status"]=="ok" and v["status"]=="ok" and name not in ("Exact","CycleBound"):
                ratio=Fraction(v["max_ratio_exact"])
                assert v["lower_envelope"] and ratio>=1
                if name.startswith("FPTAS"):
                    assert ratio<=1+Fraction(name[5:])
                    pairs+=1;losses.append(1-1/ratio)
                else: assert ratio==1
    hulls_gz=r/"paired_hulls.jsonl.gz"
    if hulls_gz.is_file():
        archived=json.loads(subprocess.check_output([sys.executable,"-B",AUD/"replay_pairs.py"],text=True))
        assert archived["pairs"]==pairs
    elif os.environ.get("VERIFY_LIGHT")=="1":
        archived={"skipped_in_light_mode":True,"note":"Download the two data files and run install_records.py records to replay paired_hulls.jsonl.gz"}
    else:
        raise FileNotFoundError(f"Missing {hulls_gz}; pass --light for a compact check or run install_records.py records first.")
    cr=csvrows(r/"3c_raw.csv"); assert len(cr)==1740 and all(x["status"]=="ok" and x["correct"]=="True" for x in cr)
    curves=csvrows(r/"3d_curves.csv");fr=csvrows(r/"3d_frontier.csv")
    assert all(x["verified"]=="1" for x in curves) and all(x["strict_separation"]=="1" for x in fr)
    assert len({(x["B"],x["eps_power"]) for x in fr})==1001
    return dict(small=19910,thresholds=500,affine=6931,equality=918,gaps=1556533,core_graphs=1740,graphs=3210,ablation=390,frontier_cells=1001,approx_pairs=pairs,archived_hull_replay=archived,max_exact_loss=str(max(losses)))

def envdp():
    sys.path.insert(0,str(ENV/"src"))
    import verify
    return dict(SP=verify.audit_a(),radius2=verify.audit_b())

def certificates():
    ref=reference()
    for fn in (ref.circuits,ref.dominance,ref.entropy_and_grammar,ref.dictionaries,ref.planar): fn()
    p=CERT/"probe1_r2_context"; a=CERT/"round2_probeA_general_r"; b=CERT/"round2_probeB_ttsp_hierarchy"; tw=CERT/"probe2_tw_capacity"
    r=j(p/"r2_summary.json")
    assert [r[k]["stats"]["envelope_pass"] for k in ("small","multi","unit")]==[19910,1000,2000]
    assert [r[k]["stats"]["unit_pass"] for k in ("small","unit")]==[11293,2000] and not j(p/"r2_failures.json")
    assert sum(x["equal"] for x in j(p/"context.json")["rows"] if x["type"]=="same_triple")==2500
    assert not j(p/"context.json")["failures"] and not j(p/"r3.json")["failures"]
    assert sum(x["runs"] for x in j(a/"contexts.json")["cases"] if not x["failures"])==2500
    assert len(j(a/"contexts.json")["separators"])==3 and j(p/"wheatstone.json")["classes"]==1
    assert len(j(a/"unit.json")["rows"])==500 and not j(a/"unit.json")["failures"]
    assert [q["necessary_full_keys"] for q in j(a/"switch.json")]==[12,80,576]
    assert j(a/"circuit_check.json")["unpruned"]["distinct_extensions_per_prefix_summed"]==[9,193,6622,325904]
    assert len(j(tw/"codec.json")["rows"])==1000 and set(map(int,j(tw/"extremal.json")["all_budget"]))==set(range(3,61))
    g=j(b/"certify.json")["grammar"]; assert len(g["physical"])==72
    h=csvrows(b/"hull.tsv","\t")[-1];d=csvrows(b/"dense.tsv","\t")[-1]
    assert [int(h[k]) for k in ("B","aff","word")]==[39,6088,7394] and int(d["B"])==75 and int(d["empty"])==175580456
    assert j(b/"audit_final.json")["empty_max_pairs"]==175580456
    edges={tuple(sorted((u,v))) for u,v,_ in j(b/"topology.json")["first_nonplanar"]["edges"]}
    assert {(0,1),(2,3)}<=edges
    assert all(any(tuple(sorted((u,v))) in edges for u in left for v in right) for left in ({4},{5},{7}) for right in ({6},{0,1},{2,3}))
    return dict(r2_small=19910,r2_random=3000,r3_unit=500,substitutions=5000,codec_roundtrips=1000,dominance_prefixes=20415,letters=304,dictionary_widths=5,ranks=10,finite_affine=6088,finite_rays=7394,empty_pairs=175580456)

def corridor():
    sys.path[:0]=[str(ROAD),str(ENV/"src")]
    from models import generate,cases,case_key
    from common import graph_bytes
    from verify import fan
    from tables import records,build
    design={case_key(c):c for c in cases()}
    assert len(design)==4320
    pairs=Counter(); status=Counter(); largest=defaultdict(Fraction); sp=0
    for record in records():
        g=record["instance"];m=record["methods"]; hulls=record["hulls"]; case=design.pop(g["id"])
        n,edges,ops,ts,ss=generate(case)
        assert (ts,ss,n,len(edges),sum(e[2] for e in edges),len(edges)-n+1)==tuple(g[k] for k in ("topology_seed","sensor_seed","V","E","observed","b"))
        assert hashlib.sha256(graph_bytes(n,edges)).hexdigest()==g["graph_sha256"]
        expected={"CycleBound","Exact1","F1_10","F1_05","Exact2","F2_10","F2_05","GapDAG","Core"}
        if ops: expected.add("SP")
        assert set(m)==expected and (m["GapDAG"]["status"]=="inapplicable")==(g["A"]!=1)
        if g["placement"]!="bernoulli":assert g["observed"]==(g["E"]*40+50)//100
        for k,row in m.items():
            status[k+"/"+row["status"]]+=1
            assert row["status"] in {"ok","timeout","memory_limit","inapplicable"}
            if row["status"]!="ok":assert k not in hulls;continue
            assert row["rss_kib"]>0 and row["kernel_ms"]>=0
            if k=="Core":
                assert row["A"]==g["A"] and (not row["accepted"] or row["certificate"])
                continue
            h=hulls[k]; body="".join(" ".join(map(str,p))+"\n" for p in sorted(h)).encode()
            assert len(h)==row["width"] and hashlib.sha256(body).hexdigest()==row["hull_sha256"]
            if len(h[0])==2:
                assert all(max(a*t+b for a,b in h)==row[f"x{t}"] for t in (1,2,5))
                if k in ("Exact1","CycleBound","SP","GapDAG"): assert max(a for a,b in h)==g["A"]
            else:
                assert row["d111"]==max(sum(p) for p in h) and row["d211"]==max(sum(p)+p[0] for p in h)
        for k in ("GapDAG","SP"):
            if k in hulls and "Exact1" in hulls:
                assert sorted(hulls[k])==sorted(hulls["Exact1"])
                sp+=int(k=="SP")
        for k in ("F1_10","F1_05","F2_10","F2_05"):
            exact="Exact"+k[1]
            if k not in hulls or exact not in hulls:
                assert m[k]["loss"]=="NA";continue
            h=hulls[k]; truth=hulls[exact]
            if k[1]=="1":
                # Cumulative coordinates (a,a+b) over nonnegative directions.
                h=[(a,a+b) for a,b in h]; truth=[(a,a+b) for a,b in truth]
                rays={(1,0),(0,1)}
                for (a,b),(c,d) in itertools.combinations(h,2):
                    if (a-c)*(b-d)<0:rays.add((abs(b-d),abs(a-c)))
            else: rays=fan([tuple(p) for p in h])
            loss=Fraction(0)
            for ray in rays:
                support=lambda cloud:max(sum(x*y for x,y in zip(p,ray)) for p in cloud)
                e,v=support(truth),support(h)
                assert 0<=v<=e
                if e:loss=max(loss,Fraction(e-v,e))
            assert loss==Fraction(m[k]["loss"])<=Fraction(m[k]["epsilon"])
            pairs[k]+=1;largest[k]=max(largest[k],loss)
    assert not design and sp==2160
    for filename,rows in build().items():
        observed=csvrows(ROAD/filename)
        assert len(rows)==len(observed) and all(all(str(row.get(k,"NA") if row.get(k,"NA") is not None else "NA")==v for k,v in rec.items()) for row,rec in zip(rows,observed)),filename
    return dict(graphs=4320,SP_hull_pairs=sp,paired=dict(pairs),max_loss={k:str(v) for k,v in largest.items()},status=dict(status))

def baselines():
    from baseline import check
    from summary_checks import audit,flagship
    hw=j(ROOT/"hardware_manifest.json")
    assert "13.3.0" in hw["compiler"] and "3.12.3" in hw["python"]
    assert hw["physical_cores"]==56 and hw["logical_cpus"]==112 and "#define BOOST_VERSION 108300" in hw["boost"]
    siblings=hw["physical_core_siblings"]
    for field in ("audit_trial_cpus","treewidth_cpus","envdp_cpus","synthesis_cpus","corridor_cpus"):
        cpus=hw[field]
        assert len(cpus)==len(set(cpus)) and all(len(set(cpus)&set(group))<=1 for group in siblings.values())
    return dict(deterministic_fingerprints=check(ROOT),**audit(),**flagship())
PARTS=("sources","synthesis","auditing","envdp","certificates","corridor","baselines")
if __name__=="__main__":
    if not __debug__:raise SystemExit("Python assertions must be enabled")
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--part",choices=PARTS)
    cli.add_argument("--output",type=Path)
    cli.add_argument("--light",action="store_true",help="Skip 1.3 GB paired_hulls.jsonl.gz replay when verifying compact GitHub clone")
    args=cli.parse_args()
    if args.light: os.environ["VERIFY_LIGHT"]="1"
    if args.part:
        value=globals()[args.part]()
    else:
        value={}
        for part in PARTS:
            output=subprocess.check_output([sys.executable,"-B",__file__,"--part",part],text=True)
            value[part]=json.loads(output.splitlines()[-1])
        value["failures"]=0
    if args.output: args.output.write_text(json.dumps(value,indent=2)+"\n")
    print(json.dumps(value))

"""CPU benchmark driver. Each input has its own RNG seed. Only stdlib is used."""
import argparse
import csv
import hashlib
import json
import math
import os
import platform
import subprocess
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from fractions import Fraction as Q
from pathlib import Path
from time import perf_counter

from compiler import MODES, compile_graph, shared, validate
from inputs import MASTER_SEED, convex, depth_cases, fixed, primitive, separating
from verify import active_hull, inspect, oracle_depth, verify

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/"results"
BMODES = ("Naive-Piecewise","TTSP-Norm","DAG-Norm","DAG-Shared-Radix","DAG-Shared-Group","DAG-Shared-Best")
CMODES = ("Naive-Piecewise","TTSP-Norm","DAG-Shared-Radix","DAG-Shared-Group")


def stable_seed(key):
    return int.from_bytes(hashlib.sha256(f"{MASTER_SEED}/{key}".encode()).digest()[:8],"big")


def chord_vertices(c):
    return (3+math.isqrt(1+8*c))//2 + int(((3+math.isqrt(1+8*c))//2-1)*((3+math.isqrt(1+8*c))//2-2)//2 < c)


def entropy(m):
    H=m*(m-2)
    lo,hi=0,H
    while lo<hi:
        mid=(lo+hi)//2
        if (H+1)**(5*mid) >= 1 << H:
            hi=mid
        else:
            lo=mid+1
    return H,str(Q(H-1,4)),lo


def cases():
    rows,holes=[],[]
    def add(exp,axis,m,Avar,rep,terms,seed,typ="random"):
        rows.append(dict(id=f"{exp}/{axis}/{m}/{Avar}/{rep}",exp=exp,axis=axis,
                         m=m,parameter=str(Avar),rep=rep,kind=typ,seed=seed,terms=terms))
    rhos=[0,1,2,4,8,16,32,64,128,256,512,1024,2048,4096]
    grid=[("rho",A,r) for A in (16,256,65536) for r in rhos]
    grid.extend(("A",1<<l,r) for l in (1,2,4,8,12,16,20,24) for r in (1,16,256))
    for axis,A,rho in grid:
        for m in (1,2,4,8):
            if fixed(m,A,rho,0,True) is None:
                holes.append(dict(exp="2A",axis=axis,m=m,A=A,rho=rho,
                                  reason="distinct slopes exceed available integers" if m>A+1
                                  else "positive endpoint excess required for each crossing"))
                continue
            for rep in range(31):
                key=f"{A}_{rho}"
                seed=stable_seed(("2A",axis,m,key,rep))
                add("2A",axis,m,key,rep,fixed(m,A,rho,seed,rep==30),seed,
                    "naive-worst" if rep==30 else "random")
    for m in (3,4,6,8,12,16,24,32,48,64,96,128):
        for axis in ("separating","convex"):
            for rep in range(30):
                seed=stable_seed(("2B",axis,m,rep))
                t=separating(m,seed) if axis=="separating" else convex(m,m,seed)
                add("2B",axis,m,m,rep,t,seed,"extra-m3" if m==3 else "random")
    for m in (4,8,16,32,64,128,256):
        for ell in (4,8,12,16,24,32,48,64,96,128):
            if convex(m,ell,0) is None:
                holes.append(dict(exp="2C",m=m,ell=ell,
                                  min_A=sum(d+e for d,e in primitive(m-1))+1,
                                  max_A=(1<<ell)-1,reason="insufficient integral intercept drop"))
                continue
            for rep in range(10):
                seed=stable_seed(("2C",m,ell,rep))
                add("2C","phase",m,ell,rep,convex(m,ell,seed),seed)
    for rep,t in enumerate(depth_cases()):
        add("2D" if rep<1200 else "control","depth",len(t),"-",rep,t,MASTER_SEED,"distinct")
    return rows,holes


def run_case(case):
    exp,terms=case["exp"],case["terms"]
    assert validate(terms)==active_hull(terms)==terms
    A=terms[-1][0]
    F1=max(a+b for a,b in terms)
    S=sum(a for a,b in terms if b)
    rho=Q(F1-A,A)
    m=len(terms)
    if exp=="2A":
        assert (A,rho)==tuple(map(int,case["parameter"].split("_")))
    if exp=="2C" or (exp=="2B" and case["axis"]=="convex"):
        assert A.bit_length()==int(case["parameter"]) and all(b<A for _,b in terms)
    if exp=="2B" and case["axis"]=="separating":
        assert A==16*(1<<m)*m*m and rho==Q(m*m-1,4*m*m)
    assert m==case["m"]
    if exp=="2D":
        assert S==0 or Q(1,10)<=Q(S,F1)<=Q(5,2)
    optimal=oracle_depth(terms)
    L=(A-1).bit_length()
    clb=L+math.ceil(rho)
    dV=max(L+2,chord_vertices(clb))
    modes=BMODES if exp=="2B" else CMODES if exp=="2C" else MODES
    results=[]
    audited=exp in ("2D","control")
    for mode in modes:
        g,met=compile_graph(terms,mode)
        row=dict(id=case["id"],mode=mode,**met)
        wide_check = exp in ("2B","2C") and case["rep"] == 0 and mode != "Naive-Piecewise"
        if audited or wide_check:
            count,eps=verify(g,terms,met,mode.endswith("MinDepth"),mode.startswith(("Naive","TTSP")))
            row.update(actual_words=count,empty_a=eps[0],empty_b=eps[1],verified=1)
        if exp=="2A":
            ts=mode.startswith(("TTSP","Naive"))
            vlb=clb+2 if ts else dV
            blb=clb+2*vlb-1
            assert met["c"]>=clb and met["V"]>=vlb and met["B"]>=blb
            row.update(c_LB=clb,V_LB=vlb,B_LB=blb,c_ratio=str(Q(met["c"],clb)),
                       V_ratio=str(Q(met["V"],vlb)),B_ratio=str(Q(met["B"],blb)))
        results.append(row)
        del g
    info={**case,"A":A,"ell":A.bit_length(),"F1":F1,"S_plus":S,"rho":str(rho),
          "S_over_F1":str(Q(S,F1)),"d_star":optimal}
    if audited:
        for architecture in ("radix","group"):
            g=shared(terms,A,architecture,2)
            hull,d,words,_=inspect(g)
            assert d<=2 and words.get((),(0,0))==(0,S) and (hull==terms)==(S<=F1)
            if S>F1:
                assert max(a+b for a,b in hull)==S
            info["forced_"+architecture+"_empty"]=S
            info["forced_"+architecture+"_overflow"]=int(S>F1)
    if exp=="2B" and case["axis"]=="separating":
        H,sp,dagceil=entropy(m)
        info.update(family_entropy_bits=H,W_TTSP_lower=sp,
                    W_DAG_lower=f"{H}/(5*log2({H+1}))",W_DAG_lower_ceil=dagceil)
    return info,results


def manifest(jobs):
    def command(*args):
        return subprocess.check_output(args,text=True).strip()
    cpu=json.loads(command("lscpu","-J"))
    return dict(account=command("id","-un"),hostname=platform.node(),cwd=str(ROOT),
                os=platform.platform(),python=platform.python_version(),gpp=command("g++","-dumpfullversion"),
                logical_cpus=os.cpu_count(),affinity_cpus=len(os.sched_getaffinity(0)),
                pool_workers=jobs,lscpu=cpu,mem_total=Path("/proc/meminfo").read_text().splitlines()[0],
                started_utc=datetime.now(timezone.utc).isoformat(),seed=MASTER_SEED,
                stdlib_only=True,input_data="synthetic integer active envelopes",
                source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in sorted((ROOT/"src").glob("*.py"))})


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--jobs",type=int,default=16)
    args=parser.parse_args()
    assert platform.system()=="Linux" and ROOT.is_dir()
    caseset,holes=cases()
    OUT.mkdir(exist_ok=True)
    (OUT/"infeasible.json").write_text(json.dumps(holes,indent=2))
    dm=manifest(args.jobs)
    (ROOT/"hardware_manifest.json").write_text(json.dumps(dm,indent=2))
    start=perf_counter()
    with (OUT/"inputs.jsonl").open("w") as inp,(OUT/"graphs.csv").open("w") as csvfile:
        cols=["id","mode","V","E","B","c","O","depth","choice","materialized","cpu_ms","wall_ms",
              "c_LB","V_LB","B_LB","c_ratio","V_ratio","B_ratio","actual_words","empty_a","empty_b","verified"]
        writer=csv.DictWriter(csvfile,fieldnames=cols)
        writer.writeheader()
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            for idx,(info,records) in enumerate(pool.map(run_case,caseset,chunksize=4),1):
                inp.write(json.dumps(info,separators=(",",":"))+"\n")
                writer.writerows(records)
                if idx%500==0:
                    print(f"completed {idx}/{len(caseset)}",flush=True)
    dm.update(suite_seconds=round(perf_counter()-start,3),finished_suite_utc=datetime.now(timezone.utc).isoformat())
    (ROOT/"hardware_manifest.json").write_text(json.dumps(dm,indent=2))
    print("finished",len(caseset),"inputs",flush=True)


if __name__=="__main__":
    main()

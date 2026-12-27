"""Run paired C1–C3 on worker processes with single-CPU affinity."""
import argparse
import fcntl
import gzip
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path
from models import cases,case_key,generate,seed

HERE = Path(__file__).resolve().parent
AUD = HERE.parent/"auditing_and_multideletion"/"auditing"/"build"
V3 = HERE.parent/"auditing_and_multideletion"/"envdp"
sys.path.insert(0,str(V3/"src"))
from common import graph_bytes, pool_for, cpu
from bench_ab import continuum
from geometry import dot

def digest(data):
    return hashlib.sha256(data).hexdigest()

def canonical(h):
    return "".join(" ".join(map(str,p))+"\n" for p in sorted(h)).encode()

def run(cmd,folder,data=None,cap=2048):
    rssfile = folder/"rss"
    # time accounts for the whole child tree even when timeout terminates the kernel.
    start=time.monotonic()
    proc=subprocess.run(["/usr/bin/time","-o",rssfile,"-f","%M","timeout","-k","0.5","30",
                         "prlimit",f"--as={cap*2**20}","--",*cmd],
                        input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    rss=int(rssfile.read_text().splitlines()[-1])
    row=dict(status="ok",wall_ms=(time.monotonic()-start)*1000,rss_kib=rss)
    if proc.returncode:
        if proc.returncode in (124,137): row["status"]="timeout"
        elif b"memory_limit" in proc.stdout or b"bad_alloc" in proc.stderr: row["status"]="memory_limit"
        else: raise RuntimeError((cmd,proc.returncode,proc.stdout[-300:],proc.stderr[-300:]))
    return proc.stdout.decode(),row

def loss1(exact,approx):
    rays={Fraction(1)}
    for h in (exact,approx):
        pts=sorted(h)
        for (a,b),(c,d) in zip(pts,pts[1:]):
            rays.add(Fraction(b-d,c-a))
    witnesses=[(max(a*x+b for a,b in exact),max(a*x+b for a,b in approx),str(x)) for x in rays]
    witnesses.append((max(a for a,b in exact),max(a for a,b in approx),"infinity"))
    assert all(0<a<=e for e,a,x in witnesses)
    return max((1-Fraction(a,e),x) for e,a,x in witnesses)

def measure(case,folder):
    family,size,eta,rep,theta,placement=case
    n,edges,ops,topseed,fieldseed=generate(case)
    data=graph_bytes(n,edges)
    path=folder/"graph";path.write_bytes(data)
    spdata=(f"{n} {len(edges)} {len(ops)}\n".encode()+data.split(b"\n",1)[1]+
            "".join(f"{k} {l} {r}\n" for k,l,r in ops).encode())
    base=dict(id=case_key(case),family=family,size_index=size,eta=eta/100,rep=rep,theta=theta/100,
              placement=placement,V=n,E=len(edges),b=len(edges)-n+1,observed=sum(e[2] for e in edges),
              graph_sha256=digest(data),topology_seed=topseed,sensor_seed=fieldseed,cpu=cpu())
    hulls,rows={},{}
    methods=["CycleBound","Exact1","F1_10","F1_05","Exact2","F2_10","F2_05","Core"]
    if ops: methods.append("SP")
    random.Random(seed("order",*case)).shuffle(methods)
    def execute(m):
        out=folder/"hull"
        eps="0.1" if m.endswith("_10") else "0.05"
        if m=="Core":
            msg,r=run([AUD/"core_solver",path,"affine","1"],folder,cap=768)
            if r["status"]=="ok":
                accepted,A,Z,B,t1,t2,t3,_,_,_,ok,_=msg.split()
                r.update(A=int(A),Z=int(Z),B1=int(B),kernel_ms=sum(map(float,(t1,t2,t3))),
                         accepted=int(accepted),certificate=int(ok))
                assert not int(accepted) or int(ok)
        elif m in ("Exact2","F2_10","F2_05"):
            argv=["exact"] if m=="Exact2" else ["approx","1/10" if m.endswith("_10") else "1/20"]
            msg,r=run([V3/"build/env",*argv],folder,data)
            if r["status"]=="ok":
                head,*points=msg.splitlines()
                sec,kept,cand,count=head.split()
                h=[tuple(map(int,s.split())) for s in points]
                assert len(h)==int(count)>0
                r.update(kernel_ms=1000*float(sec),peak_states=int(kept),peak_candidates=int(cand),
                         d111=max(sum(p) for p in h),d211=max(2*p[0]+p[1]+p[2] for p in h))
                hulls[m]=h
        else:
            if m=="SP":
                msg,r=run([V3/"build/sp","SP",out],folder,spdata,cap=768)
                if r["status"]=="ok":
                    sec,_,peak,gaps,count=msg.split()
                    r.update(kernel_ms=1000*float(sec),peak_states=int(peak))
            else:
                mode="Exact" if m=="Exact1" else "FPTAS" if m.startswith("F1_") else m
                msg,r=run([AUD/"solver",path,mode,eps if mode=="FPTAS" else "0",out],folder,cap=768)
                if r["status"]=="ok":
                    status,ms,_,peak,count,*_=msg.split()
                    assert status=="ok"
                    r.update(kernel_ms=float(ms),peak_states=int(peak) if mode in ("Exact","FPTAS") else None)
            if r["status"]=="ok":
                h=[tuple(map(int,s.split())) for s in out.read_text().splitlines()]
                assert len(h)==int(count)>0
                r.update(A=max(a for a,b in h),**{f"x{x}":max(a*x+b for a,b in h) for x in (1,2,5)})
                hulls[m]=h
        if m in hulls:
            r.update(hull_sha256=digest(canonical(hulls[m])),width=len(hulls[m]))
        if m.startswith(("F1_","F2_")): r["epsilon"]=eps
        rows[m]=dict(order=len(rows)+1,**r)
    for method in methods: execute(method)
    A=rows["CycleBound"].get("A",rows["Core"].get("A"))
    assert A is not None
    base["A"]=A
    assert all(A==rows[k]["A"] for k in ("Core","Exact1","SP") if k in rows and "A" in rows[k])
    if A==1: execute("GapDAG")
    else: rows["GapDAG"]={"status":"inapplicable"}
    if "Exact1" in hulls:
        for k in ("SP","GapDAG"):
            if k in hulls: assert rows[k]["hull_sha256"]==rows["Exact1"]["hull_sha256"]
    for k in ("F1_10","F1_05","F2_10","F2_05"):
        exact="Exact"+k[1]
        if k in hulls and exact in hulls:
            if k[1]=="1": loss,w=loss1(hulls[exact],hulls[k])
            else:
                loss,ray,e,a,count=continuum(hulls[exact],hulls[k])
                w=list(ray)
                rows[k].update(ray_count=count,exact_support=e,approx_support=a)
            assert 0<=loss<=Fraction(rows[k]["epsilon"])
            rows[k].update(loss=str(loss),witness=w)
        else: rows[k]["loss"]="NA"
    return dict(instance=base,methods=rows,hulls=hulls)

def worker(case):
    key=case_key(case)
    target=HERE/"results"/(key+".json.gz")
    if target.exists(): return 0
    with (HERE/"tmp"/(key+".lock")).open("a") as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: return 0
        if target.exists():return 0
        with tempfile.TemporaryDirectory(dir=HERE/"tmp") as folder:
            record=measure(case,Path(folder))
            staging=Path(folder)/"complete.gz"
            staging.write_bytes(gzip.compress(json.dumps(record,separators=(",",":")).encode(),compresslevel=3,mtime=0))
            staging.replace(target)
        return 1

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--smoke",action="store_true")
    args=parser.parse_args()
    for p in ("tmp","results"): (HERE/p).mkdir(exist_ok=True)
    workload=list(cases())
    if args.smoke: workload=[("G1",0,15,0,40,"bernoulli"),("G2",1,30,0,40,"path-priority")]
    random.Random(20261206).shuffle(workload)
    cores=sorted(os.sched_getaffinity(0))
    physical=lambda i:tuple((Path(f"/sys/devices/system/cpu/cpu{i}/topology")/key).read_text() for key in ("physical_package_id","core_id"))
    assert len(set(map(physical,cores)))==len(cores)
    print("cores",cores,"design",len(workload),flush=True)
    with pool_for(cores) as pool:
        done=0
        for num in pool.imap_unordered(worker,workload):
            done+=num
            if num and done%100==0: print("completed by this pool",done,flush=True)
    print("complete",done,flush=True)


"""Generate reproducible cases and run one pinned single-threaded child per algorithm."""
import csv
import hashlib
import json
import os
import resource
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from portable_benchmark import cpu_record, pin_trial
from instances import graph,expanded,adversary,fixed_degree_er

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/"build"
RAW=ROOT/"results/trials"


def design():
    rows=[]
    for n in [16,32,64,128,256,512,1024,2048]:
        for w in [4,8]:
            for p in [.2,.5,.8]:rows.append(("layer",n,w,p))
        for d in [2.5,4.]:
            for p in [.3,.6]:rows.append(("er",n,d,p))
        for p in [.3,.6]:rows.append(("ttsp",n,0,p))
    rows += [("adversarial",n,0,0) for n in [4,6,8,10,12,14,16,20,24,32,48]]
    return rows


def key(f,n,param,p,seed):
    return f"{f}_{n}_{param}_{p}_{seed}"


def single(argv,folder,tag,limit):
    # wait4 provides per-child peak resident memory even on timeout.
    log=folder/(tag+".log")
    start=time.monotonic()
    with log.open("w") as f:
        pid=os.fork()
        if pid==0:
            try:
                os.dup2(f.fileno(),1);os.dup2(f.fileno(),2)
                cap=int(os.getenv("AUDIT_LIMIT_MIB","768"))*2**20
                if sys.platform.startswith('linux'):
                    resource.setrlimit(resource.RLIMIT_AS,(cap,cap))
                os.execv(argv[0],list(map(str,argv)))
            finally:os._exit(127)
        timeout=False
        while True:
            found,status,usage=os.wait4(pid,os.WNOHANG)
            if found:break
            remain=limit-(time.monotonic()-start)
            if remain<=0:
                os.kill(pid,signal.SIGKILL)
                _,status,usage=os.wait4(pid,0)
                timeout=True
                break
            time.sleep(min(.025,remain))
    rss_kib = usage.ru_maxrss//1024 if sys.platform == 'darwin' else usage.ru_maxrss
    return timeout,os.waitstatus_to_exitcode(status),rss_kib,log.read_text(),(time.monotonic()-start)*1000


def instance(index):
    pin_trial()
    cells=design()
    fam,size,param,p=cells[index//30];seed=index%30
    name=key(fam,size,param,p,seed)
    RAW.mkdir(exist_ok=True,parents=True)
    out=RAW/(name+".json")
    if out.exists():
        prev=json.loads(out.read_text())["instance"]
        if fam=="er" and prev.get("er_revision")!=2:
            pilot=ROOT/"results/er_generator_diagnostic";pilot.mkdir(exist_ok=True)
            out.replace(pilot/out.name)
        elif os.getenv("AUDIT_RECOMPUTE")!="1":return
    folder=BUILD/("trial_"+name);folder.mkdir(exist_ok=True)
    if fam=="adversarial":
        items,target,stages=adversary(size,721000+seed)
        n,es=expanded(stages)
    elif fam=="er":n,es=fixed_degree_er(size,param,p,721000+seed)
    else:n,es=graph(fam,size,param,p,721000+seed)
    desc={"family":fam,"size":size,"param":param,"p_obs":p,"seed":seed,"seed_offset":721000,
          "V":n,"E":len(es),"observed":sum(e[2] for e in es),"cpu":cpu_record(),
          "memory_cap_mib":int(os.getenv("AUDIT_LIMIT_MIB","768"))}
    fpath=folder/"graph.txt"
    with fpath.open("w") as f:
        f.write(f"{n} {len(es)}\n")
        f.writelines(f"{u} {v} {o}\n" for u,v,o in es)
    desc["sha256"]=hashlib.sha256(fpath.read_bytes()).hexdigest()
    if fam=="er":desc["er_revision"]=2
    ablate=(fam=="adversarial" and size in [10,12,14,16]) or (fam!="adversarial" and size in [64,128,256] and
           ((fam=="layer" and param==4 and p==.5) or (fam=="er" and param==4 and p==.6) or (fam=="ttsp" and p==.6)))
    desc["ablation"]=ablate
    methods=[("CycleBound",0),("GapDAG",0),("Exact",0),("FPTAS",.1),("FPTAS",.05),("FPTAS",.01),("BruteForce",0)]
    if ablate:methods+= [("NoPrune",0),("Pareto",0)]
    records={};verified={}
    for method,eps in methods:
        label=method+(str(eps) if eps else "")
        if method=="GapDAG" and records.get("CycleBound",{}).get("bits_A",0)>1:
            records[label]={"status":"inapplicable"};continue
        limit=10 if method=="BruteForce" else 30
        timeout,code,rss,stdout,wall=single([BUILD/"solver",fpath,method,eps,folder/(label+".hull")],folder,label,limit)
        r={"status":"timeout" if timeout else "error","limit_s":limit,"peak_rss_kib":rss,"process_ms":wall}
        toks=stdout.split()
        if not timeout and code==0 and len(toks)==9:
            status,ms,inrss,peak,width,bits,*ratios=toks
            r.update(status=status,ms=float(ms),kernel_rss_kib=(int(inrss)//1024 if sys.platform=='darwin' else int(inrss)),max_states=int(peak),
                     width=int(width),bits_A=int(bits),cycle_over_result=list(map(float,ratios)))
        elif not timeout:
            r.update(status="memory_limit" if "memory_limit" in stdout else "error",detail=stdout[:800],returncode=code)
        records[label]=r
    if records["Exact"]["status"]=="ok":
        for label,r in records.items():
            if label in ("CycleBound","Exact") or r["status"]!="ok":continue
            h1,h2=folder/"Exact.hull",folder/(label+".hull")
            if h1.read_bytes()==h2.read_bytes():
                r.update(max_ratio_exact="1/1",max_ratio=1.,lower_envelope=True)
            else:
                timeo,ret,rss,msg,elapsed=single([BUILD/"solver","compare",h1,h2],folder,"cmp_"+label,120)
                if ret==0 and not timeo:
                    rat,fraction,lower=msg.split()
                    r.update(max_ratio_exact=fraction,max_ratio=float(rat),lower_envelope=bool(int(lower)))
                else:r["comparison_error"]={"exit":ret,"timeout":timeo,"detail":msg[:120]}
        if seed==0 and fam!="adversarial" and size<=64:
            from exact import Gap
            gp=Gap(n,es);A,z,*_=gp.maxima()
            ref=gp.envelope(z)
            cpp=tuple(tuple(map(int,line.split())) for line in (folder/"Exact.hull").read_text().splitlines())
            verified["python_bigint_exact"]=ref==cpp
        if seed==0 and fam=="adversarial" and size<=16:
            from exact import canonical
            ref=canonical(stages)
            cpp=tuple(tuple(map(int,line.split())) for line in (folder/"Exact.hull").read_text().splitlines())
            verified["python_all_subsets"]=ref==cpp
    data={"instance":desc,"methods":records,"verification":verified}
    tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps(data,separators=(",",":"))+"\n");tmp.replace(out)
    shutil.rmtree(folder)


if __name__=="__main__":
    if sys.argv[1]=="count": print(30*len(design()))
    elif sys.argv[1]=="stale-er":
        stale=[]
        for i,(f,n,p,o) in enumerate(design()):
            if f!="er":continue
            for s in range(30):
                path=RAW/(key(f,n,p,o,s)+".json")
                if path.exists() and json.loads(path.read_text())["instance"].get("er_revision")!=2:
                    stale.append(30*i+s)
        (BUILD/"stale_er.json").write_text(json.dumps(stale))
        print(len(stale))
    else:
        i=int(sys.argv[1])
        if os.getenv("AUDIT_JOB_INDEX"):i=json.loads(Path(os.environ["AUDIT_JOB_INDEX"]).read_text())[i]
        instance(i)

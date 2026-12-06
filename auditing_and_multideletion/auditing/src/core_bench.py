import hashlib
import json
import os
import random
import shutil
import sys
from portable_benchmark import cpu_record, pin_trial
from benchmark import ROOT,BUILD,single
from instances import embedded,serial


def design():
    return ([(fam,k,0) for fam in ["optional","compulsory"] for k in [1,2,4,8,16,32,64,128,256,512,1024]]+
            [(fam,n,f) for fam in ["max","affine"] for n in [64,128,256,512,1024,2048] for f in [.1,.3,.5]])


def main(i):
    pin_trial()
    fam,size,frac=design()[i//30]; seed=i%30;r=random.Random(840000+seed)
    dest=ROOT/"results/core_trials";dest.mkdir(parents=True,exist_ok=True)
    name=f"{fam}_{size}_{frac}_{seed}"
    out=dest/(name+".json")
    if out.exists():
        if json.loads(out.read_text()).get("solver_revision")!=2:
            pilot=ROOT/"results/core_witness_diagnostic";pilot.mkdir(exist_ok=True)
            out.replace(pilot/out.name)
        elif os.getenv("AUDIT_RECOMPUTE")!="1":return
    folder=BUILD/("core_"+name);folder.mkdir(exist_ok=True)
    h=r.randint(4,12)
    if fam in ("optional","compulsory"):
        h=2;n,edges=serial(size,fam=="optional")
        for j in range(size):
            if r.getrandbits(1):
                p=3*j+1;a,b,_=edges[p];c,d,_=edges[p+1];edges[p]=(a,b,0);edges[p+1]=(c,d,1)
    else:n,edges=embedded(size,h,fam=="affine",frac,840000+seed)
    f=folder/"graph.txt"
    with f.open("w") as fp:
        fp.write(f"{n} {len(edges)}\n")
        fp.writelines(f"{u} {v} {o}\n" for u,v,o in edges)
    timeout,code,rss,msg,wall=single([BUILD/"core_solver",f,"affine" if fam=="affine" else "max",h],folder,"run",30)
    rec=dict(family=fam,size=size,target_fraction=frac,seed=seed,H=h,V=n,E=len(edges),solver_revision=2,cpu=cpu_record(),
             sha256=hashlib.sha256(f.read_bytes()).hexdigest(),peak_rss_kib=rss,process_ms=wall,status="timeout" if timeout else "error")
    if code==0 and not timeout:
        accept,A,Z,B,recog,extract,verify,ek,vk,de,ok,_=msg.split()
        acc=bool(int(accept));expected=fam!="optional"
        rec.update(status="ok",accept=acc,expected=expected,A=int(A),Z=int(Z),B1=int(B),
                   correct=acc==expected and (not acc or bool(int(ok))),recognition_ms=float(recog))
        if acc:rec.update(extract_ms=float(extract),verify_ms=float(verify),core_edges=int(ek),core_vertices=int(vk),
                          edge_ratio=int(ek)/len(edges),vertex_ratio=int(vk)/n,delta=int(de),realized_fraction=int(de)/len(edges))
    else:rec.update(detail=msg[:256],returncode=code)
    temp=out.with_suffix(".tmp");temp.write_text(json.dumps(rec)+"\n");temp.replace(out)
    shutil.rmtree(folder)


if __name__=="__main__":
    if sys.argv[1]=="count": print(len(design())*30)
    else: main(int(sys.argv[1]))

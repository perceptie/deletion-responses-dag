"""Complete Suite 1. All checks are counted; failed cases retain reproducible inputs."""
import csv
import itertools
import json
import os
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path
from first_round import path_oracle
from instances import graph, reduction, expanded, adversary, embedded
from exact import Gap, hull, ratio, canonical, trace_oracle
from cores import e_checks, shape

ROOT=Path(__file__).resolve().parents[1]
EPS=list(map(F,["0.5","0.2","0.1","0.05","0.01"]))


def worker(task):
    family,idx=task
    checks=Counter();fails=[];metrics={}
    def ck(key,ok,detail=None):
        checks[key]+=1
        if not ok: fails.append([key,detail])
    def metric(key,value):
        if key.startswith("sum_"):metrics[key]=metrics.get(key,0)+value
        else:metrics[key]=max(value,metrics.get(key,0))
    ck.metric=metric
    graph_spec=None
    try:
        if family=="small":
            n,chunk=idx
            pairs=list(itertools.combinations(range(n),2))
            start,end=chunk*300,min(3**len(pairs),(chunk+1)*300)
            counts=Counter()
            for i in range(start,end):
                k=i;edges=[]
                for u,v in reversed(pairs):
                    k,state=divmod(k,3)
                    if state: edges.append((u,v,int(state==2)))
                edges.sort()
                counts["encodings"]+=1
                oracle=path_oracle(n,edges)
                if oracle is None: continue
                counts["legal"]+=1
                A=audit_graph(n,edges,oracle,ck,True,True)
                counts["unit" if A==1 else "multi"]+=1
                if fails and not all(len(f)==3 for f in fails):
                    for f in fails:
                        if len(f)==2: f.append({"n":n,"encoding":i,"edges":edges})
            return family,idx,dict(counts),dict(checks),fails,metrics
        seed=idx+{"multi_er":800000,"multi_ttsp":900000,"unit":1000000,"embedded":1100000,
                  "adversarial":1200000,"reduction":1300000}[family]
        rng=random.Random(seed)
        if family in ("multi_er","multi_ttsp","unit"):
            unit=family=="unit"; n=rng.randint(6,14 if unit else 12)
            while True:
                kind="ttsp" if family=="multi_ttsp" else "er"
                n,edges=graph(kind,n,3.5,0.83 if unit else rng.uniform(.15,.6),rng.getrandbits(63))
                oracle=path_oracle(n,edges)
                if (max(oracle[1].values())==1)==unit: break
            graph_spec={"n":n,"edges":edges}
            audit_graph(n,edges,oracle,ck,unit or idx<2000,False)
        elif family=="embedded":
            n=rng.randint(8,30);h=rng.randint(2,min(15,n*n//4-1))
            n,edges=embedded(n,h,True,rng.uniform(.1,.5),seed)
            oracle=path_oracle(n,edges);graph_spec={"n":n,"edges":edges}
            actual=max(oracle[2][w] for w in oracle[1])
            ck("E.random_target",max(oracle[1].values())==1 and 2<=actual<=15 and
               max((b for w,b in oracle[2].items() if w not in oracle[1]),default=0)<=actual+1,actual)
            for key,ok in e_checks(n,edges,oracle): ck(key,ok)
        else:
            if family=="adversarial":
                nstage=4+idx%5
                items,target,stages=adversary(nstage,seed)
                x=(3,2)
            else:
                # The same 50 YES and 50 NO instances at all five fixed points.
                x=[(1,1),(3,2),(2,1),(5,2),(3,1)][idx//100]
                rng=random.Random(1300000+idx%100)
                nstage=2+idx%5
                items=[2*rng.randint(1,12) for _ in range(nstage)]
                target=sum(items[:rng.randint(1,nstage-1)]) if idx%100<50 else rng.randrange(1,sum(items),2)
                stages,threshold=reduction(items,target,x)
            n,edges=expanded(stages)
            graph_spec={"items":items,"target":target,"x":x}
            gap=Gap(n,edges);A,z,_,_=gap.maxima()
            ref=canonical(stages);exact=gap.envelope(z)
            ck("C.exact_branch_enumeration",exact==ref)
            if family=="adversarial":
                for eps in EPS: check_approx(gap,z,exact,eps,ck)
            else:
                yes=any(sum(items[i] for i in range(nstage) if mask>>i&1)==target for mask in range(1<<nstage))
                val=max(p*x[0]+q*x[1] for p,q in exact)
                ck("D.YES" if yes else "D.NO",(val>threshold)==yes,
                   {"beta_f":str(val),"threshold":str(threshold),"expected":yes} if (val>threshold)!=yes else None)
                if nstage<=3: ck("D.all_full_and_one_deleted_words",trace_oracle(n,edges)==exact)
        return family,idx,{"cases":1},dict(checks),[[*f,graph_spec] for f in fails],metrics
    except Exception as ex:
        import traceback
        return family,idx,{},dict(checks),[["ERROR",traceback.format_exc(),graph_spec]],metrics


def check_approx(gap,z,ref,eps,ck):
    track={"max_kept":0,"calls":0,"thinned":0}
    h=gap.envelope(z,eps,track)
    observed=ratio(ref,h)
    ck("C.fptas_"+str(eps),observed<=1+eps and ratio(h,ref)<=1)
    suffix="_"+str(eps)
    ck.metric("sum_prunings"+suffix,track["calls"])
    ck.metric("sum_thinned"+suffix,track["thinned"])
    ck.metric("max_retained"+suffix,track["max_kept"])
    ck.metric("max_ratio"+suffix,observed)
    from exact import delta
    k=track["max_kept"]
    upper_delta=delta(gap.n,eps)+F(2,10**65)
    ck("C.width_"+str(eps),k<=2 or (k-2)**2*upper_delta<=4)


def audit_graph(n,e,oracle,ck,do_approx,do_e):
    paths,a,b=oracle
    gap=Gap(n,e);A,z,w,unit=gap.maxima()
    ref=hull((a[k],b[k]) for k in a.keys()|b.keys())
    ck("A.Z",z==max((b[k] for k in b if k not in a),default=0))
    ck("A.multiplicity",A==max(a.values()))
    if z: ck("A.positive_witness",w is not None and a[w]==0 and b[w]==z)
    else: ck("A.zero_sentinel",w is None)
    if A==1:
        intercept,w1=unit
        ck("B.witness",a[w1]==1 and b[w1]==intercept)
        ck("B.envelope",hull([(0,z),(1,intercept)])==ref)
    ck("C.exact",gap.envelope(z)==ref)
    if do_approx:
        for eps in EPS: check_approx(gap,z,ref,eps,ck)
    if do_e:
        for key,val in e_checks(n,e,oracle): ck(key,val)
    return A


def main():
    jobs=[("small",(n,c)) for n in range(2,6) for c in range((3**(n*(n-1)//2)+299)//300)]
    for fam,m in [("multi_er",5000),("multi_ttsp",5000),("unit",2000),("embedded",500),
                  ("reduction",500),("adversarial",100)]:
        jobs.extend((fam,i) for i in range(m))
    acc={}; errors=[]
    with (ROOT/"results/suite1_raw.jsonl").open("w") as out, ProcessPoolExecutor(max_workers=int(os.getenv("AUDIT_WORKERS","16"))) as pool:
        for fam,i,count,checks,fail,metrics in pool.map(worker,jobs,chunksize=8):
            out.write(json.dumps([fam,i,count,checks,fail,metrics],default=str,separators=(",",":"))+"\n")
            group=acc.setdefault(fam,{"counts":Counter(),"checks":Counter(),"failed":Counter(),"metrics":{}})
            group["counts"].update(count);group["checks"].update(checks)
            for key,val in metrics.items():
                prev=group["metrics"].get(key,0)
                group["metrics"][key]=prev+val if key.startswith("sum_") else max(prev,val)
            for key,detail,data in fail:
                group["failed"][key]+=1;errors.append({"family":fam,"id":i,"assertion":key,"details":detail,"input":data})
    (ROOT/"results/suite1_summary.json").write_text(json.dumps(acc,indent=2,default=str)+"\n")
    (ROOT/"results/suite1_failures.json").write_text(json.dumps(errors,indent=2)+"\n")
    print(json.dumps({g:{**v["counts"],"failures":sum(v["failed"].values())} for g,v in acc.items()}),flush=True)


if __name__=="__main__": main()

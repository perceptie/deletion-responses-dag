"""Independent check of both full V by V gap tables and the dense Theorem A implementation."""
import json
import os
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
import suite1
from first_round import gap_dp

ROOT=Path(__file__).resolve().parents[1]


def dense(n,es,oracle,ck,*args):
    paths,a,b=oracle
    z,w,nu,eta=gap_dp(n,es)
    adj=[[] for _ in range(n)]
    for u,v,o in es:adj[u].append((v,o))
    for i in range(n):
        zero=[0]*n;one=[0]*n
        def dfs(v,obs):
            (one if obs else zero)[v]+=1
            for j,o in adj[v]:
                if obs+o<=1:dfs(j,obs+o)
        dfs(i,0)
        ck("dense.N_all_columns",zero==nu[i],{"start":i,"expected":zero,"actual":nu[i]} if zero!=nu[i] else None)
        ck("dense.eta_all_columns",one==eta[i],{"start":i,"expected":one,"actual":eta[i]} if one!=eta[i] else None)
    expected=max((c for k,c in b.items() if not a[k]),default=0)
    ck("dense.Z",z==expected)
    ck("dense.witness",(w is None if not z else a[w]==0 and b[w]==z))
    ck.metric("sum_vertex_pairs",n*n)
    return max(a.values())


def run(job):
    suite1.audit_graph=dense
    return suite1.worker(job)


if __name__=="__main__":
    jobs=[("small",(n,c)) for n in range(2,6) for c in range((3**(n*(n-1)//2)+299)//300)]
    for fam,sz in [("multi_er",5000),("multi_ttsp",5000),("unit",2000)]:
        jobs.extend((fam,i) for i in range(sz))
    tally=Counter();fail=[]
    with Pool(int(os.getenv("AUDIT_VERIFY_WORKERS","4"))) as pool,(ROOT/"results/dense_raw.jsonl").open("w") as f:
        for fam,idx,counts,checks,errors,metrics in pool.imap(run,jobs,chunksize=8):
            tally.update(checks);tally.update(metrics)
            if errors:fail.append([fam,idx,errors])
            f.write(json.dumps([fam,idx,checks,metrics,errors],separators=(",",":"))+"\n")
    (ROOT/"results/dense_summary.json").write_text(json.dumps({"checks":tally,"failures":fail},indent=2)+"\n")

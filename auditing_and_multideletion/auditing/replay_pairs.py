"""Regenerate eligible 3A hulls and independently replay every recorded rational ratio."""
import argparse
import bisect
import gzip
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from fractions import Fraction
from multiprocessing import Pool,SimpleQueue
from pathlib import Path

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"src"))
from instances import graph,expanded,adversary,fixed_degree_er
RESULT=ROOT/"results"
ARCHIVE=RESULT/"paired_hulls.jsonl.gz"
METHODS=("FPTAS0.1","FPTAS0.05","FPTAS0.01")
def pin(queue):
    os.sched_setaffinity(0,{queue.get()})
def regenerate(path):
    rec=json.loads(path.read_text())
    m=rec["methods"];i=rec["instance"]
    wanted=[k for k in METHODS if m[k]["status"]=="ok" and m["Exact"]["status"]=="ok"]
    if not wanted:return None
    fam,size,p,nth=i["family"],i["size"],i["p_obs"],721000+i["seed"]
    if fam=="adversarial":
        _,_,stages=adversary(size,nth);n,e=expanded(stages)
    elif fam=="er":n,e=fixed_degree_er(size,i["param"],p,nth)
    else:n,e=graph(fam,size,i["param"],p,nth)
    data=(f"{n} {len(e)}\n"+"".join(f"{u} {v} {o}\n" for u,v,o in e)).encode()
    assert hashlib.sha256(data).hexdigest()==i["sha256"]
    hs={}
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        f=Path(tmp)/"graph";f.write_bytes(data);h=Path(tmp)/"h"
        for k in ("Exact",*wanted):
            cmd=[ROOT/"build/solver",f,"Exact" if k=="Exact" else "FPTAS","0" if k=="Exact" else k[5:],h]
            z=subprocess.run(["prlimit","--as=805306368","--",*cmd],capture_output=True,check=True)
            assert z.stdout.split()[0]==b"ok"
            pts=[list(map(int,l.split())) for l in h.read_text().splitlines()]
            assert len(pts)==m[k]["width"]
            hs[k]=pts
    return {"trial":path.name,"graph_sha256":i["sha256"],"hulls":hs}

def starts(h):
    assert all(x[0]<y[0] for x,y in zip(h,h[1:]))
    xs=[Fraction(x[1]-y[1],y[0]-x[0]) for x,y in zip(h,h[1:])]
    assert all(x>=1 for x in xs) and xs==sorted(set(xs))
    return xs

def compare(e,a):
    if e==a:return Fraction(1)
    ex,ax=starts(e),starts(a)
    ratios=[Fraction(e[-1][0],a[-1][0])]
    for x in set(ex+ax+[Fraction(1)]):
        slope,intercept=e[bisect.bisect_right(ex,x)]
        exact=slope*x+intercept
        slope,intercept=a[bisect.bisect_right(ax,x)]
        appr=slope*x+intercept
        ratios.append(exact/appr)
    assert min(ratios)>=1
    return max(ratios)

def verify_pairs():
    expected={}
    for path in (RESULT/"trials").glob("*.json"):
        rec=json.loads(path.read_text())
        m=rec["methods"]
        wanted={k for k in METHODS if m[k]["status"]=="ok" and m["Exact"]["status"]=="ok"}
        if wanted:expected[path.name]=(rec["instance"]["sha256"],{k:Fraction(m[k]["max_ratio_exact"]) for k in wanted})
    assert len(list((RESULT/"trials").glob("*.json")))==3210
    pairs=0;count=0;nonzero=0
    with gzip.open(ARCHIVE,"rt") as f:
        for line in f:
            z=json.loads(line);sha,ratios=expected.pop(z["trial"]);h=z["hulls"];assert sha==z["graph_sha256"] and set(h)=={"Exact",*ratios}
            for k,ratio in ratios.items():
                assert compare(h["Exact"],h[k])==ratio<=1+Fraction(k[5:])
                pairs+=1;nonzero+=ratio>1
            count+=1
    assert not expected
    return dict(graphs=count,pairs=pairs,nonzero=nonzero)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--generate",action="store_true")
    args=parser.parse_args()
    if args.generate:
        paths=sorted((RESULT/"trials").glob("*.json"));assert len(paths)==3210
        cpus=sorted(os.sched_getaffinity(0));q=SimpleQueue()
        for c in cpus:q.put(c)
        staging=ARCHIVE.with_suffix(".partial")
        with Pool(len(cpus),initializer=pin,initargs=(q,)) as pool,staging.open("wb") as raw,gzip.GzipFile(fileobj=raw,mode="wb",compresslevel=2,mtime=0) as dst:
            for z in pool.imap(regenerate,paths,chunksize=1):
                if z:dst.write((json.dumps(z,separators=(",",":"))+"\n").encode())
        staging.replace(ARCHIVE)
    print(json.dumps(verify_pairs()))


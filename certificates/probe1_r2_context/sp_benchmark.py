"""Each measured algorithm is a fresh, pinned, single-threaded process on the same input."""
from pathlib import Path
import hashlib
import json
import os
import random
import resource
import statistics
import subprocess
import sys
import time
from graphs import adversary, encode_tree, random_tree, oracle
from geometry import upper2

ROOT=Path(__file__).resolve().parent
CPU=min(os.sched_getaffinity(0))
sys.setrecursionlimit(10000)
for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name]="1"

def guard():
    os.sched_setaffinity(0,{CPU})
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def run_graph(t,fam,seed,param,repeat):
    ops,n,e=encode_tree(t);source=ROOT/"sp_input.tmp"
    source.write_text(f'{n} {len(e)} {len(ops)}\n'+''.join(f'{u} {v} {o}\n' for u,v,o in e)+''.join(f'{k} {l} {r}\n' for k,l,r in ops))
    row=dict(family=fam,seed=seed,parameter=param,V=n,E=len(e),input_sha256=digest(source),runs=[])
    for trial in range(repeat):
        for algo in (("SP","Gap") if (trial+seed)%2==0 else ("Gap","SP")):
            dest=ROOT/f"sp_{algo}.tmp"
            with source.open('rb') as fh:
                try:
                    p=subprocess.run([str(ROOT/"sp"),algo,str(dest)],stdin=fh,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180,preexec_fn=guard)
                except subprocess.TimeoutExpired:
                    row["runs"].append(dict(algo=algo,status="timeout_180s"));continue
            if p.returncode:
                row["runs"].append(dict(algo=algo,status="error",returncode=p.returncode,stderr=p.stderr.decode()[:500]));continue
            sec,rss,peak,gaps,h=p.stdout.split()
            res=dict(algo=algo,status="ok",seconds=float(sec),rss_KiB=int(rss),max_local=int(peak),positive_gaps=int(gaps),hull=int(h),sha256=digest(dest))
            if fam=="verification" and n<=12:
                counts=oracle(n,e,1);ref=upper2([(a,a+b) for a,b in counts.values()])
                physical=tuple((a,a+b) for a,b in [tuple(map(int,line.split())) for line in dest.read_text().splitlines()])
                res['literal_oracle_match']=physical==ref
            row['runs'].append(res)
    row['complete_match']=all(x['status']=='ok' for x in row['runs']) and len({x['sha256'] for x in row['runs']})==1
    if not row['complete_match']:row['edges']=e;row['ops']=ops
    return row

def main():
    out=ROOT/'sp_results.jsonl'
    with out.open('w') as f:
        def save(*args):row=run_graph(*args);f.write(json.dumps(row)+'\n');f.flush()
        for i in range(1000):
            seed=830000+i;r=random.Random(seed);n=4+i%253
            save(random_tree(n,r),'verification',seed,n,1)
        for n in (64,256,1024,2048,4096):
            for i in range(5):
                seed=870000+n+i;save(random_tree(n,random.Random(seed)),'random_benchmark',seed,n,3)
        for n in range(4,15):
            tree,*_=adversary(n);save(tree,'subset_sum',670000+n,n,3)
    for p in [ROOT/"sp_input.tmp",ROOT/"sp_SP.tmp",ROOT/"sp_Gap.tmp"]:p.unlink(missing_ok=True)
    rows=[json.loads(l) for l in out.read_text().splitlines()]
    groups={}
    for fam in ['random_benchmark','subset_sum']:
        for n in sorted({r['parameter'] for r in rows if r['family']==fam}):
            rr=[r for r in rows if r['family']==fam and r['parameter']==n]
            g={}
            for algo in ('SP','Gap'):
                runs=[s for r in rr for s in r['runs'] if s['algo']==algo and s['status']=='ok']
                g[algo]=dict(n=len(runs),seconds_median=statistics.median([s['seconds'] for s in runs]) if runs else None,
                    rss_KiB_median=statistics.median([s['rss_KiB'] for s in runs]) if runs else None,
                    rss_KiB_max=max([s['rss_KiB'] for s in runs],default=None))
            groups[f'{fam}/{n}']=g
    summary=dict(cpu=CPU,V_range=[4,256],verification_match=sum(r['complete_match'] for r in rows if r['family']=='verification'),
        mismatches=[(r['family'],r['seed']) for r in rows if not r['complete_match']],literal_matches=[s['literal_oracle_match'] for r in rows for s in r['runs'] if 'literal_oracle_match' in s],benchmarks=groups)
    (ROOT/'sp_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':main()


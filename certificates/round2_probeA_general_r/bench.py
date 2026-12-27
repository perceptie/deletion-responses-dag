"""Generate reproducible physical graphs and run the two binaries sequentially on CPU 0."""
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
import time
from graphs import random_tree, encode_tree, random_graph, adversary, oracle
from geometry import worst, brute_hull, cumulative

sys.setrecursionlimit(30000)
if hasattr(sys,"set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)
ROOT=Path(__file__).resolve().parent


def layered(n,rng):
    width=max(2,math.isqrt(n))
    layers=[[0]]+[list(range(i,min(n-1,i+width))) for i in range(1,n-1,width)]+[[n-1]]
    pairs=set()
    for a,b in zip(layers,layers[1:]):
        pairs.update((u,rng.choice(b)) for u in a)
        pairs.update((rng.choice(a),v) for v in b)
        pairs.update((u,v) for u in a for v in b if rng.random()<min(1,2/len(b)))
    return [(u,v,int(rng.random()<.5)) for u,v in sorted(pairs)]


def instance(family,param,seed):
    rng=random.Random(seed)
    if family=='layered':return param,layered(param,rng)
    if family=='ER':return param,random_graph(param,rng,.5)
    if family=='TTSP':return encode_tree(random_tree(param,rng))[1:]
    return encode_tree(adversary(param)[0])[1:]


def trial(mode,data):
    start=time.perf_counter()
    try:
        command=[str(ROOT/'env'),mode]+(['1/10'] if mode=='approx' else [])
        proc=subprocess.run(command,input=data,capture_output=True,timeout=15)
    except subprocess.TimeoutExpired as err:
        text=(err.stderr or b'').splitlines()
        return dict(status='timeout',limit_s=15,wall_s=time.perf_counter()-start,
                    kept_lower_bound=int(text[-1].split()[0]) if text else 1),None
    wall=time.perf_counter()-start
    if proc.returncode:return dict(status='error',code=proc.returncode,stderr=proc.stderr.decode()[-500:]),None
    lines=proc.stdout.splitlines()
    sec,peak,raw,size=lines[0].split()
    points=tuple(sorted(tuple(map(int,s.split())) for s in lines[1:]))
    assert len(points)==int(size)
    return dict(status='ok',compute_s=float(sec),wall_s=wall,peak_kept=int(peak),peak_candidates=int(raw),sink=len(points)),points


def main():
    assert os.sched_getaffinity(0)=={0}
    rows=[]
    seeds=[(f,n,910000+1000*i+n+j*10000) for j,f in enumerate(['layered','ER','TTSP']) for n in [16,64,256,512] for i in range(3)]
    seeds += [('SUBSET-SUM',n,670000+n) for n in [4,6,8,10,12,14,16,20]]
    with gzip.open('hulls.jsonl.gz','wt',compresslevel=3) as hulls,open('bench.jsonl','w') as report:
        for family,param,seed in seeds:
            n,e=instance(family,param,seed)
            data=(f'{n} {len(e)}\n'+''.join(f'{u} {v} {o}\n' for u,v,o in e)).encode()
            row=dict(family=family,parameter=param,seed=seed,V=n,E=len(e),input_sha256=hashlib.sha256(data).hexdigest())
            curves={}
            for mode in (['exact','approx'] if len(rows)%2==0 else ['approx','exact']):
                result,pts=trial(mode,data)
                row[mode]=result
                if pts is not None:
                    curves[mode]=pts
                    hulls.write(json.dumps(dict(family=family,seed=seed,mode=mode,points=pts))+'\n')
                if param==16 and family in ('layered','ER','TTSP') and mode=='exact' and pts is not None:
                    literal=set(map(cumulative,oracle(n,e,2).values()))
                    skyline=[p for p in literal if not any(q!=p and all(a<=b for a,b in zip(p,q)) for q in literal)]
                    row['literal_match']=pts==brute_hull(skyline)
            if len(curves)==2:
                err,ray=worst(curves['exact'],curves['approx'])
                row['continuum_loss']=str(err);row['attaining_ray']=ray
                row['within_epsilon']=11*err<=1
            else:row['continuum_loss']=None
            report.write(json.dumps(row)+'\n');report.flush();rows.append(row)
    Path('bench_meta.json').write_text(json.dumps(dict(cpu=0,affinity=sorted(os.sched_getaffinity(0)),epsilon='1/10',time_limit_s=15,
        OMP_NUM_THREADS=os.environ.get('OMP_NUM_THREADS'),platform=platform.platform(),python=sys.version,
        compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
        flags='-O3 -std=c++17',completed=len(rows),load_end=os.getloadavg()),indent=2)+'\n')


if __name__=='__main__':main()

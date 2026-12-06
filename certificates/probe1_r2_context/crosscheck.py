"""Additional cross-checks of the constructed SUBSET-SUM stages and extremal data."""
from collections import defaultdict,Counter
from itertools import combinations
from pathlib import Path
from fractions import Fraction
import json,random
from graphs import adversary,encode_tree
from geometry import layers,cumulative,hull3,brute_hull,upper2
from r2 import envelope,gaps,conv
from rigidity import capacity
ROOT=Path(__file__).resolve().parent

def stage_cloud(arms):
    c=defaultdict(lambda:[0,0,0])
    for k,(p,q) in enumerate(arms):
        for count,w in [(p,(3*k,3*k+2)),(q,(3*k,3*k+1,3*k+2))]:
            if not count:continue
            for j in range(3):
                for ds in combinations(w,j):c[tuple(i for i in w if i not in ds)][j]+=count
    return tuple(map(layers,hull3(cumulative(v) for v in c.values())))

def main():
    results={}
    for n in range(4,13):
        t,it,target,stages=adversary(n);_,v,e=encode_tree(t);inc,cols=gaps(v,e,2)
        physical,*_=envelope(v,inc,cols)
        h=((1,0,0),)
        for stage in stages:
            z=stage_cloud(stage);h=tuple(map(layers,hull3(cumulative(conv(p,g)) for p in h for g in z)))
        pr=upper2((q[0],q[1]) for q in physical)
        res=dict(stages=n,items=it,target=target,equal=tuple(sorted(map(cumulative,h)))==physical,
                projected_upper2_size=len(pr),physical_upper3_size=len(physical))
        if not res['equal']:res.update(symbolic=h,physical=physical)
        results[n]=res
    ext=json.loads((ROOT/'extremal.json').read_text())
    bad=[r for r in ext['frontier'] if r[3]>capacity(r[2]-r[1]+1,r[0]=='full')]
    certificates=json.loads((ROOT/'surplus_certificates.json').read_text())
    total=len(certificates)
    assert all(r['prev_capacity'] is None or r['prev_capacity']<r['H'] for r in certificates)
    eqstats=json.loads((ROOT/'rigidity_classes.json').read_text())['stats']
    counts=Counter((r['sector'],r['H']) for r in map(json.loads,(ROOT/'extremal_equality.jsonl').read_text().splitlines()))
    assert all(c==eqstats[f'{k}/{h}']['encodings'] for (k,h),c in counts.items())
    rng=random.Random(760123);mismatch=[]
    for i in range(600):
        pts=[tuple(rng.randrange(15) for _ in range(3)) for _ in range(rng.randrange(1,14))]
        if hull3(pts)!=brute_hull(pts):mismatch.append([i,pts,hull3(pts),brute_hull(pts)])
    (ROOT/'crosscheck.json').write_text(json.dumps(dict(symbolic=results,frontier_capacity_failures=bad,
        checked_frontier_cells=len(ext['frontier']),surplus_witnesses=total,geometry_clouds=600,geometry_failures=mismatch),indent=2)+'\n')
if __name__=='__main__':main()


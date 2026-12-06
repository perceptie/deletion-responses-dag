"""Balanced canonical data set of 100 distinct, coprime, mixed-parity SUBSET SUM instances."""
import json
import math
import random
from multiprocessing import Pool
from pathlib import Path
from instances import reduction,expanded
from exact import Gap,trace_oracle,canonical

ROOT=Path(__file__).resolve().parents[1]


def cases():
    rng=random.Random(596201);seen=set();out=[]
    for expected in (True,False):
        for j in range(50):
            while True:
                n=2+j%5
                a=tuple(rng.randint(2,43) for i in range(n))
                if math.gcd(*a)!=1 or not any(x%2==0 for x in a):continue
                t=rng.randint(1,sum(a)-1)
                sums={0}
                for x in a:sums|={v+x for v in sums}
                if (t in sums)!=expected or (tuple(sorted(a)),t) in seen:continue
                seen.add((tuple(sorted(a)),t));out.append((len(out),a,t,expected));break
    return out


def capped_decision(gap, z, x, integer_threshold):
    """Decide f(alpha/beta) > L using integer coordinates and a strict cutoff."""
    if integer_threshold < 0:
        return True
    scaled_threshold = x[1] * integer_threshold
    cap = scaled_threshold + 1
    left={0:{(1,0)}};right={}
    for v in sorted(gap.left|gap.right):
        if gap.inc[v]:left[v]=set().union(*(right[u] for u in gap.inc[v]))
        if v in gap.right:
            right[v]={(min(cap,p*a),min(cap,q*a+p*b)) for u,a,b in gap.cols[v] if a for p,q in left[u]}
    return max([x[1]*z]+[x[0]*p+x[1]*q for p,q in right[gap.n-1]]) > scaled_threshold


def run(arg):
    (i,items,target,expected),x=arg
    stages,L=reduction(items,target,x);n,e=expanded(stages)
    gap=Gap(n,e);_,z,*_=gap.maxima()
    exact=gap.envelope(z)
    y=max(x[0]*p+x[1]*q for p,q in exact)
    small=len(items)<=3
    capped=capped_decision(gap,z,x,L//x[1])
    return dict(case=i,items=items,target=target,expected=expected,x=x,V=n,E=len(e),
                beta_f=str(y),threshold=str(L),pass_threshold=(y>L)==expected,
                pass_all_subsets=canonical(stages)==exact,pass_capped=capped==expected,
                all_words=trace_oracle(n,e)==exact if small else None)


if __name__=="__main__":
    jobs=[(c,x) for c in cases() for x in [(1,1),(3,2),(2,1),(5,2),(3,1)]]
    with Pool(4) as pool,(ROOT/"results/reduction_mixed.jsonl").open("w") as f:
        for r in pool.imap(run,jobs,chunksize=5):f.write(json.dumps(r)+"\n")

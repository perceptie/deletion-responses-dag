"""Seeded library search; save exact integer masses for every selected certificate."""
import json,math,subprocess
from pathlib import Path
from random import Random
def rate(r):
    T=r["total"];c=r["weighted"]/T
    h=math.log2(T)-(len(r["hist"])-1)*2-c*math.log2(.75)
    coll=sum(a*b for a,b in zip(r["useA"],r["useB"]))/T**2
    return 2*h/(10*r["q"]+2*c+2*coll)
def test(D,q):
    o=json.loads(subprocess.check_output(["./long_digits",str(q),*map(str,D)]))
    return rate(o),o
def main():
    rng=Random(20261201);details=[];final=[]
    for n in [3,4,5,6,7]:
        candidates={tuple(sorted([1]+rng.sample(range(2,5**7),n-1))) for _ in range(64)}
        for q in [4,6,8,9]:
            rows=[]
            for D in sorted(candidates):
                try:a,r=test(D,q)
                except subprocess.CalledProcessError as error:
                    if error.returncode!=2:raise
                    continue
                rows.append((a,D,r))
                details.append((n,q,D,a))
            rows.sort(reverse=True)
            if q==9:final.append(rows[0][2])
            candidates={r[1] for r in rows[:{4:12,6:3,8:1,9:1}[q]]}
    for D in [[1,7,13,22,28,29],[1,3,6,8,11,13,16]]:
        final.append(test(D,10)[1])
    Path("digit_search.json").write_text(json.dumps(dict(search=details,final=final)))
if __name__=="__main__":main()


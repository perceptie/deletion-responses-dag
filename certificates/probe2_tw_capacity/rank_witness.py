"""An exact rational prefix with a different unique winning word for every active ray."""
import json
from fractions import Fraction as F
from math import gcd,lcm


def certify(data):
    responses=[[tuple(p) for p in h] for h in data["responses"]]
    rays=list(map(tuple,data["word"]))
    x0=F(101,100)
    for power in range(3,30):
        e=F(1,10**power)
        slopes=[F(a,a*x0+b) for a,b in rays]
        p=[1-e*t*t for t in slopes]
        q=[pp*(x0-1)+2*e*t for pp,t in zip(p,slopes)]
        scale=lcm(*(w.denominator for w in p+q))
        main=[(int(scale*u),int(scale*v)) for u,v in zip(p,q)]
        # Two private guard labels per prefix branch. An optional third label
        # routes q copies. All deletion-only shadows are private to the branch.
        shadows={(0,u) for u,v in main}|{(0,v) for u,v in main}|{(v,0) for u,v in main}
        assert not (set(main)&shadows) and len(set(main))==len(main)
        prefix=main+sorted(shadows)
        cert={}
        for i,H in enumerate(responses):
            scores=[max((u+v)*a+u*b for a,b in H) for u,v in prefix]
            best=max(scores)
            j=scores.index(best)
            if j<len(main) and scores.count(best)==1:
                cert.setdefault(j,i)
        if len(cert)==len(rays):
            return dict(K=len(rays),x0=str(x0),epsilon=str(e),main=main,
                        response_index_for_prefix_word=[cert[i] for i in range(len(rays))])
    raise AssertionError("no simultaneous certificate")

if __name__=="__main__":
    with open("capacity.json") as f:data=json.load(f)
    result={c:{b:certify(d) for b,d in data[c].items()} for c in ("ttsp","dag")}
    with open("rank_witness.json","w") as f:json.dump(result,f)

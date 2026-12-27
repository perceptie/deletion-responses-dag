"""Read integer certificates; high-precision rate and physical checks on both tie orders."""
import json,math
from decimal import Decimal as D,getcontext
from pathlib import Path
from random import Random
from distributed import sim
from topology import bm
getcontext().prec=60
def certificate(r):
    q,lib=r["q"],r["D"];N=5**q
    n=sum(r["hist"]);assert n==N
    hi=len(r["hist"])-1
    weights=[3**c*4**(hi-c) for c in range(hi+1)]
    T=sum(v*w for v,w in zip(r["hist"],weights))
    W=sum(c*v*w for c,(v,w) in enumerate(zip(r["hist"],weights)))
    assert T==r["total"] and W==r["weighted"]==sum(r["useA"])==sum(r["useB"])
    usage=D(W)/D(T)
    collision=D(sum(x*y for x,y in zip(r["useA"],r["useB"])))/D(T*T)
    H=(D(T).ln()-2*hi*D(2).ln()-usage*(D(3)/4).ln())/D(2).ln()
    rate=2*H/(10*q+2*usage+2*collision)
    letters=[0,1,N//2,N-1]
    rr=[]
    for field in ["examplesA","examplesB"]:
        rr.append({a:(len(S),sum(1<<j for j in S)) for a,S in zip(letters,r[field])})
    taps=[(j,i,d,5**(q-j-1)*w*d) for j in range(q) for i,w in enumerate([5,3,2]) for d in lib]
    rng=Random(20261201);checks=[]
    for L in [1,6,12]:
        ds=[(rng.choice(letters),rng.choice(letters)) for _ in range(L)]
        G=sim(lib,q,ds,rr[0],taps,rr[1])
        checks.append(dict(L=L,digits=ds,V=G.n,E=len(G.edges),planar=bm(G)))
    return dict(D=lib,q=q,width=len(lib)+3,mean_taps=str(usage),mean_collision=str(collision),entropy=str(H),rate=str(rate),physical=checks)
if __name__=="__main__":
    a=[certificate(r) for r in json.loads(Path("digit_search.json").read_text())["final"]]
    Path("bounded_verify.json").write_text(json.dumps(a))


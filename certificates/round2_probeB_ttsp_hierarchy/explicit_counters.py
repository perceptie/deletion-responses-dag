"""Arithmetic suffix sharing for square, irrational rotation, and fixed-output SHA."""
import json,math
from pathlib import Path
from families import perturb
from reference_compiler import Graph
from block import exact_response
def build(m,kind):
    K=1<<m;S=math.isqrt(2*K*K)
    ds=perturb(m,kind);g=Graph()
    k_node=g.vertex();g.counter(k_node,1,K)
    s_node=None
    if kind=="rotation":
        s_node=g.vertex();g.counter(s_node,1,S)
    F=[]
    coeff=[]
    for j in range(1,m+1):
        i=j-1;A=8*m*(m+j);base=16*m*m-4*(m+j)**2
        F.append((K*A,K*base+ds[i]))
        core=g.guards(2);g.counter(core,k_node,A)
        if F[-1][1]==0:continue
        mid=g.vertex();g.edge(core,mid,True)
        h,r=0,ds[i]
        if kind=="rotation" and 0<i<m-1:
            base-=math.isqrt(2*i*i);h=i
            r=math.isqrt(2*(K*i)**2)-i*S
            assert 0<=r<i
        assert K*base+S*h+r==F[-1][1] and base>=0
        if base:g.counter(mid,k_node,base)
        if h:g.counter(mid,s_node,h)
        if r:g.counter(mid,1,r)
        coeff.append((base,h,r))
    assert exact_response(g)==tuple(F)
    assert len(g.edges)==len(set((u,v) for u,v,_ in g.edges))
    return dict(m=m,kind=kind,V=g.n,E=len(g.edges),B=g.n+len(g.edges),tw_ub=6 if s_node else 5,coeff=coeff)
if __name__=="__main__":
    Path("explicit_counters.json").write_text(json.dumps([build(m,k) for m in (16,32,64) for k in ("square","rotation","sha256")]))


"""Independent arithmetic certificates, exhaustive small dictionary, and zero-noise counterexamples."""
import hashlib
import json
from fractions import Fraction
from math import gcd
from pathlib import Path
from block import exact_response
from packing import dictionary_graph,ttsp
from reference_compiler import compile_graph,Graph


def zero_noise(m):
    terms=tuple((8*m*(m+j),16*m*m-4*(m+j)**2) for j in range(1,m+1))
    base,_=compile_graph(terms,"TTSP-Norm")
    G=Graph(n=base.n+1)
    joint=base.n
    for u,v,o in base.edges:G.edge(joint if u==1 else u,joint if v==1 else v,bool(o))
    G.counter(joint,1,1<<m)
    expected=tuple((a<<m,b<<m) for a,b in terms)
    assert ttsp(G) and exact_response(G)==expected
    return dict(m=m,B=G.n+len(G.edges),tw_ub=2)


def norm_verify():
    obj=json.loads(Path("extremal.json").read_text())
    rows=obj["rows"]
    comparisons=0
    for (a,c),indices in zip(rows,obj["dominators_d_1_to_39"],strict=True):
        for d,j in enumerate(indices,1):
            b,h=rows[j]
            for prefix in range(1,max(len(a),len(b),d)+1):
                s=sum(b[:prefix])
                z=sum(a[1:1+prefix])+a[0]*min(d,prefix)
                assert s**10*5**(c+d+1)>=z**10*5**h
                comparisons+=1
    return comparisons


def main():
    counts={}
    for q,L in [(1,2),(2,1)]:
        n=5**(q*L)
        rays=set()
        cases=0
        for a in range((5**q)**(L-1),n):
            for b in range(1,a+1):
                G=dictionary_graph(a,b,L,q)
                assert exact_response(G)==((a,b),)
                g=gcd(a,b)
                rays.add((a//g,b//g))
                cases+=1
        counts[f"q{q}_L{L}"]=(cases,len(rays))
    c=json.loads(Path("codec.json").read_text())
    for row in c["rows"]:
        n,e,k=row["V"],row["E"],row["k"]
        w=k.bit_length()
        assert row["bits"]==w*(n+e+1)+5*n+3*e+1
    rank=json.loads(Path("rank_witness.json").read_text())
    C=json.loads(Path("capacity.json").read_text())
    for family,items in rank.items():
        for b,certificate in items.items():
            states=certificate["main"]
            shadows={(0,p) for p,q in states}|{(0,q) for p,q in states}|{(q,0) for p,q in states}
            for i,j in enumerate(certificate["response_index_for_prefix_word"]):
                H=C[family][b]["responses"][j]
                def score(s):
                    p,q=s
                    return max(p*(a+h)+q*a for a,h in H)
                others=states[:i]+states[i+1:]+list(shadows)
                assert score(states[i])>max(map(score,others))
            assert len(states)==len(C[family][b]["word"])
    summary=dict(norm_integer_inequalities=norm_verify(),exhaustive_dictionary=counts,
                 zero_noise=[zero_noise(m) for m in (16,32,64,128)],rank_verified=True)
    with open("audit.json","w") as f:json.dump(summary,f)

if __name__=="__main__":
    main()

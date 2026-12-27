"""Audit grid keys, independently replay error certificates, and inspect all width-order records."""
import csv
import gzip
import hashlib
import json
import math
from collections import Counter
from fractions import Fraction
from itertools import combinations,groupby
from functools import lru_cache
from common import ROOT, RESULTS, NA, WIDTHS, BLOCKS, FAMILIES, digest, seed_for
from bench_ab import cases, hull_bytes
from graphs import random_tree, encode_tree, oracle
from random import Random
from summarize import read, grouped

def literal_hull(n,seed):
    _,v,e=encode_tree(random_tree(n,Random(seed)))
    pts={tuple(ab) for ab in oracle(v,e,1).values()}
    kept=[]
    for a,b in pts:
        # Strict dominance on an interval of real x>=1. Equality at an isolated
        # breakpoint creates no canonical vertex.
        lo,hi=Fraction(1),None
        for c,d in pts-{(a,b)}:
            if a==c and b<=d:
                break
            if a>c:
                lo=max(lo,Fraction(d-b,a-c))
            elif a<c:
                t=Fraction(b-d,c-a)
                hi=t if hi is None else min(hi,t)
        else:
            if hi is None or hi>lo:
                kept.append((a,b))
    return digest("".join(f"{a} {b}\n" for a,b in sorted(kept,reverse=True)).encode())

def audit_a():
    rr=read("v3a_sp_raw.csv")
    sanity=read("v3a_sp_sanity.csv")
    expected={(f,n,seed,i) for f,n,seed,i in cases("A")}
    groups=grouped(rr+sanity,"family","parameter","seed","replicate")
    assert {(f,int(n),int(seed),int(i)) for f,n,seed,i in groups}==expected
    for (f,n,seed,i),pair in groups.items():
        assert len(pair)==2 and {r["method"] for r in pair}=={"SP-EnvDP","EnvDP-Exact"}
        assert all(r["status"]=="ok" and float(r["kernel_ms"])>0 and int(r["peak_rss_kib"])>0 for r in pair)
        assert len({r["sha256"] for r in pair})==len({r["graph_sha256"] for r in pair})==1
        assert all(r["hull_match"]=="1" for r in pair)
        if f=="sanity":
            sha=literal_hull(int(n),int(seed))
            assert all(r["oracle_sha256"]==r["sha256"]==sha and r["oracle_match"]=="1" for r in pair)
    assert len(rr)==600 and len(sanity)==220 and len({r["graph_sha256"] for r in rr})==300
    for (n,),rows in grouped([r for r in rr if r["family"]=="SUBSET-SUM"],"parameter").items():
        assert len({r["weights"] for r in rows})==10
    return dict(benchmark_graphs=len(rr)//2,hash_matches=len(rr)//2,sanity_graph_draws=len(sanity)//2,
                distinct_sanity_graphs=len({r["graph_sha256"] for r in sanity}),sanity_method_checks=len(sanity))

def dot(v,p):
    return sum(a*b for a,b in zip(v,p))

def fan(approx):
    # Independent enumerator: intersect all pairs of defining planes and
    # retain feasible rays, without invoking polygon clipping.
    rays=set()
    for p in approx:
        normals=[(1,0,0),(0,1,0),(0,0,1)]
        normals.extend(tuple(a-b for a,b in zip(p,q)) for q in approx if q!=p)
        for a,b in combinations(normals,2):
            ray=(a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
            if max(ray)<=0:
                ray=tuple(-v for v in ray)
            if min(ray)<0 or not any(ray):
                continue
            k=math.gcd(*ray)
            ray=tuple(v//k for v in ray)
            if all(dot(v,ray)>=0 for v in normals):
                rays.add(ray)
    return rays

def audit_b():
    rows=read("v3b_r2_raw.csv")
    analytic=set(cases("B"))
    assert {(r["family"],int(r["parameter"]),int(r["seed"]),int(r["replicate"])) for r in rows}==analytic
    assert len(rows)==780
    lookup={(r["graph_sha256"],r["method"]):r for r in rows}
    assert len(lookup)==len(rows)
    seen=set()
    paired=0
    with gzip.open(RESULTS/"v3b_hulls.txt.gz","rb") as z:
        def records():
            while line:=z.readline():
                d=json.loads(line)
                body=b"".join(z.readline() for _ in range(d["count"]))
                key=(d["graph_sha256"],d["method"])
                r=lookup[key]
                assert key not in seen and r["hull_sha256"]==digest(body) and r["status"]=="ok"
                seen.add(key)
                h=tuple(tuple(map(int,l.split())) for l in body.splitlines())
                assert h==tuple(sorted(set(h))) and len(h)==int(r["sink_width"])
                yield d["graph_sha256"],d["method"],h
        for graph,gr in groupby(records(),key=lambda q:q[0]):
            hulls={method:h for _,method,h in gr}
            for method,h in hulls.items():
                r=lookup[graph,method]
                if method=="Exact" or "Exact" not in hulls:
                    assert r["exact_error"]==r["exact_error_decimal"]==NA
                    continue
                rays=fan(h)
                assert rays and len(rays)==int(r["ray_count"])
                exact=hulls["Exact"]
                # The recorded maximizer must actually attain the optimum.
                witness=tuple(map(int,r["attaining_ray"].split()))
                assert witness in rays
                error=Fraction(r["exact_error"])
                certified=Fraction(0)
                for ray in rays:
                    e=max(dot(ray,p) for p in exact)
                    a=max(dot(ray,p) for p in h)
                    assert 0<=a<=e
                    if ray==witness:
                        assert e==int(r["exact_support"]) and a==int(r["approx_support"]) and e>0
                        assert Fraction(e-a,e)==error
                    if e:
                        certified=max(certified,Fraction(e-a,e))
                assert certified==error<=Fraction(r["epsilon"]) and r["within_epsilon"]=="1"
                assert float(error)==float(r["exact_error_decimal"])
                paired+=1
    for r in rows:
        assert r["status"] in {"ok","timeout"}
        key=r["graph_sha256"],r["method"]
        assert (key in seen)==(r["status"]=="ok")
        if r["status"]=="timeout":
            assert r["kernel_ms"]==r["peak_states"]==r["exact_error"]==r["exact_error_decimal"]==NA
        if r["method"]!="Exact" and lookup[r["graph_sha256"],"Exact"]["status"]!="ok":
            assert r["exact_error"]==r["exact_error_decimal"]==NA
    assert paired==sum(r["exact_error"]!=NA for r in rows)
    return dict(graphs=len(analytic),runs=len(rows),ok=len(seen),timeouts=len(rows)-len(seen),
                exact_fptas_pairs=paired,independent_extreme_ray_checks=paired)

def replay_width(graph, order):
    # Fill each missing edge once through the earlier endpoint of a pair.
    # This replay uses the serialized order and never consults the heuristic.
    from itertools import combinations
    adj=[set() for _ in range(graph.n)]
    for u,v,_ in graph.edges:
        adj[u].add(v)
        adj[v].add(u)
    adj[0].add(1)
    adj[1].add(0)
    width=0
    for v in order:
        neighbors=adj[v]
        width=max(width,len(neighbors))
        for u in neighbors:
            adj[u].remove(v)
        for u,w in combinations(neighbors,2):
            adj[u].add(w)
            adj[w].add(u)
        neighbors.clear()
    return width

def audit_c():
    from block import compile_block,combine
    from bench_c import target,zero_graph,arithmetic_graph
    rows=read("v3c_tw_random_raw.csv")+read("v3c_tw_explicit.csv")+read("v3c_tw_collapse.csv")
    lookup={}
    for r in rows:
        m=int(r["m"])
        s=int(r.get("s",0))
        f=r["family"]
        i=int(r["replicate"]) if f=="random" else 0
        key=(m,s,f,i)
        assert key not in lookup
        lookup[key]=r
        assert r["response_match"]=="1" and r["target_sha256"]==r["response_sha256"] and int(r["hull_width"])==m
        assert int(r["V"])+int(r["E"])==int(r["B"])
        if s:
            w=min(int(r["explicit_tw_ub"]),int(r["minfill_tw_ub"]))
            assert w==int(r["tw_ub"]) and int(r["is_planar"]) in (0,1)
            assert int(r["B"])*math.log2(w+2)/m**2==float(r["normalized_budget"])
        else:
            assert int(r["tw_ub"])<=int(r["structural_bound"])<=6
    expected={(m,s,f,i) for m in WIDTHS for s in BLOCKS if s<=m for f in ("random",*FAMILIES)
              for i in (range(10) if f=="random" else (0,))}
    expected.update((m,0,f,0) for m in WIDTHS for f in FAMILIES)
    assert set(lookup)==expected
    seen=set()
    with gzip.open(RESULTS/"v4_tw_width_certificates.jsonl.gz","rt") as z:
        for line in z:
            c=json.loads(line)
            key=tuple(c["case"])
            r=lookup[key]
            assert key not in seen and c["graph_sha256"]==r["labeled_edges_sha256"]
            seen.add(key)
            m,s,f,i=key
            seed=seed_for("C",m,i) if f=="random" else None
            terms,ds=target(m,f,seed)
            if key[1]:
                assert sum(b["V"]-2 for b in c["blocks"])+2==int(r["V"])
                graphs=[]
                for start,b in zip(range(0,m,s),c["blocks"],strict=True):
                    g,_,_=compile_block(terms[start:start+s],terms[-1][0],b["mode"],b["q"])
                    graphs.append(g)
                    ids=set(range(b["V"]))
                    assert len(ids)==len(b["explicit_order"])==len(b["minfill_order"])
                    assert set(b["explicit_order"])==set(b["minfill_order"])==ids
                    assert b["explicit_order"][-2:]==b["minfill_order"][-2:]==[0,1]
                    assert replay_width(g,b["explicit_order"])==b["explicit_width"]
                    assert replay_width(g,b["minfill_order"])==b["minfill_width"]
                assert max(b["explicit_width"] for b in c["blocks"])==int(r["explicit_tw_ub"])
                assert max(b["minfill_width"] for b in c["blocks"])==int(r["minfill_tw_ub"])
                graph=combine(graphs)
            else:
                order=c["elimination_order"]
                assert len(order)==int(r["V"]) and set(order)==set(range(len(order)))
                graph,_=zero_graph(m,terms) if f=="zero" else arithmetic_graph(m,f,terms,ds)
                assert replay_width(graph,order)==int(r["tw_ub"])
            edge_data="".join(f"{u} {v} {o}\n" for u,v,o in graph.edges).encode()
            assert digest(edge_data)==r["labeled_edges_sha256"]
    assert seen==expected
    return dict(random=260,explicit_block=104,collapse=16,response_agreements=len(rows),
                independent_order_replays=len(seen))

def main():
    report=dict(suite_A=audit_a(),suite_B=audit_b(),suite_C=audit_c())
    (RESULTS/"audit.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report))
if __name__=="__main__":
    main()


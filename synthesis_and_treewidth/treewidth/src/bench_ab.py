"""Paired physical graph construction, timed kernels, and independent support checks."""
import gzip
import io
import json
import math
import os
import random
import subprocess
import tempfile
import time
from fractions import Fraction
from itertools import product
from pathlib import Path

from common import (ROOT, RESULTS, SIZES_A, STAGES, SIZES_B, NA, cpu, digest, seed_for,
                    subset_seeds, graph_bytes, write_csv)
from graphs import random_tree, encode_tree, oracle, adversary, random_graph
from geometry import upper2, region, dot

def cases(suite):
    if suite=="A":
        ordinary = [("TTSP", n, seed_for("A", n, i), i) for n in SIZES_A for i in range(30)]
        sanity = [("sanity", n, seed_for("sanity", n, i), i) for n in range(2,13) for i in range(10)]
        return ordinary + [("SUBSET-SUM", n, seed, i) for n in STAGES[:6] for i,seed in enumerate(subset_seeds(n))] + sanity
    ordinary = [(f, n, seed_for("B", f, n, i), i) for f,n in product(("Layered","ER","TTSP"),SIZES_B) for i in range(15)]
    return ordinary + [("SUBSET-SUM", n, seed, i) for n in STAGES for i,seed in enumerate(subset_seeds(n))]

def layered(n, rng):
    width=max(2,math.isqrt(n))
    layers=[[0]]+[list(range(i,min(n-1,i+width))) for i in range(1,n-1,width)]+[[n-1]]
    pairs=set()
    for a,b in zip(layers,layers[1:]):
        pairs.update((u,rng.choice(b)) for u in a)
        pairs.update((rng.choice(a),v) for v in b)
        pairs.update((u,v) for u in a for v in b if rng.random()<min(1,2/len(b)))
    return [(u,v,int(rng.random()<.5)) for u,v in sorted(pairs)]

def graph(case):
    family, n, seed, i = case
    rng = random.Random(seed)
    weights = []
    ops = None
    if family in ("TTSP", "sanity", "SUBSET-SUM"):
        if family == "SUBSET-SUM":
            tree, weights, _, _ = adversary(n, seed)
        else:
            tree = random_tree(n,rng)
        ops,v,e = encode_tree(tree)
    elif family == "Layered":
        v,e = n,layered(n,rng)
    else:
        v,e = n,random_graph(n,rng,.5)
    assert all(0<=u<w<v and o in (0,1) for u,w,o in e)
    assert len(set((u,w) for u,w,_ in e))==len(e)
    data = graph_bytes(v,e)
    base = dict(family=family, parameter=n, replicate=i, seed=seed, V=v, E=len(e),
                graph_sha256=digest(data), weights=" ".join(map(str,weights)) if weights else NA,
                cpu=cpu())
    return base,e,ops,data

def run_a(case):
    base,edges,ops,_ = graph(case)
    v = base["V"]
    input_bytes = (f"{v} {len(edges)} {len(ops)}\n"+"".join(f"{u} {w} {o}\n" for u,w,o in edges)
                   +"".join(f"{k} {l} {r}\n" for k,l,r in ops)).encode()
    base["solver_input_sha256"] = digest(input_bytes)
    expected = None
    if base["family"]=="sanity":
        pairs = oracle(v,edges,1).values()
        canonical = upper2([(a,a+b) for a,b in pairs])
        expected = digest("".join(f"{a} {c-a}\n" for a,c in canonical).encode())
    order = [("SP","SP-EnvDP"),("Gap","EnvDP-Exact")]
    if case[-1]%2:
        order.reverse()
    rows=[]
    with tempfile.TemporaryDirectory(dir=ROOT/"tmp") as tmp:
        out = Path(tmp)/"hull"
        for order_id, (flag, method) in enumerate(order):
            proc = subprocess.run([ROOT/"build/sp",flag,out],input=input_bytes, capture_output=True,check=True)
            seconds,rss,peak,gaps,size = proc.stdout.split()
            with out.open("rb") as stream:
                import hashlib
                sha=hashlib.file_digest(stream,"sha256").hexdigest()
            rows.append(dict(**base, method=method, order=order_id+1, status="ok",kernel_ms=float(seconds)*1000,
                             peak_rss_kib=int(rss),hull_width=int(size),sha256=sha,peak_states=int(peak),
                             positive_gaps=int(gaps), oracle_sha256=expected if expected else NA))
    for r in rows:
        r["hull_match"]=int(rows[0]["sha256"]==rows[1]["sha256"])
        r["oracle_match"]=int(r["sha256"]==expected) if expected else NA
    return rows

def continuum(exact, approx):
    # On each approximate normal cone A(q) is linear. For each exact point p,
    # p.q/A(q) is linear-fractional and maximized at an extreme ray; taking
    # the maximum over p suffices. Orthant axes and boundaries are retained.
    rays = sorted({v for p in approx for v in region(p,approx)})
    assert rays
    loss=Fraction(-1)
    for ray in rays:
        e = max(dot(p,ray) for p in exact)
        a = max(dot(p,ray) for p in approx)
        assert 0 <= a <= e
        if e and (e-a)*loss.denominator > e*loss.numerator:
            loss=Fraction(e-a,e)
            witness,exact_support,approx_support=ray,e,a
    assert loss>=0
    return loss,witness,exact_support,approx_support,len(rays)

def run_b(case):
    base,_,_,data = graph(case)
    modes=[("Exact",None),("FPTAS(0.1)","1/10"),("FPTAS(0.05)","1/20")]
    # A balanced six-order cycle counterbalances order for three methods.
    from itertools import permutations
    order=list(permutations(modes))[case[-1]%6]
    hulls={}
    rows=[]
    for idx,(method,eps) in enumerate(order):
        args=["prlimit","--as=2147483648","--",ROOT/"build/env"]+(["approx",eps] if eps else ["exact"])
        start=time.perf_counter()
        row=dict(**base, method=method, epsilon=eps or NA,order=idx+1,status="ok",kernel_ms=NA,
                 wall_ms=NA,peak_states=NA,peak_candidates=NA,sink_width=NA,hull_sha256=NA,
                 partial_peak_lower_bound=NA,exact_error=NA,exact_error_decimal=NA,attaining_ray=NA,
                 exact_support=NA,approx_support=NA,ray_count=NA,within_epsilon=NA,diagnostic=NA)
        try:
            p=subprocess.run(args,input=data,capture_output=True,timeout=30)
            row["wall_ms"]=1000*(time.perf_counter()-start)
            if p.returncode:
                row.update(status="error",diagnostic=f"{p.returncode} {p.stderr.decode()[-350:]}")
            else:
                head,*points=p.stdout.splitlines()
                sec,kept,raw,size=head.split()
                h=tuple(sorted(tuple(map(int,line.split())) for line in points))
                assert len(set(h))==len(h)==int(size)>0
                row.update(kernel_ms=float(sec)*1000,peak_states=int(kept),peak_candidates=int(raw),
                           sink_width=len(h),hull_sha256=digest(hull_bytes(h)))
                hulls[method]=h
        except subprocess.TimeoutExpired as err:
            row.update(status="timeout",wall_ms=1000*(time.perf_counter()-start))
            lines=(err.stderr or b"").splitlines()
            complete=[s.split() for s in lines if len(s.split())==2 and all(w.isdigit() for w in s.split())]
            row["partial_peak_lower_bound"]=max((int(w[0]) for w in complete),default=1)
        rows.append(row)
    for r in rows:
        method=r["method"]
        if method!="Exact" and method in hulls and "Exact" in hulls:
            loss,ray,e,a,count=continuum(hulls["Exact"],hulls[method])
            r.update(exact_error=f"{loss.numerator}/{loss.denominator}",exact_error_decimal=float(loss),
                     attaining_ray=" ".join(map(str,ray)),exact_support=e,approx_support=a,ray_count=count,
                     within_epsilon=int(loss<=Fraction(r["epsilon"])))
    # A single independent gzip member per graph, easily joined without retaining all hulls in RAM.
    batch=io.BytesIO()
    with gzip.GzipFile(fileobj=batch,mode="wb",mtime=0,compresslevel=2) as gz:
        for method,h in hulls.items():
            head=dict(graph_sha256=base["graph_sha256"],method=method,count=len(h))
            gz.write(json.dumps(head,separators=(",",":")).encode()+b"\n")
            gz.write(hull_bytes(h))
    return rows,batch.getvalue()

def hull_bytes(points):
    return ("".join(" ".join(map(str,p))+"\n" for p in points)).encode()

def benchmark(pool,suite):
    grid=cases(suite)
    rows=[]
    if suite=="B":
        with (RESULTS/"v3b_hulls.txt.gz").open("wb") as archive:
            for rr,compressed in pool.imap(run_b,grid,chunksize=1):
                rows.extend(rr)
                archive.write(compressed)
    else:
        for rr in pool.imap(run_a,grid,chunksize=1):
            rows.extend(rr)
    if suite=="A":
        write_csv("v3a_sp_raw.csv",(r for r in rows if r["family"]!="sanity"))
        write_csv("v3a_sp_sanity.csv",(r for r in rows if r["family"]=="sanity"))
    else:
        write_csv("v3b_r2_raw.csv",rows)


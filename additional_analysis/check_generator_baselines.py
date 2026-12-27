"""Check the formulae for the two guarded subset-sum input generators.
Run python3 -B check_generator_baselines.py EXPORT. Regenerates only graphs
and exact counts in memory. No stored running times are regenerated.
"""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
from math import prod
from pathlib import Path
import csv
import gzip
import json
import random
import sys

if not __debug__:
    raise SystemExit("Run with assertions enabled")
root = Path(sys.argv[1])/"auditing_and_multideletion"
one, two = root/"auditing", root/"envdp"
sys.path[:0] = [str(one/"src"), str(two/"src")]
import instances
import graphs
import common

def records(file, family, fields):
    table = defaultdict(dict)
    with file.open(newline="") as f:
        for r in csv.DictReader(f):
            if r["family"]!=family:
                continue
            key = tuple(r[t] for t in fields)
            assert r["method"] not in table[key]
            table[key][r["method"]] = r
    return table

def graph_digest(v, edges):
    data = f"{v} {len(edges)}\n"+"".join(f"{a} {b} {t}\n" for a,b,t in edges)
    return sha256(data.encode("ascii")).hexdigest()

def terms(weights, seed, stages):
    rng = random.Random(seed)
    assert list(weights)==[4*(1<<i)+rng.randrange(3) for i in range(len(weights))]
    S = sum(weights)
    assert S>=60
    M = 48*S**3
    B = M+S//2-S
    Q = 4*M*M*B
    p = [2*B*(2*M*M+2*M*a+a*a) for a in weights]
    q = [6*M*M*a for a in weights]
    assert len(stages)==len(q)
    assert [tuple(g) for g in stages]==[((Q,qi),(pi,0)) for pi,qi in zip(p,q)]
    assert all(Q<pi<2*Q and 0<qi<Q for pi,qi in zip(p,q))
    A = prod(p)
    C = max(A+(A//pi)*Q for pi in p)
    tau = F(3*S,2*B)
    assert tau==F(sum(q),Q) and tau<F(9,10**6)
    assert F(1,1-tau) < F(100001,100000)
    assert F(3*A,2)<C and F(11*A,10*(1-tau))<C
    # h=max(L*x, x+tau). L<=exp(S/M)<=1/(1-S/M)<1+tau.
    u = F(S,M)
    assert F(A,Q**len(p))<=1/(1-u)<1+tau
    bound = tau*u/4
    assert bound<F(126,10**13)
    return A,C,tau,bound,Q,B,p

def enumerate_choices(w, A, Q, B, p):
    # Worst ratios for the single line and two outer lines occur at 1
    # and tau/(A/Q^n - 1) respectively. For each choice compute two
    # integer numerators with a common denominator per comparison.
    n,S=len(w),sum(w)
    qn=Q**n
    den1, den2=A*(2*B), A*S*qn
    top1, top2=0,0
    def visit(i, paths, unselected):
        nonlocal top1,top2
        if i==n:
            top1=max(top1,paths*(2*B+3*unselected))
            top2=max(top2,paths*(S*qn+(A-qn)*unselected))
        else:
            visit(i+1,paths*p[i],unselected)
            visit(i+1,paths*Q,unselected+w[i])
    visit(0,1,0)
    return F(top1,den1)-1,F(top2,den2)-1

def audit_one():
    data = records(one/"results"/"3a_raw.csv","adversarial",("size","seed"))
    bounds, exact1, exact2 = [],[],[]
    count = Counter()
    tests = Counter()
    for (size, seed),d in data.items():
        seed = 721000+int(seed)
        n = int(size)
        weights, target, stages = instances.adversary(n,seed)
        assert target==sum(weights)//2
        v,edges = instances.expanded(stages)
        digest = graph_digest(v,edges)
        assert all((v,len(edges),digest)==(int(r["V"]),int(r["E"]),r["sha256"]) for r in d.values())
        A,_,tau,bound,Q,B,p=terms(weights,seed,stages)
        bounds.append((tau,bound))
        r=d["CycleBound"]
        assert r["status"]=="ok" and int(r["bits_A"])==A.bit_length()
        ok=d["Exact"]["status"]=="ok"
        count[d["Exact"]["status"]]+=1
        if n<=16:
            x,y=enumerate_choices(weights,A,Q,B,p)
            assert 0<=y<=x<=tau and y<=bound
            exact1.append(x)
            exact2.append(y)
            count["choices"]+=2**n
        else:
            assert not ok
        for eps in ("0.1","0.05","0.01"):
            line=d["FPTAS"+eps]
            assert tau<F(eps) and line["status"]=="ok"
            if ok:
                actual=F(line["max_ratio_exact"])-1
                tests[eps,"less" if actual<y else "more" if actual>y else "equal"]+=1
            else:
                assert not line["max_ratio_exact"]
    print("3A reconstructed graphs",len(data),"exact solver status and generated choices",dict(count))
    print("Largest tau and two-line bound",*[format(float(max(x)),'.10g') for x in zip(*bounds)])
    print("Up to 16 stages",len(exact1),"maxima for one and two lines",float(max(exact1)),float(max(exact2)))
    print("Measured excess relative to analytic two-line excess, exact references only",dict(tests))

def audit_two():
    data = records(two/"results"/"v3b_r2_raw.csv","SUBSET-SUM",("graph_sha256",))
    selected, seen = {},set()
    stats = Counter()
    for (digest,),items in data.items():
        r=items["Exact"]
        n,seed=int(r["parameter"]),int(r["seed"])
        assert common.subset_seeds(n)[int(r["replicate"])]==seed
        tree, w, target, stages = graphs.adversary(n,seed)
        assert target==sum(w)//2 and w==list(map(int,r["weights"].split()))
        _,v,edges=graphs.encode_tree(tree)
        assert (v,len(edges),graph_digest(v,edges))==(int(r["V"]),int(r["E"]),digest)
        A,C,tau,*_=terms(w,seed,stages)
        selected[digest]=(A,C,tau)
        stats["exact "+r["status"]]+=1
        for name,line in items.items():
            if name!="Exact":
                tol=F(line["epsilon"])
                assert tau/(1-tau)<tol<=F(1,10) and line["status"]=="ok"
            if r["status"]!="ok":
                assert not line["exact_error"] or line["exact_error"]=="NA"
    widths=Counter()
    with gzip.open(two/"results"/"v3b_hulls.txt.gz","rb") as f:
        for raw in f:
            header = json.loads(raw)
            key,name=header["graph_sha256"],header["method"]
            rows = [next(f) for _ in range(header["count"])]
            if key not in selected:
                continue
            assert (key,name) not in seen
            seen.add((key,name))
            r=data[(key,)][name]
            assert r["status"]=="ok" and int(r["sink_width"])==len(rows)
            assert sha256(b"".join(rows)).hexdigest()==r["hull_sha256"]
            A,C,tau=selected[key]
            points=[tuple(map(int,row.split())) for row in rows]
            assert (A,A,A) in points and (0,0,C) in points
            # The guard-free stage can also produce smaller pure final coordinates.
            assert all(0<=a<=b<=c and (a==b==0 and c<=C or c*(tau.denominator-tau.numerator)<=A*tau.denominator)
                       for a,b,c in points)
            stats[name+" checked"]+=1
            widths[name,len(rows)]+=1
    assert seen=={(g,k) for (g,),q in data.items() for k,r in q.items() if r["status"]=="ok"}
    print("R2 reconstructed graphs",len(selected),"largest tau",float(max(x[2] for x in selected.values())))
    print("R2",dict(stats))
    for name in sorted({x for x,w in widths}):
        obs=[w for key,w in widths if key==name]
        print(name,"stored sizes",min(obs),max(obs))

if __name__=="__main__":
    audit_two()
    audit_one()

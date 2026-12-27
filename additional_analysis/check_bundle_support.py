"""Exact support check for bounded-arity serial corridors.
Run python3 -B check_bundle_support.py EXPORT. See check_corridors.py for
reconstruction of the consecutive arms and check_rankings.py for polytope tests.
"""
from collections import Counter
from fractions import Fraction
from itertools import accumulate, product
from pathlib import Path
import csv, gzip, json, sys
from check_corridors import bundles, digest, models
from check_rankings import maximum

if not __debug__:
    raise SystemExit("Run with assertions enabled")


def multiply(x,y):
    return tuple(sum(x[k]*y[j-k] for k in range(j+1)) for j in range(len(x)))


def candidates(groups, marks, r):
    # A local empty word is dominant if a silent path exists.
    product=(1,)+(0,)*r
    optional=Counter()
    for group in groups:
        counts=Counter(sum(i in marks for i in arm) for arm in group)
        g=tuple(counts[j] for j in range(r+1))
        if g[0]:
            product=multiply(product,g)
        elif any(g):
            optional[g]+=1
    pool={product}
    for g,n in optional.items():
        for _ in range(min(r,n)):
            pool=pool.union(multiply(p,g) for p in pool)
    return sorted(tuple(accumulate(p)) for p in pool if any(p))


def verify_three_arm_bound():
    # At radius two a factor with no constant term has type (p,q).
    # When the same type occurs twice, later copies cannot create a new
    # nonzero polynomial. Check the support of all optional factors,
    # excluding 1 and before multiplication by the common product.
    types=[(p,q) for p in range(4) for q in range(4-p) if p+q]
    histogram=Counter()
    for profile in product(range(3),repeat=len(types)):
        terms=[v for n,v in zip(profile,types) for _ in range(n)]
        choices=set(terms)
        choices.update((0,p*u) for j,(p,q) in enumerate(terms) for u,_ in terms[:j] if p*u)
        winners=0
        # The score is p*x+q for x>=1. A line strictly best on an
        # interval is necessary. Ties and the limiting slope are covered
        # by the lines winning on the neighbouring intervals.
        for p,q in choices:
            if any(p==a and b>q for a,b in choices):
                continue
            lo=max([1]+[Fraction(b-q,p-a) for a,b in choices if p>a])
            hi=min([Fraction(q-b,a-p) for a,b in choices if p<a],default=None)
            winners+=hi is None or hi>lo
        assert winners<=2, profile
        histogram[winners]+=1
    print("Profiles of optional radius-two factors, by required nonconstant choices",dict(histogram))


def main():
    verify_three_arm_bound()
    road=Path(sys.argv[1])/"corridor_case_study"
    with (road/"instances.csv").open() as f:
        refs={x["id"]:x for x in csv.DictReader(f) if x["family"]=="G2"}
    totals=Counter()
    sizes=Counter()
    cases={}
    cache={}
    for case in models.cases():
        if case[0]!="G2":
            continue
        x=refs[models.case_key(case)]
        n,marked,*_=models.generate(case)
        arcs=tuple((u,v) for u,v,m in marked)
        marks={i for i,(_,_,m) in enumerate(marked) if m}
        assert digest(n,arcs,marks)==x["graph_sha256"]
        if arcs not in cache:
            cache[arcs]=bundles(n,arcs)
        groups=cache[arcs]
        assert all(1<=len(g)<=3 for g in groups)
        with gzip.open(road/"results"/(x["id"]+".json.gz"),"rt") as f:
            data=json.load(f)["hulls"]
        for r in (1,2):
            exact=([ (a,a+b) for a,b in data["Exact1"] ] if r==1
                    else [tuple(v) for v in data["Exact2"]])
            rebuilt=candidates(groups,marks,r)
            assert maximum(rebuilt,exact)==maximum(exact,rebuilt)==1, case
            totals[r]+=1
            sizes[(r,len(rebuilt),len(exact))]+=1
        if case[-1]!="bernoulli":
            cases.setdefault(case[:4],{})[case[-1]]=(marks,groups)
    print("All-direction support agreement by radius",dict(totals))
    assert len(refs)==totals[1]==totals[2] and len(cases)==360
    for r in (1,2):
        print("radius",r,"max distinct candidates",max(n for j,n,_ in sizes if j==r),
              "max stored vectors",max(m for j,_,m in sizes if j==r))
    controls=Counter()
    for pair in cases.values():
        p,groups=pair["path-priority"]
        q,groups2=pair["uniform-budget"]
        assert groups==groups2 and len(p)==len(q)
        if len(p)<2*sum(len(g)-1 for g in groups):
            continue
        has3=any(len(g)==3 for g in groups)
        tail={i for g in groups if len(g)==1 for i in g[0]}
        if not has3:
            assert tail<=p and (p-tail)<=(q-tail)
            assert p==q or tail-q
        for label,marks in (("uniform",q),("priority",p)):
            failures=0
            for group in groups:
                if sum(sum(i in marks for i in arm)<2 for arm in group)>1:
                    failures+=1
            assert failures
            if label=="priority" and has3:
                assert not any(i in marks for g in groups if len(g)==3 for arm in g for i in arm)
        controls[("triple" if has3 else "double", "same" if p==q else "different",
                  "tail" if tail else "no tail")]+=1
    print("Feasible trials by bundle type, identical masks and presence of forced edges")
    for key,val in sorted(controls.items()):
        print(key,val)


if __name__=="__main__":
    main()

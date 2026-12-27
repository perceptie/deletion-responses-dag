"""Untimed cross-check of the layout comparisons and decision margins.
Run with python3 -B check_rankings.py ROOT, where ROOT is a clean export
of the data and code revision named in Supplement F. Uses the standard library.
No files in that tree are changed. Exact rational arithmetic throughout.
"""
import csv
import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path
from statistics import median

if not __debug__:
    raise SystemExit("Run with assertions enabled")
ROOT = Path(sys.argv[1]).resolve()
ROAD = ROOT / "corridor_case_study"
sys.path.insert(0, str(ROAD))
import models

def rows(path):
    with path.open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f)

def key(row):
    return row["family"], int(row["V"]), F(row["eta"]), int(row["rep"])

def dot(a,b):
    return sum(i*j for i,j in zip(a,b))

def det(m):
    if len(m) == 2:
        (a,b),(c,d) = m
        return a*d - b*c
    (a,b,c),(d,e,f),(g,h,i) = m
    return a*(e*i-f*h) - b*(d*i-f*g) + c*(d*h-e*g)

def support(X, direction):
    return max(dot(p, direction) for p in X)

def maximum(P, Q):
    # Maximize each p.d over the bounded polytope Qd <= 1, d >= 0.
    # Enumerate its vertices by independent tight rows, using Cramer's rule.
    n = len(Q[0])
    rows = [(q,1) for q in Q] + [(tuple(-int(i==j) for j in range(n)),0)
                                for i in range(n)]
    result = F(0)
    for active in combinations(rows, n):
        m, b = zip(*active)
        scale = det(m)
        if not scale:
            continue
        w = tuple(det([tuple(rhs if j == k else x for j,x in enumerate(row))
                       for row,rhs in active]) for k in range(n))
        if scale < 0:
            w, scale = tuple(-x for x in w), -scale
        if min(w) < 0 or support(Q, w)>scale:
            continue
        result = max(result, F(support(P,w), scale))
    assert result > 0
    return result

def load():
    kept = defaultdict(dict)
    counts = Counter()
    fingerprints = {(x["id"],x["method"]):x["hull_sha256"]
                    for x in rows(ROAD/"runs.csv") if x["status"]=="ok"}
    for row in rows(ROAD/"instances.csv"):
        with gzip.open(ROAD/"results"/(row["id"]+".json.gz"), "rt") as f:
            doc = json.load(f)
        assert doc["instance"]["graph_sha256"] == row["graph_sha256"]
        h = doc["hulls"]
        for r in (1,2):
            exact = sorted(h["Exact"+str(r)])
            for k in ("05","10"):
                name = "F%d_%s" % (r,k)
                approx = sorted(h[name])
                raw = "".join(" ".join(map(str, x))+"\n" for x in approx).encode()
                assert hashlib.sha256(raw).hexdigest() == fingerprints[row["id"],name]
                assert approx == exact
                counts[name] += 1
        if row["placement"]!="bernoulli":
            assert row["placement"] not in kept[key(row)]
            kept[key(row)][row["placement"]] = (
                [(x,x+y) for x,y in h["Exact1"]], list(map(tuple,h["Exact2"])))
    assert len(kept)==720 and sum(counts.values())==17280
    print("Matching stored vector lists at each tolerance",dict(counts))
    return kept

def minimax_choice(low,high):
    # Only the two given layouts can be chosen, both before and after S.
    # Compare max(1,U) with max(1,1/L). Keep equal factors as a tie.
    a,b=max(1,high),max(1,1/low)
    return "priority" if a<b else "uniform" if b<a else "tie"

def compare():
    data = load()
    pairs = {key(row):row for row in rows(ROOT/"analysis"/"pairs.csv")}
    tally = {r:Counter(strict_initial_order_reversed=0) for r in (1,2)}
    growth = []
    choices, switches, understated = Counter(), [], []
    assert minimax_choice(F(3,4),F(4,3)) == "tie"
    seen = set()
    for row in rows(ROOT/"analysis"/"continuations.csv"):
        c, r = key(row), int(row["r"])
        assert (c,r) not in seen
        seen.add((c,r))
        count = tally[r]
        P,Q = (data[c][s][r-1] for s in ("path-priority","uniform-budget"))
        lo,hi = 1/maximum(Q,P), maximum(P,Q)
        assert (lo,hi)==(F(row["lower"]),F(row["upper"]))
        for side,x in (("lower",lo),("upper",hi)):
            v = list(map(int,row[side+"_ray"].split()))
            assert len(v)==r+1 and min(v)>=0 and any(v)
            assert F(support(P,v),support(Q,v))==x
        coords = [F(max(a),max(b)) for a,b in zip(zip(*P),zip(*Q))]
        p, q = (list(map(max,zip(*x))) for x in (P,Q))
        def profile(p,q):
            return sum(F(u-v,w) for u,v,w in zip(p,[0]+p,q))
        def one(p,q):
            t = min(F(1), F(q[-1],q[-2])-1)
            return (p[-1]+t*p[-2])/q[-1]
        left, right = 1/profile(q,p), profile(p,q)
        assert (left,right)==(F(row["profile_lower"]),F(row["profile_upper"]))
        assert left<=lo<=hi<=right
        # Include both the lost and retained external label at each record.
        A,B = ([v for w in K for v in ((w[-1],w[-2]),(0,w[-1]))] for K in (P,Q))
        smin, smax = 1/maximum(B,A),maximum(A,B)
        assert smin==F(row["single_lower"]) and smax==F(row["single_upper"])
        bound = one(p,q)
        assert (1/one(q,p),bound)==(F(row["single_profile_lower"]),F(row["single_profile_upper"]))
        assert lo<=smin<=smax<=hi and 1/one(q,p)<=smin and smax<=bound
        def test(a,b):
            return F(support(A,(a,b)),support(B,(a,b)))
        assert test(1,0)==coords[-1] and test(1,1)==F(row["fixed_fork"])
        for side,x in (("single_lower_ab",smin),("single_upper_ab",smax)):
            a,b = map(int,row[side].split())
            assert min(a,b)>=0 and a+b>0 and test(a,b)==x
        # Compare each of the six relations without using the labels in the CSV.
        def sign(x):
            return (x>1)-(x<1)
        same = (sign(lo),sign(hi))==(sign(min(coords)),sign(max(coords)))
        count["same_relation_as_coordinate_tests"] += same
        both = lo<1<hi
        strict = hi<1 or lo>1
        ahead = max(coords)<1 or min(coords)>1
        if ahead:
            count["strict_initial_order"] += 1
            if both:
                count["strict_initial_order_reversed"] += 1
        count["pairs"] += 1
        count["crossing"] += both
        count["one_sided"] += strict
        count["profile_certificate"] += F(row["profile_lower"])>1 or F(row["profile_upper"])<1
        if strict and left<=1<=right:
            count["uncertified_strict"] += 1
            count["outer_interval_crosses"] += left<1<right
        count["one_sensor"] += F(row["single_lower"])<1<F(row["single_upper"])
        count["fixed_fork"] += (F(row["fixed_fork"])-1)*(coords[-1]-1)<0
        for eps in (F(1,10),F(1,20)):
            factor = 1+eps
            # The archived approximate and exact lists were checked equal above.
            # Only the one-sided approximation guarantee enters the following tests.
            count["certified_crossing_"+str(eps)] += lo*factor<1<hi/factor
            count["certified_one_sided_"+str(eps)] += hi*factor<1 or lo/factor>1
        if r==2:
            weighted = F(support(P,(1,1,1)),support(Q,(1,1,1)))
            observed = [F(int(pairs[c][a+"_priority"]),int(pairs[c][a+"_uniform"]))
                        for a in ("A","one","two","weighted")]
            assert coords+[weighted]==observed
            pick=minimax_choice(lo,hi)
            restricted = minimax_choice(smin, smax)
            # Compare the choices and the achieved guarantees separately.
            # These sample checks concern this fixed collection of paired trials.
            l, u = min(coords), max(coords)
            assert lo <= l <= u <= hi
            assert pick == minimax_choice(l, u), (c, "choice differs")
            count["same_two_option_choice_as_three_tests"] += 1
            for left, right, decision in ((lo, hi, pick), (smin, smax, restricted)):
                relation = sign(left * right)
                assert decision == {-1:"priority", 0:"tie", 1:"uniform"}[relation]
            assert (pick == "tie") == (lo == hi == 1), (c, "unexpected tie")
            estimate = max(1, min(u, 1/l))
            risk = max(1, min(hi, 1/lo))
            assert estimate <= risk and max(1, min(smax, 1/smin)) <= risk
            if estimate < risk:
                assert both
                understated.append((*c, pick, estimate, risk))
            # Match on the full trial key. Marginal choice counts alone cannot
            # distinguish a change in one direction from changes in both.
            choices[both, pick, restricted] += 1
            if pick != restricted:
                switches.append((*c, pick, restricted))
            if both:
                count["two_option_all_"+pick]+=1
                count["two_option_one_"+restricted]+=1
            miss = min(coords)>lo or max(coords)<hi
            if miss:
                growth.append(max(min(coords)/lo,hi/max(coords)))
                count["miss_"+("L" if min(coords)>lo else "")+("U" if max(coords)<hi else "")] += 1
            count["coordinate_miss"] += miss
            count["both_and_miss"] += both and miss
            count["four_query_miss"] += min(observed)>lo or max(observed)<hi
            count["weighted_flip"] += (weighted-1)*(coords[2]-1)<0
            if both:
                assert coords[0]>1>coords[2]
                count["priority_better_at_one"] += coords[1]<1
                if bound<=1:
                    count["one_sensor_excluded_by_bound"]+=1
                elif test(1,1)>1:
                    count["one_sensor_proved_by_fork"]+=1
                else:
                    count["one_sensor_remaining"]+=1
                    if smax>1:
                        count["one_sensor_remaining_yes"]+=1
                        if c==("G1",132,F(0),11):
                            # Traces empty, g, gh. The last two share edge g.
                            # Received words in order: empty, g, gh, h.
                            rays=((1,1,1),(0,1,1),(0,0,1),(0,1,0))
                            scores=tuple(tuple(support(K,d) for d in rays) for K in (P,Q))
                            assert scores==((474,395,237,158),(413,403,332,105))
                            # A suffix with <=2 paths contributes at most two
                            # counts to any record. Q can also keep any one
                            # whole suffix trace, scoring at least H_2(Q).
                            assert all(support(P,d)<=max(support(Q,d),q[-1])
                                       for d in product(range(3),repeat=3) if 0<sum(d)<=2)
                            print("Two monitored edges on three suffix paths",scores)
                        witnesses=[(n-b,b) for n in range(1,8) for b in range(n+1) if test(n-b,b)>1]
                        print("Missed by the fork", c, test(1,0), test(1,1), test(3,4),
                              "witnesses up to seven paths",witnesses,
                              "upper",smax,"at",row["single_upper_ab"])
    assert len(seen)==1440
    print("Two-loss expansion (affected only)",len(growth),median(growth),max(growth),
          "over 10 percent",sum(v>F(11,10) for v in growth))
    print(json.dumps(tally,indent=2,sort_keys=True))
    assert sum(choices.values()) == tally[2]["pairs"]
    assert len(switches) == sum(n for (_,x,y),n in choices.items() if x != y)
    # Regression checks against the independently counted sample results.
    ties = sum(n for (_,x,_y),n in choices.items() if x=="tie")
    assert ties == 105 and len(understated) == 5
    assert len(switches) == choices[True,"uniform","priority"] == 23
    print("Three tests understated the chosen worst factor:",len(understated))
    print("Family, vertices, eta, replicate, choice, estimate, exact")
    for trial in sorted(understated):
        print(*trial)
    print("Two-loss choices: both orders possible without a cap, unrestricted pick, at most one new sensor, pairs")
    for (both, first, second), n in sorted(choices.items()):
        print(both, first, second, n)
    print("Changed choices: family, vertices, eta, replicate, unrestricted, at most one new sensor")
    for trial in sorted(switches):
        print(*trial)

def small_graph():
    edges = ("01","02","04","12","13","14","23","34")
    def paths(node):
        if node=="4":
            yield ()
        for e in edges:
            if e[0]==node:
                for tail in paths(e[1]):
                    yield (e,)+tail
    walks = list(paths("0"))
    loads = {e:sum(e in path for path in walks) for e in edges}
    top = sorted(edges,key=loads.get,reverse=True)
    assert loads[top[2]]>loads[top[3]]
    def envelope(layout):
        scores = defaultdict(lambda:[0]*3)
        for path in walks:
            w = tuple(e for e in path if e in layout)
            for j in range(3):
                for record in combinations(w,len(w)-j if len(w)>=j else len(w)+1):
                    for r in range(j,3):
                        scores[record][r]+=1
        vectors = set(map(tuple,scores.values()))
        return sorted(v for v in vectors if not any(v!=u and all(x<=y for x,y in zip(v,u)) for u in vectors))
    def values(points):
        return tuple(map(max,zip(*points)))+(max(map(sum,points)),)
    P = envelope(top[:3])
    print("Five-vertex graph",len(walks),"paths, loads",loads,"priority",top[:3],P,values(P))
    tally = Counter()
    for q in combinations(edges,3):
        Q = envelope(q)
        lo,hi = 1/maximum(Q,P),maximum(P,Q)
        tally["layouts"]+=1
        tally["strict_at_three_allowances"]+=all(a<b for a,b in zip(values(P)[:3],values(Q)[:3]))
        tally["changes_order"]+=lo<1<hi
        if q in (("01","04","34"),("01","02","34")):
            print(q,Q,values(Q),"interval",lo,hi)
    print("Complete three-edge selection",dict(tally))

def six_vertices():
    # A choice between two layouts can depend on a direction that the
    # three allowance tests and their equal-weight mixture do not test.
    edges="01 02 03 12 14 23 25 34 45".split()
    paths=[]
    def visit(word,last):
        if last=="5":
            paths.append(word)
        for arc in edges:
            if arc[0]==last:visit(word+[arc],arc[1])
    visit([],"0")
    assert len(paths)==6
    def profile(marks):
        counts=defaultdict(lambda:[0,0,0])
        for word in paths:
            trace=tuple(e for e in word if e in marks)
            for loss in range(min(2,len(trace))+1):
                for w in combinations(trace,len(trace)-loss):
                    for j in range(loss,3):counts[w][j]+=1
        pts=set(map(tuple,counts.values()))
        return sorted(v for v in pts if not any(u!=v and all(i>=j for i,j in zip(u,v)) for u in pts))
    layouts=["01 12 34 45","02 12 23 45","01 12 25 34"]
    X,Y,Z=[profile(w.split()) for w in layouts]
    def tests(pts):return tuple(map(max,zip(*pts)))+(max(map(sum,pts)),)
    print("Six vertices. Layouts and cumulative counts",list(zip(layouts,[X,Y,Z])))
    assert tests(Y)==tests(Z)==(2,4,4,8) and tests(X)==(2,3,5,7)
    for alt in (Y,Z):
        low,high=1/maximum(alt,X),maximum(X,alt)
        a,b=max(1,high),max(1,1/low)
        assert low==F(3,4) and high==(F(5,4) if alt==Y else F(11,8))
        four = [F(i,j) for i,j in zip(tests(X), tests(alt))]
        # Here 'priority' and 'uniform' denote the first and second options.
        assert minimax_choice(low,high) == ("priority" if alt==Y else "uniform")
        assert minimax_choice(min(four),max(four)) == "priority"
        print("Two-option interval and worst factors",low,high,a,b)
    assert (support(X,(1,0,2)),support(Z,(1,0,2)))==(11,8)

def example():
    # Recreate the specified graph. Do not read the saved solver hull.
    for layout in ("path-priority","uniform-budget"):
        case = ("G2",0,15,10,40,layout)
        n,edges,*_ = models.generate(case)
        raw = f"{n} {len(edges)}\n"+"".join(f"{a} {b} {v}\n" for a,b,v in edges)
        expected = next(x for x in rows(ROAD/"instances.csv") if
                        key(x)==("G2",64,F(3,20),10) and x["placement"]==layout)
        assert hashlib.sha256(raw.encode()).hexdigest()==expected["graph_sha256"]
        adj = defaultdict(list)
        for i,(a,b,s) in enumerate(edges):
            adj[a].append((b,(i,) if s else ()))
        stack = [(0,())]
        paths = Counter()
        while stack:
            u, word = stack.pop()
            if u==n-1:
                paths[word] += 1
            else:
                stack.extend((v,word+lab) for v,lab in adj[u])
        layers = defaultdict(lambda:[0]*3)
        for word, count in paths.items():
            for j in range(3):
                for lost in combinations(word,j):
                    layers[tuple(e for e in word if e not in lost)][j] += count
        X = {(a,a+b,a+b+c) for a,b,c in layers.values()}
        undominated = sorted(v for v in X if not any(v!=w and all(s<=t for s,t in zip(v,w)) for w in X))
        scores = [support(undominated,d) for d in ((1,0,0),(0,1,0),(0,0,1),(1,1,1),(2,0,1))]
        print(layout, "V E sensors paths traces", n, len(edges), sum(s for a,b,s in edges),
              sum(paths.values()), len(paths), "vectors", undominated, "scores", scores)
        # A silent path and two paths with disjoint pairs of labels.
        # Any retained suffix label identifies its arm. The other terms cannot exceed H2.
        assert scores[-1] >= scores[2]
    print("Finished.")
if __name__=="__main__":
    compare()
    small_graph()
    six_vertices()
    example()

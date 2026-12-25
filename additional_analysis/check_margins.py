"""Read-only audit of margins for the initially leading layout, at radius two.
Run python3 -B check_margins.py EXPORT. See check_rankings.py for the input
locations, the exact polytope calculation and the model definitions. No timing.
"""
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import combinations
from statistics import median
from hashlib import sha256

from check_rankings import ROAD, ROOT, key, load, maximum, models, rows, support


def sides(p,q):
    # On a face d_j=0 keep only the other two coordinates. The polytope
    # used in maximum then gives the exact ratio across that entire edge.
    def projects(points,j):
        return sorted({tuple(x[:j])+tuple(x[j+1:]) for x in points})
    return tuple(maximum(projects(p,j),projects(q,j)) for j in range(3))

def verify_grid(rep):
    # Independently enumerate paths and all deletions, using no saved hull.
    points = []
    lengths = []
    for policy in ("path-priority", "uniform-budget"):
        n, edges, *_ = models.generate(("G1", 0, 0, rep, 40, policy))
        raw = f"{n} {len(edges)}\n"+"".join(f"{a} {b} {v}\n" for a,b,v in edges)
        case, = [x for x in rows(ROAD/"instances.csv") if
                 key(x)==("G1",64,F(0),rep) and x["placement"]==policy]
        assert sha256(raw.encode()).hexdigest() == case["graph_sha256"]
        graph = defaultdict(list)
        for j,(a,b,on) in enumerate(edges):
            graph[a].append((b, (j,) if on else ()))
        pending = [(0,())]
        counts = defaultdict(lambda:[0,0,0])
        lengths.append(0)
        while pending:
            u, w = pending.pop()
            if u != n-1:
                pending.extend((v, w+e) for v,e in graph[u])
                continue
            lengths[-1] += 1
            for j in range(3):
                for lost in combinations(w,j):
                    counts[tuple(x for x in w if x not in lost)][j] += 1
        V = {(a,a+b,a+b+c) for a,b,c in counts.values()}
        front = sorted(x for x in V if not any(y!=x and all(u<=v for u,v in zip(x,y)) for y in V))
        points.append(front)
        print(policy, n, len(edges), sum(on for a,b,on in edges), lengths[-1], front)
    p,q = points
    if rep==18:
        direction=(108,54,31)
        W=F(support(p,(1,1,1)),support(q,(1,1,1)))
        a,b=support(p,direction),support(q,direction)
        caps=sides(p,q)
        print('rep',rep,'zero coordinate 0,1,2',*caps,'W2',W,'interior',direction,a,b,F(a,b))
        assert max(*caps,W)<F(a,b)==maximum(p,q)
        return
    directions = [(1,0,0),(0,1,0),(0,0,1),(1,1,1),(7,4,0)]
    ratios = [F(support(p,d),support(q,d)) for d in directions]
    # Seven two-label and four one-label arms, all labels private. A nonempty
    # suffix record fixes its arm, so can never add more than H2.
    assert all(support(v,directions[-1]) >= support(v,directions[2]) for v in points)
    print("grid ratios", list(map(str, ratios)), "U", maximum(p,q))
    assert max(ratios[:4]) < ratios[4] == maximum(p,q)


def grid_budget():
    # Count two required straight-edge incidences per rectangular cell,
    # plus two if it contains a direct bypass. An edge borders at most
    # two cells. Compare the resulting bound with the stored masks.
    master={r["id"]:r for r in rows(ROAD/"instances.csv") if r["family"]=="G1"}
    tested={}
    for case in models.cases():
        f,i,eta,rep,_,mode=case
        if f!="G1" or mode=="bernoulli":
            continue
        n, edges, *_=models.generate(case)
        w,l=models.GRIDS[i]
        assert n==w*l
        data=f"{n} {len(edges)}\n"+"".join(f"{u} {v} {on}\n" for u,v,on in edges)
        source=master[models.case_key(case)]
        assert sha256(data.encode()).hexdigest()==source["graph_sha256"]
        arcs={(u,v) for u,v,_ in edges}
        cells=[w*y+x for x in range(w-1) for y in range(l-1)]
        side=Counter(e for a in cells for e in ((a,a+1),(a,a+w),(a+1,a+w+1),(a+w,a+w+1)))
        assert max(side.values())<=2 and side.keys()<=arcs
        diagonals=arcs-side.keys()
        assert diagonals<={(a,a+w+1) for a in cells}
        c=len(cells)+len(diagonals)
        assert c==len(edges)-n+1
        price=sum(e[2] for e in edges)
        assert price==int(source["observed"])==(40*len(edges)+50)//100
        assert c>price and int(source["x1"])>1
        assert tested.setdefault((i,eta,rep),c-price)==c-price
    print("G1 equal-budget trials and range of c minus budget",len(tested),min(tested.values()),max(tested.values()))


def margins():
    all_points = load()
    table = {key(r):r for r in rows(ROOT/"analysis"/"continuations.csv") if int(r["r"])==2}
    assert table.keys() == all_points.keys()
    counts = defaultdict(Counter)
    differences = []
    missed_four = []
    margins = []
    identifiers = {(key(r),r["placement"]):r["graph_sha256"]
                   for r in rows(ROAD/"instances.csv")
                   if r["placement"] in ("path-priority","uniform-budget")}
    distinct = {}
    compare=[Counter() for _ in range(5)]
    for case, group in sorted(all_points.items()):
        p, q = (group[layout][1] for layout in ("path-priority", "uniform-budget"))
        scalar = [F(max(x),max(y)) for x,y in zip(zip(*p),zip(*q))]
        pair = tuple(identifiers[case,rule] for rule in ("path-priority","uniform-budget"))
        lo,hi = (F(table[case][k]) for k in ("lower","upper"))
        weighted = F(support(p,(1,1,1)),support(q,(1,1,1)))
        data = (tuple(scalar), weighted, lo,hi)
        assert distinct.setdefault(pair,data)==data
        edge_hi, edge_lo = max(sides(p,q)),1/max(sides(q,p))
        if case==("G2",64,F(3,10),5):
            # A suffix with four internally disjoint paths carrying 0,1,2,2
            # private labels tests (2,1,1) at the empty external record.
            direction=(2,1,1)
            a,b=support(p,direction),support(q,direction)
            assert all(support(v,direction)>=support(v,(0,0,1)) for v in (p,q))
            assert min(weighted,edge_lo)>8>F(a,b)==lo
            print('Four-arm suffix example',case,'P',p,'Q',q,
                  'sides',edge_lo,'W2',weighted,'interior',a,b,lo)
        # Use the same strict leaders (all three tests) for every comparison.
        extremes = scalar[::2]
        tests=[(min(extremes),max(extremes)),
               (min(scalar),max(scalar)),(min(*scalar,weighted),max(*scalar,weighted)),
               (edge_lo,edge_hi),(min(edge_lo,weighted),max(edge_hi,weighted))]
        for stats,(lower,upper) in zip(compare,tests):
            assert lo<=lower<=upper<=hi
            stats['pairs']+=1
            stats['missed']+=lo<lower or upper<hi
            if max(scalar)<1 or min(scalar)>1:
                x,y=(upper,hi) if max(scalar)<1 else (1/lower,1/lo)
                stats['strict']+=1
                stats['overstated']+=x<y
                stats['threefold']+=x<=F(1,3)<y
                if x<y and stats is compare[-1]:
                    print('remaining interior example',case,'factor with sides and W2',1/x,
                          'exact factor',1/y)
        if max(scalar)<1:
            label = "priority"
        elif min(scalar)>1:
            label = "uniform"
            p,q = q,p
        else:
            continue
        d = counts[label]
        d["pairs"] += 1
        P, Q = [list(map(max,zip(*V))) for V in (p,q)]
        c = [F(x,y) for x,y in zip(P,Q)]
        W = F(support(p,(1,1,1)),support(q,(1,1,1)))
        L, U = 1/maximum(q,p), maximum(p,q)
        row = table[case]
        saved = tuple(F(row[k]) for k in ("lower","upper"))
        assert saved == ((L,U) if label=="priority" else (1/U,1/L))
        assert L<=min(c)<=max(c)<=U and L<=W<=U
        R = sum(F(x-y,z) for x,y,z in zip(P,[0]+P,Q))
        assert U<=R
        d["strict_reversal"] += U>1
        d["either_endpoint"] += L<min(c) or U>max(c)
        m, m4 = max(c), max(c+[W])
        if m <= F(1,3) < U:
            # Read the witness in P/Q orientation and verify it with the
            # better layout in the numerator. Here p,q were swapped if needed.
            side = "upper" if label == "priority" else "lower"
            ray = tuple(map(int, row[side+"_ray"].split()))
            assert min(ray) >= 0 and any(ray)
            assert F(support(p,ray),support(q,ray)) == U
            print("threefold exception", case, "leader", label,
                  "minimum separate factor", 1/m, "with W2", 1/m4,
                  "guarantee", 1/U, "witness", ray)
        if U>m:
            d["three_below_U"] += 1
            differences.append(U/m)
            if U>m4:
                d["four_below_U"] += 1
                missed_four.append(U/m4)
        margins.append((m,m4,U,R))
    summary = Counter()
    for ratios,weight,lo,hi in distinct.values():
        summary["distinct"] += 1
        summary["both"] += lo<1<hi
        summary["missed"] += min(ratios)>lo or max(ratios)<hi
        summary["missed with W2"] += min(*ratios,weight)>lo or max(*ratios,weight)<hi
        if max(ratios)<1 or min(ratios)>1:
            summary["strict"] += 1
            x,y = (max(ratios),hi) if max(ratios)<1 else (1/min(ratios),1/lo)
            summary["missed winner"] += x<y
            summary["threefold exceptions"] += x<=F(1,3)<y
    print("Counting each ordered pair of marked graphs once",dict(summary))
    print("winner-first", dict(counts))
    for desc,stats in zip(('A and H2 only','axes','axes plus W2','sides','sides plus W2'),compare):
        print(desc,dict(stats))
    for name, ds in (("three",differences),("four",missed_four)):
        print(name, len(ds), "median factor", median(ds), "max", max(ds),
              "above 1.10", sum(x>F(11,10) for x in ds))
    print("Illustrative cutoffs only. Counts with maximum ratio at or below cutoff.")
    print("cutoff, three queries, plus W2, exact, profile certificate")
    for h in (F(1,3), F(2,3)):
        print(h, *[sum(x<=h for x in col) for col in zip(*margins)])


if __name__=="__main__":
    verify_grid(4)
    verify_grid(18)
    grid_budget()
    margins()

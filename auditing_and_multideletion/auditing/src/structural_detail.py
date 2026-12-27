"""Check stronger consequences of the positive-H structural converse independently."""
import itertools
import json
import random
import csv
from collections import Counter
from pathlib import Path
from first_round import path_oracle
from cores import shape,e_checks
from instances import embedded


ROOT=Path(__file__).resolve().parents[1]


def main():
    hist=Counter(); bad=[];descriptions=[]
    small=[]
    for n in range(2,6):
        pairs=list(itertools.combinations(range(n),2))
        for code in itertools.product(range(3),repeat=len(pairs)):
            es=[(u,v,int(t==2)) for (u,v),t in zip(pairs,code) if t]
            oracle=path_oracle(n,es)
            if not oracle: continue
            topo=shape(n,es)
            paths,a,b=oracle
            z=max((c for w,c in b.items() if w not in a),default=0)
            h=max(b[w] for w in a);unit=max(a.values())==1
            affine=unit and h>=1 and z<=h+1
            from exact import hull
            env=hull((a[w],b[w]) for w in a.keys()|b.keys())
            small.append([n,"".join(map(str,code)),len(es),len(paths),max(a.values()),z,h if unit else "",
                          len(env),int(affine),sum(1 for w in a if b[w]==h) if affine else 0,
                          int(bool(topo and topo[1]))])
            if not topo or not topo[1]: continue
            bridges,h=topo;a,b=oracle[1:]
            z=max((count for w,count in b.items() if w not in a),default=0)
            hist[f"H={h},bridge={bool(bridges)},Z={z}"]+=1
            # Check closure of the exact language under removal of any single chord.
            for w in a:
                for i in range(len(w)):
                    if w[i] not in bridges and w[:i]+w[i+1:] not in a:
                        bad.append({"n":n,"edges":es,"w":w,"deleted":w[i]})
            if z!=int(bool(bridges)):
                bad.append({"n":n,"edges":es,"Z":z,"bridges":bridges})
    with (ROOT/"results/suite1_small_cases.csv").open("w",newline="") as fp:
        csvrows=csv.writer(fp);csvrows.writerow(["V","ternary_encoding","E","physical_paths","A","Z","B1","exact_width","affine_positive","optimal_affine_witnesses","spine_shape_positive"])
        csvrows.writerows(small)
    for seed in range(500):
        rng=random.Random(442100+seed)
        target_n=rng.randint(8,30)
        n=target_n-1
        h=rng.randint(2,min(15,n*n//4-2))
        _,es=embedded(n,h,True,rng.uniform(.1,.5),442100+seed)
        # Insert a compulsory bridge before or after the old graph.
        if rng.getrandbits(1): es=[(0,1,1)]+[(u+1,v+1,o) for u,v,o in es]
        else: es=es+[(n-1,n,1)]
        oracle=path_oracle(target_n,es)
        failed=[key for key,ok in e_checks(target_n,es,oracle) if not ok]
        if failed:bad.append({"seed":seed,"edges":es,"failed":failed})
        a,b=oracle[1:];hh=max(b[w] for w in a)
        witnesses=[w for w in a if b[w]==hh]
        descriptions.append({"seed":seed,"V":target_n,"H":hh,"witness_lengths":[len(w) for w in witnesses],
                             "failed":failed})
    data={"small_shape_histogram":hist,"extra_random_bridged":descriptions,"failures":bad}
    (ROOT/"results/structural_detail.json").write_text(json.dumps(data,indent=2)+"\n")


if __name__=="__main__":main()

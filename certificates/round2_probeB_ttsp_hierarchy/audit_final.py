"""Final audit cross-checking the saved tables and selected physical certificates."""
import csv,json,math,subprocess
from pathlib import Path
from collections import Counter
from fractions import Fraction
from capacity import combine,hull
from certify import seriespar
from reference_compiler import Graph
from block import exact_response
from packing import ttsp
from grammar import digit_dp
def tsv(name):
    with open(name) as f:return list(csv.DictReader(f,delimiter="\t"))
def real_nonempty():
    F=[[{},{}] for _ in range(15)]
    for obs,s in [(False,((1,0),frozenset())),(True,((0,1),frozenset([(1,0)])))]:
        G=Graph();G.edge(0,1,obs);F[3][1][s]=G
    for b in range(4,15):
        for serial in (True,False):
            for i in range(3,b):
                j=b+(1 if serial else 2)-i
                if not i<=j<b:continue
                for f in (0,1):
                    for g in (0,1):
                        if f*g and not serial:continue
                        dest=F[b][0 if serial else f|g]
                        for l,G in F[i][f].items():
                            for r,H in F[j][g].items():
                                key=combine(l,r,serial)
                                if key not in dest:dest[key]=seriespar(G,H,serial)
        for flag in F[b]:
            for (empty,words),G in flag.items():
                line=(1,4);h=hull((empty,*words))
                if line in words and line in h and empty!=line:
                    assert exact_response(G)==h and ttsp(G)
                    return dict(B=b,V=G.n,edges=G.edges,empty=empty,hull=h)
    raise AssertionError("nonempty positive ray missing")
def main():
    exact=tsv("dense_audit.tsv");orig=tsv("empty.tsv");d=tsv("dense.tsv")
    assert [(r["B"],r["empty"]) for r in exact]==[(r["B"],r["empty"]) for r in d]
    assert all(orig[i]["empty"]==r["empty"] for i,r in enumerate(d[:len(orig)]))
    rays=tsv("hull.tsv");single=tsv("single_piece_offsets.tsv")
    grammar=json.loads(Path("grammar.json").read_text())
    _,cc,_=digit_dp(16)
    old=json.loads(Path("probe2_digit_reference.json").read_text())["rows"]
    comparisons={r["radix"]:sum(old_cost!=cc[u,v] for u,row in enumerate(r["costs"]) for v,old_cost in enumerate(row)) for r in old}
    assert all(r["word"]==r["empty_active"] for r in rays)
    assert not any(r["a"]=="0" and r["b"]!="0" for r in single)
    half=[r for r in rays if int(r["B"]) in [18,24,25,26,27,28,32,36,39]]
    result=[]
    for r in half:
        B=int(r["B"]);n=int(d[B-3]["empty"]);a=int(r["aff"]);w=int(r["word"])
        result.append(dict(B=B,n=n,aff=a,word=w,ratios=[math.log2(k)/B for k in [n,a,w]]))
    ds=json.loads(Path("distributed.json").read_text())
    assert ds["special"]["rate"]>.42216875
    special=ds["special"]["hist"]
    assert sum(special.values())==625
    bz=json.loads(Path("bounded_verify.json").read_text())
    assert any(r["width"]<=8 and float(r["rate"])>.42216875 for r in bz)
    F=json.loads(Path("families.json").read_text());assert sum(len(x["rows"]) for x in F)==560
    topo=json.loads(Path("topology.json").read_text());E={tuple(sorted((u,v))) for u,v,_ in topo["first_nonplanar"]["edges"]}
    A=[{4},{5},{7}];B=[{6},{0,1},{2,3}]
    assert all(any(tuple(sorted((u,v))) in E for u in a for v in b) for a in A for b in B)
    assert (0,1) in E and (2,3) in E
    ex=real_nonempty();assert ex["B"]==14
    raw=tsv("ray_minimum.tsv")
    assert min(int(r["budget"]) for r in raw if r["class"]=="aff" and (r["a"],r["b"])==("1","4"))==15
    t=Path("timings.json")
    metadata=json.loads(t.read_text()) if t.exists() else {}
    out=dict(hull_max=int(rays[-1]["B"]),dense_max=int(d[-1]["B"]),empty_max_pairs=int(d[-1]["empty"]),finite=result,positive_nonempty=ex,block_configs=560,observed_family_graphs=9,independent_overlap_through=min(len(orig),len(d))+2,environment=dict(host=subprocess.check_output(["hostname"],text=True).strip(),python=subprocess.check_output(["python3","-V"],text=True).strip(),compiler=subprocess.check_output(["g++","--version"],text=True).splitlines()[0]),timings=metadata)
    out["probe2_clean_offset_differences"]=comparisons
    Path("audit_final.json").write_text(json.dumps(out))
if __name__=="__main__":main()

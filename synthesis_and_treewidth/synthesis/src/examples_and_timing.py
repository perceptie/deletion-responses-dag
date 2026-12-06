"""Export small inspectable graphs and summarize serial CPU times within each job."""
import csv
import json
import statistics as st
from collections import defaultdict
from pathlib import Path
from compiler import MODES,compile_graph
from report import table
from verify import inspect,oracle_depth,verify

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"results"


def main():
    examples=[]
    for terms in (((4,0),),((1,3),),((2,3),(4,0)),((3,3),(4,1))):
        for mode in MODES:
            g,metrics=compile_graph(terms,mode)
            verify(g,terms,metrics,mode.endswith("MinDepth"),mode.startswith(("TTSP","Naive")))
            hull,depth,words,_=inspect(g)
            examples.append(dict(mode=mode,terms=terms,d_star=oracle_depth(terms),metrics=metrics,
                                 source=0,sink=1,unobserved_label=0,edges=g.edges,
                                 active_hull=hull,actual_queries=[dict(word=w,a=a,b=b)
                                                                for w,(a,b) in sorted(words.items())]))
    (OUT/"graph_examples.json").write_text(json.dumps(examples,separators=(",",":"))+"\n")
    groups=defaultdict(list)
    paired_costs=defaultdict(dict)
    verified=0
    for r in csv.DictReader((OUT/"graphs.csv").open()):
        verified+=int(r["verified"] or 0)
        if r["mode"] in ("DAG-Shared-Radix","DAG-Shared-Group","DAG-Shared-Best"):
            paired_costs[r["id"]][r["mode"]]=int(r["B"])
        if not r["id"].startswith("2B/") or r["mode"]=="Naive-Piecewise":
            continue
        _,family,m,_,_=r["id"].split("/")
        groups[family,int(m),r["mode"]].append(r)
    best_checks=0
    for values in paired_costs.values():
        if "DAG-Shared-Best" in values:
            assert values["DAG-Shared-Best"]==min(values["DAG-Shared-Radix"],values["DAG-Shared-Group"])
            best_checks+=1
    summaries=[]
    for (family,m,mode),rows in sorted(groups.items()):
        stats={field:st.median(int(r[field]) for r in rows) for field in ("V","E","B","O","depth")}
        times={field:st.median(float(r[field]) for r in rows) for field in ("cpu_ms","wall_ms")}
        summaries.append(dict(family=family,m=m,mode=mode,n=len(rows),**stats,**times))
    with (OUT/"growing_width_resources.csv").open("w") as f:
        writer=csv.DictWriter(f,fieldnames=summaries[0])
        writer.writeheader()
        writer.writerows(summaries)
    print("exported", len(examples), "checked graph examples and", len(summaries), "resource/timing summaries")


if __name__ == "__main__":
    main()

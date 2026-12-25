"""Complement all-word enumeration with literal physical DFS on a reduced TTSP."""
import json
import subprocess
from pathlib import Path
from instances import expanded,reduction
from exact import trace_oracle

ROOT=Path(__file__).resolve().parents[1]
stages,threshold=reduction([2],1)
n,e=expanded(stages);graph=ROOT/"build/literal_one_stage.txt"
graph.write_text(f"{n} {len(e)}\n"+"".join(f"{u} {v} {b}\n" for u,v,b in e))
out=ROOT/"build/literal_one_stage.hull"
p=subprocess.run([ROOT/"build/solver",graph,"BruteForce","0",out],capture_output=True,text=True,check=True)
h=tuple(tuple(map(int,l.split())) for l in out.read_text().splitlines())
a=sum(sum(pair) for pair in stages[0])
rec={"items":[2],"target":1,"x":[1,1],"V":n,"E":len(e),"enumerated_physical_paths":a,
     "literal_hull":h,"threshold":threshold,"literal_beta_f":max(p+q for p,q in h),
     "passes":h==trace_oracle(n,e) and max(p+q for p,q in h)<=threshold,"kernel_stdout":p.stdout.strip()}
(ROOT/"results/literal_reduction.json").write_text(json.dumps(rec,indent=2)+"\n")

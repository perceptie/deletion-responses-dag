"""Exhaust the 729 labelled forward encodings on four vertices."""
import json
from itertools import combinations, product
from pathlib import Path
from graphs import legal, oracle
from rigidity import canonical, ttsp

pairs = list(combinations(range(4), 2))
hits = {}
tested = 0
for mask in product(range(3), repeat=6):
    edges = [(a,b,k-1) for (a,b),k in zip(pairs,mask) if k]
    if not legal(4, edges) or len(edges) > 5:
        continue
    tested += 1
    domain = oracle(4,edges)
    h=max((z for a,b,z in domain.values() if a==b==0),default=0)
    if h==3 and max(a for a,b,z in domain.values())==1:
        hits[canonical(4,edges)] = edges
assert len(hits)==1
edges = next(iter(hits.values()))
assert len(edges)==5 and not ttsp(4,edges)
Path("wheatstone.json").write_text(json.dumps(dict(encodings=729,eligible=tested,classes=len(hits),edges=edges))+"\n")


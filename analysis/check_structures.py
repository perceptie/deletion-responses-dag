#!/usr/bin/env python3
"""Check one-gap cores, the short-width encoding and the TTSP path recurrence.

This uses the original generator and round-trip test for the code length. For
the graph check it enumerates paths and deletions directly on all the ordered
small graphs in Table S1. No output besides the printed summary is produced.
"""
from collections import Counter, defaultdict
import csv
from itertools import combinations, zip_longest
import json
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parents[1]
CODEC = ROOT/"certificates"/"probe2_tw_capacity"
CASES = ROOT/"auditing_and_multideletion"/"auditing"/"results"/"suite1_small_cases.csv"


def checked_zip(*sequences, strict=False):
    if not strict:
        return zip(*sequences)
    sentinel = object()
    def gen():
        for t in zip_longest(*sequences,fillvalue=sentinel):
            if any(x is sentinel for x in t):
                raise ValueError("unequal lengths")
            yield t
    return gen()


def encodings():
    sys.path.insert(0,str(CODEC))
    import codec
    if sys.version_info < (3,10):
        codec.zip = checked_zip
    import capacity
    ttsp = json.loads((CODEC/"capacity.json").read_text())["ttsp_path_exact"]
    assert len(ttsp) == 101
    assert capacity.tt_paths(100) == ttsp
    assert all(max(ttsp[b])**11 <= 5**(b-1) for b in range(3,101))
    print("TTSP path recurrence checked through budget", len(ttsp)-1)
    saved = json.loads((CODEC/"codec.json").read_text())
    rng = Random(saved["seed"])
    # The old JSON records a coarser bound. Check the one in Lemma 1 exactly.
    assert len(saved["rows"]) == 1000
    for sample in saved["rows"]:
        k = sample["k"]
        graph,td = codec.generate(k,rng,sample["case"])
        bits = codec.check(graph,td)
        n = graph[0]
        e = len(graph[1])
        assert (n,e,bits)==tuple(sample[t] for t in ("V","E","bits"))
        budget = n+e
        assert 2**bits <= (64*(k+2))**budget
    print("Code lengths and round trips:",len(saved["rows"]))


def graph_paths(edges, t, u=0):
    if u==t:
        yield ()
    for arc in edges:
        if arc[0]==u:
            for tail in graph_paths(edges,t,arc[1]):
                yield (arc,)+tail


def vertices(edges):
    return {v for e in edges for v in e}


def check_one_gap(w, matches, marked):
    """Split compatible paths at adjacent retained labels, keeping silent bridges."""
    left,right = set(),set()
    tails,heads,cross = set(),set(),set()
    for path,missing in matches:
        j = path.index(missing)
        lo = max((i+1 for i in range(j) if path[i] in marked),default=0)
        hi = next((i for i in range(j+1,len(path)) if path[i] in marked),len(path))
        left.add(path[:lo])
        right.add(path[hi:])
        tails.update(path[lo:j])
        heads.update(path[j+1:hi])
        cross.add(missing)
    assert len(left)==len(right)==1 and len(cross)==len(matches)
    before,after = left.pop(),right.pop()
    assert tuple(e for e in before+after if e in marked)==w
    assert len({v for _,v in tails})==len(tails)
    assert len({u for u,_ in heads})==len(heads)
    a = vertices(tails) | {u for u,_ in cross}
    b = vertices(heads) | {v for _,v in cross}
    assert a.isdisjoint(b)
    assert len(a)==len(tails)+1 and len(b)==len(heads)+1
    assert (tails | heads).isdisjoint(marked)
    core = tails | heads | cross | set(before+after)
    assert len(core)==len(vertices(core))+len(cross)-2
    return core, any(e not in marked for e in before+after)


def cores():
    stats = Counter()
    examples = []
    with CASES.open(newline="") as f:
        for row in csv.DictReader(f):
            stats["graphs"]+=1
            n = int(row["V"])
            symbols = row["ternary_encoding"]
            assert len(symbols)==n*(n-1)//2
            edges = {e:c for e,c in zip(combinations(range(n),2),symbols) if c!="0"}
            marked = {e for e,c in edges.items() if c=="2"}
            paths = list(graph_paths(edges,n-1))
            assert len(paths)==int(row["physical_paths"]) and len(edges)==int(row["E"])
            exact = Counter()
            loss = defaultdict(list)
            for path in paths:
                w = tuple(e for e in path if e in marked)
                exact[w]+=1
                for j,e in enumerate(w):
                    loss[w[:j]+w[j+1:]].append((path,e))
            assert max(exact.values())==int(row["A"])
            if max(exact.values())!=1:
                continue
            stats["unit"]+=1
            b1 = max(len(loss[w]) for w in exact)
            z = max((len(l) for w,l in loss.items() if not exact[w]),default=0)
            assert (b1,z)==(int(row["B1"]),int(row["Z"])),row
            if z<=1 or b1!=0:
                continue
            stats["one_gap"]+=1
            winners = [w for w,l in loss.items() if not exact[w] and len(l)==z]
            assert winners
            equality = len(edges)==n+z-2
            if equality:
                stats["equality"]+=1
                assert len(winners)==1
            for w in winners:
                core,silent = check_one_gap(w,loss[w],marked)
                assert (core==set(edges))==equality
                if equality and silent:
                    examples.append(symbols)
            if z==n*n//4:
                assert equality and winners==[()]
    print("One-gap check:",dict(stats))
    print("Equality cases with silent edges outside the missing gap:",sorted(examples))
    assert stats==Counter(graphs=19910,unit=11293,one_gap=2453,equality=339)
    assert len(examples)==4 and "1000200221" in examples


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions.")
    cores()
    encodings()

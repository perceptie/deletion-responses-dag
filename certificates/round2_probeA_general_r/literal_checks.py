"""Independent literal-word checks of the unit r=3 DP and r=2 graph substitution."""
import json
import random
from collections import Counter
from itertools import accumulate
from functools import reduce
from pathlib import Path
from graphs import context, oracle, random_graph, serial, parallel, counter, encode_tree
from geometry import brute_hull

ROOT = Path(__file__).parent


def hull(values):
    points = set(tuple(accumulate(a)) for a in values)
    skyline = [p for p in points if not any(p != q and all(x <= y for x, y in zip(p, q)) for q in points)]
    return brute_hull(skyline)


def signatures(g):
    words = oracle(*g, 2)
    return hull(words.values()), tuple(words.get((), (0, 0, 0))), hull(p for w, p in words.items() if w)


def arms(lengths):
    # Private two-or-more-edge arms also support parallel all-silent alternatives.
    e = []
    next_id = 1
    for m in lengths:
        verts = [0] + list(range(next_id, next_id + max(1, m - 1))) + [-1]
        next_id += len(verts) - 2
        e.extend((a, b, int(i < m)) for i, (a, b) in enumerate(zip(verts, verts[1:])))
    return next_id + 1, [(a, next_id if b == -1 else b, o) for a, b, o in e]


def contexts():
    ambients=[]
    seen=set()
    j=0
    while len(ambients)<500:
        seed=350000+j
        rng=random.Random(seed)
        n=4+j%6
        e=random_graph(n,rng,rng.uniform(.15,.85))
        slot=rng.randrange(len(e))
        signature=(n,tuple(e),slot)
        if signature not in seen:
            seen.add(signature)
            ambients.append(dict(seed=seed,n=n,edges=e,slot=slot))
        j+=1
    rows = []
    for i in range(5):
        g = arms([0] * (2 + i))
        h = arms([0] * (2 + i) + [3 + i])
        if i % 2:
            triple=reduce(serial,[1,1,1,counter(3)])
            alternatives=([serial(1,1)]*5 if i==1 else
                          [serial(0,0)]+[serial(1,0)]*4+[serial(1,1)]*2)
            base=reduce(parallel,[triple]+alternatives)
            g=encode_tree(base)[1:]
            h=encode_tree(parallel(base,reduce(serial,[1,1,1,1])))[1:]
        sg, sh = signatures(g), signatures(h)
        assert sg[:2] == sh[:2] and g[0] != h[0]
        failures = []
        for a in ambients:
            n,env,slot=a['n'],a['edges'],a['slot']
            if hull(oracle(*context(n, env, slot, g), 2).values()) != hull(oracle(*context(n, env, slot, h), 2).values()):
                failures.append(a['seed'])
        rows.append(dict(graphs=[g, h], signatures=[sg, sh], runs=500, failures=failures))
    # Common dominating nonempty private word with many silent path realizations.
    def masked(length):
        edges = [(0, 1, 1), (1, 2, 1), (2, 3, 1), (3, 4, 0), (3, 5, 0), (3, 6, 0),
                 (4, 10, 0), (5, 10, 0), (6, 10, 0)]
        edges.extend((a, b, int(i < length)) for i, (a, b) in enumerate([(0, 7), (7, 8), (8, 9), (9, 10)]))
        return 11, edges
    separators = []
    env = arms([0] * 6)
    # Substitute at an edge of one silent arm; five silent bypasses remain.
    for j in range(3):
        g, h = masked(3), masked(j)
        sg, sh = signatures(g), signatures(h)
        assert sg[0] == sh[0] and [k for k in range(3) if sg[1][k] != sh[1][k]] == [j]
        outputs = [signatures(context(*env, 0, t))[0] for t in (g, h)]
        assert outputs[0] != outputs[1]
        separators.append(dict(coordinate=j, graphs=[g,h], original=[sg,sh], ambient=env, slot=0, hulls=outputs))
    return dict(context_seed_start=350000,attempted_seeds=ambients[-1]['seed']-350000+1,
                ambients=ambients,cases=rows,separators=separators)


def unit_dp(n, edges):
    adj = [[] for _ in range(n)]
    retained = [[] for _ in range(n)]
    for u, v, marked in edges:
        adj[u].append((v, marked))
        if marked:
            retained[v].append(u)
    gaps = [[] for _ in range(n)]
    for u in {0} | {v for a, v, o in edges if o}:
        counts = [[0,0,0,0] for _ in range(n)]
        counts[u][0] = 1
        for v in range(u, n):
            val = counts[v]
            if not any(val):
                continue
            assert val[0] <= 1
            gaps[v].append((u, tuple(val)))
            for w, mark in adj[v]:
                for i in range(4 - mark):
                    counts[w][i + mark] += val[i]
    left, right = [{} for _ in range(n)], [{} for _ in range(n)]
    left[0][(1,0,0)] = 0
    def insert(store, a, b, c, d):
        if a or b or c or d:
            store[a,b,c] = max(d, store.get((a,b,c), -1))
    for v in range(n):
        for u in retained[v]:
            for k, d in right[u].items():
                insert(left[v], *k, d)
        for u, (x,y,z,t) in gaps[v]:
            for (a,b,c), d in left[u].items():
                insert(right[v], a*x, a*y+b*x, a*z+b*y+c*x, a*t+b*z+c*y+d*x)
    peak = max(map(len, left+right))
    return right[-1], peak


def units():
    rows, bad = [], []
    for i in range(500):
        seed = 410000+i
        rng = random.Random(seed)
        n = 4 + i % 7
        while True:
            e = random_graph(n, rng, rng.uniform(.45, .95))
            words = oracle(n, e, 3)
            if max(v[0] for v in words.values()) == 1:
                break
        truth = {}
        for a,b,c,d in words.values():
            truth[a,b,c] = max(truth.get((a,b,c), -1), d)
        computed, peak = unit_dp(n,e)
        if truth != computed:
            bad.append(dict(seed=seed, edges=e, truth=list(truth.items()), computed=list(computed.items())))
        rows.append(dict(seed=seed,V=n,E=len(e),paths=sum(p[0] for p in words.values()),words=len(words),peak=peak,sink=len(computed)))
    return dict(rows=rows, failures=bad,peak=max(x['peak'] for x in rows))


if __name__ == '__main__':
    for name, fn in [('unit', units), ('contexts', contexts)]:
        (ROOT / (name + '.json')).write_text(json.dumps(fn(), indent=2)+'\n')

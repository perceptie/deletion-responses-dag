"""Deterministic simple forward DAGs. Edge triples are (tail, head, observed)."""
import heapq
import itertools
import random


def topological(n, edges):
    adj = [[] for _ in range(n)]
    deg = [0] * n
    for u, v, _ in edges:
        adj[u].append(v)
        deg[v] += 1
    q = [i for i in range(n) if not deg[i]]
    heapq.heapify(q)
    order = []
    while q:
        u = heapq.heappop(q)
        order.append(u)
        for v in adj[u]:
            deg[v] -= 1
            if not deg[v]:
                heapq.heappush(q, v)
    assert len(order) == n
    rank = {v: i for i, v in enumerate(order)}
    return n, sorted((rank[u], rank[v], int(o)) for u, v, o in edges)


def graph(family, n, param, obs, seed):
    rng = random.Random(seed)
    if family == "ttsp":
        es = [(0, 1)]
        for k in range(2, n):
            i = rng.randrange(len(es))
            u, v = es[i]
            if rng.randrange(2):
                es[i] = es[-1]
                es.pop()
            es.extend([(u, k), (k, v)])
        return topological(n, [(u, v, rng.random() < obs) for u, v in es])
    if family == "layer":
        w = int(param)
        layers = [[0]] + [list(range(i, min(i+w, n-1))) for i in range(1, n-1, w)] + [[n-1]]
        es = set()
        for left, right in zip(layers, layers[1:]):
            es.update((u, rng.choice(right)) for u in left)
            es.update((rng.choice(left), v) for v in right)
            es.update((u, v) for u in left for v in right if rng.random() < 0.35)
    elif family == "er":
        # A conditioned forward Bernoulli DAG: repair isolated incoming/outgoing sides.
        p = min(1., float(param)/(n-1))
        es = set()
        from math import log1p
        for u in range(n-1):
            v = u + 1
            while v < n:
                if p < 1:
                    v += int(log1p(-rng.random())/log1p(-p))
                if v < n:
                    es.add((u, v))
                v += 1
        tails = {u for u,v in es}
        heads = {v for u,v in es}
        for v in range(1,n):
            if v not in heads:
                u = rng.randrange(v)
                es.add((u,v))
                tails.add(u)
        for u in range(n-1):
            if u not in tails:
                es.add((u,rng.randrange(u+1,n)))
    else:
        raise ValueError(family)
    return n, sorted((u,v,int(rng.random()<obs)) for u,v in sorted(es))


def fixed_degree_er(n,d,obs,seed):
    """Fixed-size forward ER with legality-preserving, symmetric edge-swap proposals."""
    rng=random.Random(seed)
    target=round(n*d/2)
    edges=[(i,i+1) for i in range(n-1)]
    present=set(edges)
    def pair():
        a=rng.randrange(n);b=rng.randrange(n-1)
        if b>=a:b+=1
        return (a,b) if a<b else (b,a)
    while len(edges)<target:
        e=pair()
        if e not in present:edges.append(e);present.add(e)
    indeg=[0]*n;outdeg=[0]*n
    for a,b in edges:indeg[b]+=1;outdeg[a]+=1
    for _ in range(12*target):
        i=rng.randrange(target);u,v=edges[i];a,b=pair()
        if (a,b) in present:continue
        if (a!=u and outdeg[u]==1) or (b!=v and indeg[v]==1):continue
        indeg[v]-=1;outdeg[u]-=1;indeg[b]+=1;outdeg[a]+=1
        present.remove((u,v));present.add((a,b));edges[i]=(a,b)
    return n,[(u,v,int(rng.random()<obs)) for u,v in sorted(edges)]


def reduction(items, target, x=(1,1)):
    alpha, beta = x
    total = sum(items)
    assert 0 < target < total
    m = 16*alpha*total**3
    b = m+target-total
    q = 2*m*m*beta*b
    stages = [((q,2*m*m*alpha*a),(beta*b*(2*m*m+2*m*a+a*a),0)) for a in items]
    threshold = alpha*q**len(items)*(2*m*m+2*m*target+target**2)*(16*m*m-1)//(32*m**3*b)
    return stages, threshold


def expanded(stages):
    e = []
    nxt = itertools.count(1)
    def node():
        return next(nxt)
    def add(u,v,o=0):
        e.append((u,v,o))
    def mult(start,end,count):
        # Each binary digit doubles the previous count using two forward arms,
        # then a fresh direct source edge adds the bit when it is one.
        old = node()
        add(start,old)
        for bit in bin(count)[3:]:
            middle, new = node(), node()
            add(old,middle)
            add(middle,new)
            add(old,new)
            if bit == "1":
                add(start,new)
            old = new
        add(old,end)
    start = 0
    for stage in stages:
        end = node()
        for p,q in stage:
            u,v = node(),node()
            add(start,u,1)
            mult(u,v,p)
            if q:
                h = node()
                mult(u,h,q)
                add(h,v,1)
            add(v,end,1)
        start = end
    return topological(next(nxt),e)


def adversary(n, seed):
    rng = random.Random(seed)
    # Superincreasing perturbed powers provide distinct closely spaced subset sums.
    items = [(1 << i)*4 + rng.randrange(3) for i in range(n)]
    target = sum(items)//2
    stages,_ = reduction(items,target,(3,2))
    return items,target,stages


def serial(k, optional):
    return 2*k+1, [(u,v,o) for i in range(k) for u,v,o in
                    [(2*i,2*i+2,int(not optional)),(2*i,2*i+1,1),(2*i+1,2*i+2,0)]]


def embedded(n, h, affine, fraction, seed):
    """A chordal spine or a compulsory cut, plus a guarded disjoint ambient network."""
    r = random.Random(seed)
    if n < 13:
        # Use a small two-level repair gadget achieving up to floor(n^2/4) chords.
        left = max(2, n//2)
        right = n-left
        e = [(0,i,0) for i in range(1,left)] + [(j,n-1,0) for j in range(left,n-1)]
        candidate = [(i,j) for i in range(left) for j in range(left,n)]
        if affine:
            e.append((0,n-1,0))
            candidate.remove((0,n-1))
        r.shuffle(candidate)
        # Cover leaves first to make the graph legal.
        cover = {(i,left+(i-1)%right) for i in range(1,left)}
        cover |= {(1+(j-left)%(left-1),j) for j in range(left,n-1)}
        h = min(len(candidate),max(h,len(cover)))
        extra = list(cover) + [x for x in candidate if x not in cover][:h-len(cover)]
        return n, sorted(e+[(u,v,1) for u,v in extra])
    # Keep physical core small enough to leave vertices for the ambient component.
    left = max(2,int(h**0.5))
    right = max(2,(h+1+left-1)//left)
    core = left+right
    e = [(0,i,0) for i in range(1,left)] + [(j,n-1,0) for j in range(left,core-1)]
    right_ids = list(range(left,core-1))+[n-1]
    if affine:
        e.append((0,n-1,0))
    candidates = [(i,j) for i in range(left) for j in right_ids if not (affine and (i,j)==(0,n-1))]
    required = {(1+(j%(left-1)),v) for j,v in enumerate(right_ids[:-1])}
    required |= {(u,right_ids[(u-1)%len(right_ids)]) for u in range(1,left)}
    r.shuffle(candidates)
    chords = sorted(required) + [a for a in candidates if a not in required][:h-len(required)]
    e.extend((u,v,1) for u,v in chords)
    free = list(range(core-1,n-1))
    if len(free)==1:
        e.extend([(0,free[0],1),(free[0],n-1,1)])
    if len(free)>=2:
        # Degree-one subdivisions on one guarded edge allow every requested
        # excess, including low fractions on large n.
        base = n+h-(1 if affine else 2)
        want = max(1,round(base*fraction/(1-fraction)))
        a = min(len(free)//2,max(1,int(want**0.5)))
        b = min(len(free)-a,max(1,(want+a-1)//a))
        ls,rs,sub = free[:a],free[a:a+b],free[a+b:]
        e.extend((i,n-1,1) for i in rs)
        e.extend((0,i,1) for i in ls[1:])
        chain = [0]+sub+[ls[0]]
        e.extend((u,v,int(i==0)) for i,(u,v) in enumerate(zip(chain,chain[1:])))
        edges = {(i,rs[k%b]) for k,i in enumerate(ls)} | {(ls[k%a],j) for k,j in enumerate(rs)}
        missing = [(i,j) for i in ls for j in rs if (i,j) not in edges]
        r.shuffle(missing)
        edges.update(missing[:max(0,want-len(edges))])
        e.extend((i,j,1) for i,j in edges)
    return topological(n,e)

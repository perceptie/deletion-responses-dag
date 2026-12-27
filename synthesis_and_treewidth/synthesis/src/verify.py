"""Independent graph-only verifier. No graph constructor or cost formula import."""
from collections import Counter, deque
from fractions import Fraction


def active_hull(pairs):
    best = {}
    for slope, intercept in pairs:
        best[slope] = max(intercept,best.get(slope,-1))
    lines, starts = [], []
    for a,b in sorted(best.items()):
        while lines:
            c,d = lines[-1]
            x = Fraction(d-b,a-c)
            if len(lines) == 1 or x > starts[-1]:
                break
            lines.pop()
            starts.pop()
        starts.append(x if lines else None)
        lines.append((a,b))
    return tuple(line for i,line in enumerate(lines)
                 if i+1 == len(lines) or starts[i+1] > 1)


def oracle_depth(terms):
    positive = [(a,b) for a,b in terms if b]
    if not positive:
        return 0
    if len(positive) == 1 and (len(terms) == 1 or positive[0][1] >= max(a for a,b in terms)):
        return 1
    return 2 + int(sum(a for a,b in positive) > max(a+b for a,b in terms))


def inspect(g):
    adj, indegree = [[] for _ in range(g.n)], [0]*g.n
    labels, pairs = set(), set()
    for u,v,label in g.edges:
        assert 0 <= u < g.n and 0 <= v < g.n and u != v and (u,v) not in pairs
        pairs.add((u,v))
        if label:
            assert label not in labels
            labels.add(label)
        adj[u].append((v,label))
        indegree[v] += 1
    # In a finite DAG unique source and unique sink imply every vertex is on
    # an s--t path. Concatenating a prefix, the edge and a suffix covers edges.
    assert [u for u in range(g.n) if not indegree[u]] == [0]
    assert [u for u in range(g.n) if not adj[u]] == [1]
    queue, order = deque([0]), []
    while queue:
        u = queue.popleft()
        order.append(u)
        for v,_ in adj[u]:
            indegree[v] -= 1
            if not indegree[v]:
                queue.append(v)
    assert len(order) == g.n
    # Count suffix traces in reverse order so large shared counters store
    # only one empty suffix, independent of their number of upstream labels.
    full = [None]*g.n
    full[1] = {():1}
    for u in reversed(order[:-1]):
        tally = Counter()
        for v,label in adj[u]:
            for word,n in full[v].items():
                tally[((label,)+word) if label else word] += n
        full[u] = tally
    full = full[0]
    deletion = Counter()
    for word,n in full.items():
        for i in range(len(word)):
            deletion[word[:i]+word[i+1:]] += n
    records = {w:(full.get(w,0),deletion[w]) for w in full.keys() | deletion.keys()}
    return active_hull(records.values()), max(map(len,full)), records, len(labels)


def is_ttsp(g):
    # Ignore labels for recognition. Series-reduce vertices with unique
    # predecessor and successor; set adjacency parallel-reduces each new arc.
    succ,pred = [set() for _ in range(g.n)],[set() for _ in range(g.n)]
    for u,v,_ in g.edges:
        succ[u].add(v)
        pred[v].add(u)
    todo = deque(range(2,g.n))
    remaining = g.n
    while todo:
        x = todo.popleft()
        if len(pred[x]) != 1 or len(succ[x]) != 1:
            continue
        u,v = pred[x].pop(),succ[x].pop()
        succ[u].remove(x)
        pred[v].remove(x)
        succ[u].add(v)
        pred[v].add(u)
        remaining -= 1
        if u > 1:
            todo.append(u)
        if v > 1:
            todo.append(v)
    return remaining == 2 and succ[0] == {1}


def verify(g, target, metrics, minimum, ttsp=False):
    if ttsp:
        assert is_ttsp(g)
    hull, depth, words, observed = inspect(g)
    assert hull == tuple(target) == active_hull(target)
    assert depth == metrics["depth"] and observed == metrics["O"]
    assert depth <= 3 and (not minimum or depth == oracle_depth(target))
    assert (g.n,len(g.edges)) == (metrics["V"],metrics["E"])
    return len(words),words.get((),(0,0))

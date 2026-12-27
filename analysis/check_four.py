#!/usr/bin/env python3
"""Complete the four-deletion full-trace bound at cycle rank seven.

See Supplement D. A putative family of at least 37 insertion sets projects
to n incidence columns on m=n-6 vertices. Its positive circulation admits
a balancing completion to eleven columns. Enumerate every such completion,
remove the extra columns and count balanced four-subsets of distinct positions.
Pure Python 3.9+, no data files.
"""
from collections import Counter, defaultdict
from itertools import combinations, permutations


def column(i, j):
    # A sum of four columns has each coefficient in [-4,4].
    return 10**i - 10**j


def completions(m):
    # Incidence ignores the location of a self-loop. List other simple
    # directed cycles once up to rotation by starting at the smallest vertex.
    cycles = [(0,)]
    for size in range(2, m + 1):
        for path in permutations(range(m), size):
            if path[0] == min(path):
                nxt = path[1:] + path[:1]
                cycles.append(tuple(column(i, j) for i, j in zip(path, nxt)))

    def extend(cols, first):
        if len(cols) == 11:
            yield tuple(sorted(cols))
            return
        for j in range(first, len(cycles)):
            if len(cols) + len(cycles[j]) > 11:
                break
            yield from extend(cols + cycles[j], j)

    return set(extend((), 0))


def spans(cols, ends, m):
    # Every used nonloop edge occurs in at least one circulation.
    edges = [ends[c] for c in cols if c]
    if len({u for u, v in edges}) < m or len({v for u, v in edges}) < m:
        return False
    reached = {0}
    while True:
        previous = len(reached)
        for u, v in edges:
            if u in reached or v in reached:
                reached.update((u, v))
        if len(reached) == previous:
            return len(reached) == m


def maximum(n):
    m = n - 6
    ends = {column(i, j): (i, j) for i, j in permutations(range(m), 2)}
    full = completions(m)
    sub = {x for cols in full for x in combinations(cols, n)}
    best = total = 0
    fours = tuple(combinations(range(n), 4))
    for x in sub:
        if not spans(x, ends, m):
            continue
        total += 1
        # Repeated incidence columns correspond to distinct labelled edges.
        count = sum(x[i] + x[j] + x[k] + x[l] == 0 for i, j, k, l in fours)
        best = max(best, count)
    print(n, m, len(full), len(sub), total, best)
    return total, best


def witness():
    # Four bundles in series. Mark the first edge on each two-edge arm.
    graph = defaultdict(list)
    vertex = 1
    entry = 0
    for width in (3, 3, 2, 2):
        exit_vertex = vertex + width
        for v in range(vertex, exit_vertex):
            graph[entry].append((v, (v,)))
            graph[v].append((exit_vertex, ()))
        entry = exit_vertex
        vertex = exit_vertex + 1
    graph[0].append((entry, ()))  # silent bypass

    def traces(u):
        if u == entry:
            yield ()
            return
        for v, label in graph[u]:
            for tail in traces(v):
                yield label + tail

    paths = list(traces(0))
    edges = sum(map(len, graph.values()))
    assert (vertex, edges, edges-vertex+1) == (15, 21, 7)
    assert len(set(paths)) == len(paths)
    # A path of length j in the trace alphabet contributes to a_j(empty).
    layers = Counter(map(len, paths))
    assert [layers[j] for j in range(4)] == [1, 0, 0, 0]
    return layers[4]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions.")
    print("edges vertices completions submultisets filtered balanced_four_sets")
    cases = [maximum(n) for n in range(8, 12)]
    assert cases == [(20, 36), (966, 30), (21003, 36), (60459, 24)]
    upper = max(best for count, best in cases)
    lower = witness()
    assert upper == lower == 36
    print("four deletions, rank seven:", lower)

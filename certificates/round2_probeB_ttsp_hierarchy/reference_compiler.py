"""Construct simple, labelled two-terminal graphs. Terminals are 0 and 1.

compile_graph returns (graph or None, exact metrics). Only the naive baseline
has an analytic fallback. Positive labels are globally unique; zero is silent.
Use --edges to export an explicit graph through the command line.
"""
import argparse
import json
from collections import defaultdict
from dataclasses import dataclass, field
from math import isqrt
from time import perf_counter_ns, process_time_ns

MODES = ("Naive-Piecewise", "TTSP-Norm", "TTSP-MinDepth", "DAG-Norm",
         "DAG-MinDepth", "DAG-Shared-Radix", "DAG-Shared-Group",
         "DAG-Shared-Best", "DAG-Shared-MinDepth")


def validate(terms):
    if not terms or any(len(t) != 2 or any(type(v) is not int or v < 0 for v in t)
                        for t in terms):
        raise ValueError("expected nonnegative integer slope/intercept pairs")
    terms = tuple(sorted(map(tuple, terms)))
    if terms[-1][0] < 1:
        raise ValueError("at least one positive slope is required")
    prev_drop, prev_gap = 1, 1
    for (a, b), (c, d) in zip(terms, terms[1:]):
        gap, drop = c-a, b-d
        if gap <= 0 or drop * prev_gap <= prev_drop * gap:
            raise ValueError("terms must be irredundant and active on x > 1")
        prev_drop, prev_gap = drop, gap
    return terms


def depth_class(terms):
    if len(terms) == 1:
        return int(terms[0][1] > 0)
    A = terms[-1][0]
    if len(terms) == 2 and terms[-1][1] == 0 and terms[0][1] >= A:
        return 1
    return 2 if sum(a for a,b in terms if b) <= max(a+b for a,b in terms) else 3


def cut_vertices(q):
    return 1 + isqrt(4*q - 1)


@dataclass
class Graph:
    n: int = 2
    labels: int = 0
    edges: list = field(default_factory=list)

    def vertex(self):
        v = self.n
        self.n += 1
        return v

    def edge(self, u, v, observed=False):
        self.labels += int(observed)
        self.edges.append((u, v, self.labels if observed else 0))

    def counter(self, s, t, n):
        # Peel the last binary digit: Z_floor(n/2) followed by a doubling.
        while n > 1:
            if n & 1:
                self.edge(s, t)
            junction, aux = self.vertex(), self.vertex()
            self.edge(junction, t)
            self.edge(junction, aux)
            self.edge(aux, t)
            t, n = junction, n >> 1
        self.edge(s, t)

    def quotient(self, s, t, q, dense):
        if not dense:
            self.edge(s, t, True)
            for _ in range(q-1):
                aux = self.vertex()
                self.edge(s, aux)
                self.edge(aux, t, True)
            return
        n = cut_vertices(q)
        split = n//2
        vertices = [s] + [self.vertex() for _ in range(n-2)] + [t]
        for i in range(n-1):
            self.edge(vertices[i], vertices[i+1], i == split-1)
        remaining = q-1
        for u in range(split):
            for v in range(split, n):
                if not remaining:
                    return
                if (u,v) != (split-1,split):
                    self.edge(vertices[u], vertices[v], True)
                    remaining -= 1

    def guards(self, n):
        u = 0
        for _ in range(n):
            v = self.vertex()
            self.edge(u, v, True)
            u = v
        return u

    def private_core(self, core, a, b, A, dense):
        q, r = divmod(b, A)
        if a:
            self.counter(core, 1, a)
        if q:
            mid = self.vertex()
            self.quotient(core, mid, q, dense)
            self.counter(mid, 1, A)
        if r:
            mid = self.vertex()
            self.edge(core, mid, True)
            self.counter(mid, 1, r)

    def power_step(self, end):
        start, aux = self.vertex(), self.vertex()
        self.edge(start, end)
        self.edge(start, aux)
        self.edge(aux, end)
        return start

    def radix(self, values, A, m):
        # Allocate only used digit ladders plus their predecessors (post-pruning).
        k = max(1, m.bit_length()-1)
        base = 1 << k
        count = (A.bit_length()+k-1)//k
        entries = {v: self.vertex() for v in values}
        power = 1
        for j in range(count):
            if j:
                for _ in range(k):
                    power = self.power_step(power)
            digits = [(v >> (k*j)) & (base-1) for v in values]
            ladder = [None]
            for d in range(1,max(digits)+1):
                u = self.vertex()
                self.edge(u,power)
                if d > 1:
                    self.edge(u,ladder[-1])
                ladder.append(u)
            for v,d in zip(values,digits):
                if d:
                    self.edge(entries[v],ladder[d])
        return entries

    def group(self, values, A):
        ell = A.bit_length()
        k = max(1,(ell.bit_length()-1)//2)
        powers = [1]
        for _ in range(ell-1):
            powers.append(self.power_step(powers[-1]))
        entries = {v: self.vertex() for v in values}
        for i in range(0,len(values),k):
            group = values[i:i+k]
            columns = defaultdict(list)
            for j in range(ell):
                mask = sum(((v >> j) & 1) << h for h,v in enumerate(group))
                if mask:
                    columns[mask].append(j)
            for mask, positions in columns.items():
                u = self.vertex()
                for j in positions:
                    self.edge(u,powers[j])
                for h,v in enumerate(group):
                    if mask & (1 << h):
                        self.edge(entries[v],u)
        return entries


def shared(terms, A, mode, depth):
    g = Graph()
    # At depth 1 the terminal homogeneous piece is supplied by a quotient
    # label, so its separate category is omitted. A remains used if omitted.
    rows = [t for t in terms if t[1]] if depth == 1 else terms
    values = {n for a,b in rows for n in (a,b%A) if n}
    if any(b >= A for _,b in rows):
        values.add(A)
    values = sorted(values)
    entries = (g.radix(values,A,len(terms)) if mode == "radix"
               else g.group(values,A))
    for a,b in rows:
        guards = 0 if depth == 1 else 1 if depth == 2 and b else 2
        core = g.guards(guards)
        if a:
            g.edge(core,entries[a])
        q,r = divmod(b,A)
        if r:
            mid = g.vertex()
            g.edge(core,mid,True)
            g.edge(mid,entries[r])
        if q:
            left,right = g.vertex(),g.vertex()
            g.edge(core,left)
            g.quotient(left,right,q,True)
            g.edge(right,entries[A])
    return g


def compile_graph(terms, mode, naive_limit=200_000):
    start, cpu = perf_counter_ns(), process_time_ns()
    terms = validate(terms)
    if mode not in MODES:
        raise ValueError(mode)
    m, A = len(terms), terms[-1][0]
    d = depth_class(terms) if mode.endswith("MinDepth") else 3
    choice = ""
    g = Graph()
    achieved = d if mode.endswith("MinDepth") else 2 + int(any(b for _,b in terms))
    if mode == "Naive-Piecewise":
        total = sum(a+b for a,b in terms)
        V, E, O = 2+2*m+total, 2*m+2*total, 2*m+sum(b for _,b in terms)
        if naive_limit is not None and V+E > naive_limit and max(a+b for a,b in terms)>100_000:
            g = None
        else:
            for a,b in terms:
                core = g.guards(2)
                for i in range(a+b):
                    mid = g.vertex()
                    g.edge(core,mid,i >= a)
                    g.edge(mid,1)
            assert (g.n,len(g.edges),g.labels) == (V,E,O)
    elif d == 0:
        g.counter(0,1,A)
        choice = "Z_A"
    elif "Shared" in mode:
        if mode.endswith("Radix") or mode.endswith("Group"):
            choice = mode.split("-")[-1].lower()
            g = shared(terms,A,choice,d)
        else:
            radix = shared(terms,A,"radix",d)
            group = shared(terms,A,"group",d)
            choice,g = min((("radix",radix),("group",group)),
                           key=lambda item:item[1].n+len(item[1].edges))
    else:
        for a,b in terms:
            if d == 1 and not b:
                continue
            guards = 0 if d == 1 else 1 if d == 2 and b else 2
            g.private_core(g.guards(guards),a,b,A,mode.startswith("DAG"))
    if g is not None:
        V,E,O = g.n,len(g.edges),g.labels
    return g, dict(V=V,E=E,B=V+E,c=E-V+1,O=O,depth=achieved,choice=choice,
                   materialized=int(g is not None),cpu_ms=(process_time_ns()-cpu)/1e6,
                   wall_ms=(perf_counter_ns()-start)/1e6)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=MODES)
    parser.add_argument("terms",help='JSON pairs, for example [[2,3],[4,0]]')
    parser.add_argument("--edges",action="store_true")
    args = parser.parse_args()
    graph, result = compile_graph(json.loads(args.terms),args.mode)
    if args.edges and graph is not None:
        result.update(source=0,sink=1,edges=graph.edges)
    print(json.dumps(result))

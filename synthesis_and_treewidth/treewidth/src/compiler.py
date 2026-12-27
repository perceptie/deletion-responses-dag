"""Physical graph primitives from the reference compiler."""
from dataclasses import dataclass, field
from collections import defaultdict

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

    def guards(self, n):
        u = 0
        for _ in range(n):
            v = self.vertex()
            self.edge(u, v, True)
            u = v
        return u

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


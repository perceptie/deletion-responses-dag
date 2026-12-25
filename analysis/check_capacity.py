"""Check the graph grammar and bounded-width rates in Theorem 19 and Section E.

Run with --retrace to reconstruct every tap mass from the dictionaries.
Only the standard library is needed. No certificate file is modified.
"""
import argparse
import json
from collections import Counter
from fractions import Fraction as Q
from math import lcm
from pathlib import Path


CERT = (Path(__file__).resolve().parents[1] / "certificates" /
        "round2_probeB_ttsp_hierarchy")
N = 5**9


def check(ok, message):
    if not ok:
        raise ValueError(message)


# A two-terminal graph has vertices 0 through t in topological order.
# A marked edge is its own private label. No parallel edges are allowed.
U = 1, [(0, 1, False)]
O = 1, [(0, 1, True)]


def series(*graphs):
    last, edges = 0, []
    for t, arcs in graphs:
        edges.extend((last + i, last + j, marked) for i, j, marked in arcs)
        last += t
    return last, edges


def parallel(left, right):
    a, edges = left
    b, arcs = right
    t = a + b - 1
    row = [(i, t if j == a else j, label) for i, j, label in edges]
    row.extend((a - 1 + i if i else 0, a - 1 + j, label) for i, j, label in arcs)
    return t, row


def cost(graph):
    t, edges = graph
    return t + 1 + len(edges)


def counts(graph):
    """Count paths having no label or a single label, by the label itself."""
    t, edges = graph
    words = [Counter() for _ in range(t + 1)]
    words[0][None] = 1
    pairs = set()
    for i, j, marked in sorted(edges):
        check(0 <= i < j <= t and (i, j) not in pairs, "not a simple DAG")
        pairs.add((i, j))
        if marked:
            check(set(words[i]) == {None}, "second observation on a path")
            words[j][i, j] += words[i][None]
        else:
            words[j].update(words[i])
    silent = words[t].pop(None, 0)
    return silent, sum(words[t].values()), max(words[t].values(), default=0), int((0, t) in pairs)


def grammar():
    data = json.loads((CERT / "grammar.json").read_text())
    leaves, = [row["leaves"] for row in data["adaptive"] if row["start"] == 2]
    recipes = data["recipes"]
    check(len(recipes) == len(leaves) == 304, "unexpected grammar size")
    triangle = parallel(U, series(U, U))
    one = parallel(O, series(U, U))
    both = parallel(O, series(O, U))
    factors = [U, triangle, parallel(U, series(U, triangle)),
               parallel(U, series(triangle, triangle))]
    additions = [O, U, series(triangle, both), series(triangle, one),
                 series(triangle, triangle),
                 series(triangle, parallel(U, series(O, triangle))),
                 series(triangle, parallel(O, series(U, triangle))),
                 series(triangle, triangle, one)]
    blocks = {}
    for graph in factors:
        a, b, _, _ = counts(graph)
        check(b == 0, "observed series factor")
        blocks["S", a, 0, cost(graph) - 1] = graph
    for graph in additions:
        a, b, peak, flag = counts(graph)
        check(peak <= 4, "nonempty word exceeds four paths")
        blocks["P", a, b, cost(graph) - 2, flag] = graph
    check(len(blocks) == 12, "duplicate building block")
    seed = parallel(series(*([triangle] * 5)), series(O, U))
    check(counts(seed) == (32, 1, 1, 0), "initial graph")
    modulus = lcm(*(row[0] for row in leaves))
    check(modulus == 360, "period")
    cells = bytearray(modulus**2)
    for i, (recipe, leaf) in enumerate(zip(recipes, leaves)):
        p, u, v, flag = 1, 0, 0, 0
        graph = seed
        check(recipe and recipe[0][0] == "S", f"initial step {i}")
        for step in recipe:
            block = blocks[tuple(step)]
            if step[0] == "S":
                k = step[1]
                p, u, v, flag = k * p, k * u, k * v, 0
                graph = series(graph, block)
            else:
                u += step[1]
                v += step[2]
                flag += step[4]
                graph = parallel(graph, block)
            a, b, peak, direct = counts(graph)
            check((a, b, direct) == (32 * p + u, p + v, flag) and peak <= a,
                  f"path counts or direct edge at {i}")
        check(p > 1 and 0 <= u < p and 0 <= v < p and p + u - v >= 1,
              f"offset or invariant {i}")
        check(leaf == [p, u, v, cost(graph) - cost(seed), 0, flag], f"letter {i}")
        for x in range(u, modulus, p):
            for y in range(v, modulus, p):
                pos = x * modulus + y
                check(not cells[pos], f"overlap at letter {i}")
                cells[pos] = 1
    check(all(cells), "incomplete residue cover")
    print(f"PASS {len(blocks)} physical blocks, {len(leaves)} recipes, {len(cells)} classes")


def trace(digits, hist, reverse):
    """Use one bit per residue for the subset recurrence and its backtrace."""
    taps = [d * f * 5**j % N for j in reversed(range(9))
            for f in (5, 3, 2) for d in digits]
    if reverse:
        taps.reverse()
    full = (1 << N) - 1
    if hasattr(int, "bit_count"):
        pop = int.bit_count
    else:  # Python 3.9
        ones = bytes(bin(b).count("1") for b in range(256))

        def pop(x):
            buf = x.to_bytes((x.bit_length() + 7) // 8, "little")
            return sum(buf.translate(ones))

    def shift(bits, w):
        return ((bits << w) & full) | (bits >> (N - w))

    # levels[k] encodes the residues reachable with at most k taps. At any
    # step, a residue uses this tap exactly when its minimum strictly falls.
    levels = [1] * len(hist)
    decisions = []
    for w in taps:
        use = 0
        if w:
            for k in range(len(hist) - 1, 0, -1):
                if levels[k] != full:
                    add = shift(levels[k-1], w) & ~levels[k]
                    levels[k] |= add
                    use |= add
        decisions.append(use)
    bins = [a ^ b for a, b in zip(levels, [0] + levels[:-1])]
    check(levels[-1] == full and list(map(pop, bins)) == hist, "residue histogram")
    weights = [3**k * 4**(len(hist)-1-k) for k in range(len(hist))]
    # Each residue now carries an integer mass. Plane j holds the j-th bit
    # of all masses. Send selected masses to the predecessor, accumulating
    # them with the other masses there by binary addition, including carries.
    planes = [sum(row for row, z in zip(bins, weights) if (z >> j) & 1)
              for j in range(weights[0].bit_length())]
    positions = [0] * len(taps)
    for i in reversed(range(len(taps))):
        use = decisions[i]
        if not use:
            continue
        carry = 0
        for j, row in enumerate(planes):
            selected = row & use
            if not (selected or carry):
                continue
            positions[i] += pop(selected) << j
            moved, kept = shift(selected, N - taps[i]), row ^ selected
            planes[j] = moved ^ kept ^ carry
            carry = (moved & kept) | (carry & (moved ^ kept))
        if carry:
            planes.append(carry)
    check(all(row <= 1 for row in planes) and
          sum(row << j for j, row in enumerate(planes)) == sum(a * b for a, b in zip(hist, weights)),
          "mass did not return to residue zero")
    return positions[::-1] if reverse else positions


def ln_bounds(x):
    """Positive-term series and a rational tail bound for 1 <= x <= 2."""
    check(1 <= x <= 2, "logarithm argument")
    t = (x - 1) / (x + 1)
    lo = sum(2 * t**j / j for j in range(1, 49, 2))
    return lo, lo + 2 * t**49 / (49 * (1 - t*t))


def log2_bounds(n):
    e = n.bit_length() - 1
    lo, hi = ln_bounds(Q(n, 1 << e))
    ln2_lo, ln2_hi = ln_bounds(Q(2))
    return e + lo / ln2_hi, e + hi / ln2_lo


def rate(row, retrace):
    digits, hist = row["D"], row["hist"]
    width = len(digits) + 3
    check(digits == sorted(set(digits)) and digits[0] == 1 and
          hist[0] == 1 and hist[-1] > 0 and sum(hist) == N and min(hist) >= 0,
          f"dictionary or histogram at width {width}")
    a, b = row["useA"], row["useB"]
    if retrace:
        for reverse, reported in [(False, a), (True, b)]:
            check(trace(digits, hist, reverse) == reported,
                  f"tap masses at width {width}, reverse={reverse}")
    m = len(hist) - 1
    masses = [count * 3**i * 4**(m-i) for i, count in enumerate(hist)]
    total = sum(masses)
    weighted = sum(i * z for i, z in enumerate(masses))
    check(len(a) == len(b) == 27 * len(digits) and 0 <= min(a+b) <= max(a+b) <= total
          and total == row["total"] and weighted == row["weighted"] == sum(a) == sum(b),
          f"tap totals at width {width}")
    overlap = sum(x*y for x, y in zip(a, b))
    mu, collision = Q(weighted, total), Q(overlap, total**2)
    lo_t, hi_t = log2_bounds(total)
    lo_3, hi_3 = log2_bounds(3)
    cost_half = 45 + mu + collision
    lo = (lo_t - 2*m - mu*(hi_3 - 2)) / cost_half
    hi = (hi_t - 2*m - mu*(lo_3 - 2)) / cost_half
    check(0 < hi - lo < Q(1, 10**20), "rate enclosure")
    if width == 8:
        check(lo > Q("0.4230640031") > 2 * log2_bounds(5)[1] / 11, "width eight")
    if width == 10:
        check(lo > Q("0.4266129608"), "width ten")
    places = 14
    lower, upper = (lo * 10**places) // 1, -((-hi * 10**places) // 1)
    check(0 < lower <= upper < 10**places, "display range")
    print(f"PASS width {width}, T={total}, T*mu={weighted}, T^2*overlap={overlap}, "
          f"rate in [0.{lower:0{places}d}, 0.{upper:0{places}d}]")
    return width


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retrace", action="store_true",
                        help="recompute both tap scans over all 5^9 residues per dictionary")
    args = parser.parse_args()
    grammar()
    rows = json.loads((CERT / "digit_search.json").read_text())["final"]
    widths = [rate(r, args.retrace) for r in rows if r["q"] == 9]
    check(sorted(widths) == list(range(6, 11)), "dictionary widths")
    print("PASS position weights", "recomputed" if args.retrace else "read from digit_search.json")


if __name__ == "__main__":
    main()

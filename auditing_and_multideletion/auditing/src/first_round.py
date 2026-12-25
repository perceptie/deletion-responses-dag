"""Replay the ordered small-graph audit, stopping at the first failed assertion."""
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def path_oracle(n, edges):
    """Enumerate physical paths, then delete each observed label in turn."""
    adj = [[] for _ in range(n)]
    for e in edges:
        adj[e[0]].append(e)
    paths = []

    def visit(u, trail, word):
        if u == n - 1:
            paths.append((trail, word))
            return
        for a, b, observed in adj[u]:
            label = ((a, b),) if observed else ()
            visit(b, trail + ((a, b),), word + label)

    visit(0, (), ())
    used = {edge for trail, word in paths for edge in trail}
    if len(used) != len(edges) or len({v for edge in used for v in edge}) != n:
        return None
    a = Counter(word for trail, word in paths)
    b = Counter()
    for trail, word in paths:
        for j in range(len(word)):
            b[word[:j] + word[j + 1:]] += 1
    return paths, a, b


def gap_dp(n, edges):
    """Compute zero-exact optimum and reconstruct an attaining actual word, if any."""
    adj = [[] for _ in range(n)]
    incoming = [[] for _ in range(n)]
    for u, v, observed in edges:
        adj[u].append((v, observed))
        if observed:
            incoming[v].append(u)
    nu = [[0] * n for _ in range(n)]
    eta = [[0] * n for _ in range(n)]
    for i in range(n):
        nu[i][i] = 1
        for u in range(i, n):
            for v, observed in adj[u]:
                if observed:
                    eta[i][v] += nu[i][u]
                else:
                    nu[i][v] += nu[i][u]
                    eta[i][v] += eta[i][u]

    left = sorted({0} | {v for u, v, observed in edges if observed})
    right = sorted({n - 1} | {u for u, v, observed in edges if observed})
    pref, pref_gap = {0: (1, ())}, {}
    for v in range(n):
        if incoming[v]:
            pref[v] = max((pref_gap[u][0], pref_gap[u][1] + ((u, v),))
                          for u in incoming[v])
        if v in right:
            pref_gap[v] = max((count * nu[u][v], word)
                              for u, (count, word) in pref.items() if nu[u][v])
    suff, suff_gap = {n - 1: (1, ())}, {}
    for u in reversed(range(n)):
        following = [v for v, obs in adj[u] if obs]
        if following:
            suff[u] = max((suff_gap[v][0], ((u, v),) + suff_gap[v][1])
                          for v in following)
        if u in left:
            suff_gap[u] = max((nu[u][v] * count, word)
                              for v, (count, word) in suff.items() if nu[u][v])
    best, word = 0, None
    for u in left:
        for v in right:
            if nu[u][v] == 0:
                value = pref[u][0] * eta[u][v] * suff[v][0]
                if value > best:
                    best, word = value, pref[u][1] + suff[v][1]
    return best, word, nu, eta


def main():
    counts = dict(encodings=0, legal_graphs=0, numerical_Z_checks=0,
                  numerical_Z_passes=0, witness_checks=0, witness_passes=0)
    for n in range(2, 6):
        pairs = list(itertools.combinations(range(n), 2))
        for state in itertools.product(range(3), repeat=len(pairs)):
            counts["encodings"] += 1
            edges = [(u, v, code == 2) for (u, v), code in zip(pairs, state) if code]
            oracle = path_oracle(n, edges)
            if oracle is None:
                continue
            counts["legal_graphs"] += 1
            paths, a, b = oracle
            actual = sorted(set(a) | set(b))
            oracle_z = max((b[w] for w in actual if a[w] == 0), default=0)
            z, word, nu, eta = gap_dp(n, edges)
            counts["numerical_Z_checks"] += 1
            if z != oracle_z:
                failure = "Theorem A: numerical Z"
            else:
                counts["numerical_Z_passes"] += 1
                counts["witness_checks"] += 1
                if word in actual and (a[word], b[word]) == (0, z):
                    counts["witness_passes"] += 1
                    continue
                failure = "Theorem A: unconditional actual-word witness recovery"
            record = {
                "status": "STOP_FIRST_COUNTEREXAMPLE",
                "failure": failure,
                "audit_order": "n ascending, edges lexicographic, 0 absent, 1 unobserved, 2 observed",
                "counts": counts, "n": n, "s": 0, "t": n - 1, "state": state,
                "edges": [{"tail": u, "head": v, "observed": flag} for u, v, flag in edges],
                "oracle_physical_paths": [{"edges": trail, "trace": w} for trail, w in paths],
                "oracle_actual_words": [{"word": w, "a": a[w], "b": b[w]} for w in actual],
                "oracle_zero_exact_witnesses": [w for w in actual if a[w] == 0 and b[w] == z],
                "oracle_Z": oracle_z, "formula_Z": z, "recovered_witness": word,
                "N_U": nu, "eta_U": eta,
                "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            }
            result = ROOT / "results/suite1_first_counterexample.json"
            result.write_text(json.dumps(record, indent=2) + "\n")
            print(json.dumps({"failure": failure, "counts": counts, "result": str(result)}))
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

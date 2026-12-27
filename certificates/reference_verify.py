#!/usr/bin/env python3
"""Check the article’s finite certificates. Use `proofs` in a Git checkout."""
import argparse
import csv
import hashlib
import importlib
import itertools
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from decimal import Decimal as D, localcontext
from fractions import Fraction
from pathlib import Path, PurePosixPath
from random import Random
from zipfile import ZipFile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
NESTED = "DAM-reproduction-artifact-v2.zip"
V2_SHA = "1fb62edc8aaace03b8906c5328089f1eb7fb756acdc4332daac9f308d440f2b9"
MANIFEST = "artifact_v3_sha256.json"
PROBES = ""
CODEC = PROBES + "probe2_tw_capacity"
CIRCUITS = PROBES + "round2_probeA_general_r"
TTSP = PROBES + "round2_probeB_ttsp_hierarchy"
BENCH = "v3_benchmarks"
RECEIPTS = {
    PROBES + "probe1_r2_context": ("SHA256SUMS", 28),
    CODEC: ("verification.json", 25),
    CIRCUITS: ("SHA256SUMS", 37),
    TTSP: ("SHA256SUMS", 54),
    BENCH: ("SHA256SUMS", 31),
}
OPTIMA = [1, 2, 4, 8, 12, 20, 35, 56, 84, 120]
HISTOGRAM = {
    10: 1, 11: 2, 12: 4, 15: 2, 16: 2, 17: 5, 20: 4, 21: 2,
    22: 1, 23: 6, 25: 4, 26: 6, 27: 4, 28: 7, 29: 14, 30: 16,
    31: 6, 32: 31, 33: 26, 34: 4, 35: 26, 36: 42, 37: 3, 38: 14,
    39: 30, 41: 11, 42: 12, 43: 1, 44: 10, 46: 2, 47: 5, 51: 1,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_pairs(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate manifest key")
    return result


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_pairs)


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def local_name(name):
    path = PurePosixPath(name)
    require(path.parts and not path.is_absolute() and ".." not in path.parts
            and "\\" not in name, f"invalid member name {name!r}")
    return path.as_posix()


def inventory():
    files = set()
    for p in ROOT.rglob("*"):
        require(not p.is_symlink(), f"unexpected symbolic link: {p}")
        if p.is_dir() or (p.is_file() and p.name == ".DS_Store"):
            continue
        require(p.is_file(), f"unexpected non-file: {p}")
        files.add(p.relative_to(ROOT).as_posix())
    return files


def integrity():
    manifest = read_json(ROOT / MANIFEST)
    require(len(manifest) == 183, "expected 183 root manifest entries")
    files = inventory()
    expected = set(manifest) | {MANIFEST}
    require(files == expected, f"missing={sorted(expected-files)} extra={sorted(files-expected)}")
    for name, record in manifest.items():
        require(local_name(name) == name, f"noncanonical root member {name}")
        path = ROOT / name
        require(path.stat().st_size == record["size"] and digest(path) == record["sha256"],
                f"size/SHA-256 mismatch: {name}")
    print("PASS root manifest: 183 file sizes and SHA-256 digests; exact file inventory")
    require(manifest[NESTED] == {"size": 6998820, "sha256": V2_SHA}, "unexpected v2 archive")
    with ZipFile(ROOT / NESTED) as archive:
        names = archive.namelist()
        receipt = json.loads(archive.read("artifact_sha256.json"), object_pairs_hook=unique_pairs)
        require(len(names) == len(set(names)) == 107 and len(receipt) == 106 and
                set(names) == set(receipt) | {"artifact_sha256.json"}, "v2 ZIP inventory")
        for name, sha in receipt.items():
            require(local_name(name) == name, f"noncanonical nested member {name}")
            # ZipFile.read checks the stored CRC at EOF, including for the manifest above.
            require(hashlib.sha256(archive.read(name)).hexdigest() == sha, f"v2 SHA-256: {name}")
    print("PASS nested v2 ZIP: pinned archive, 107 CRCs and 106 payload SHA-256 digests")

    v3 = set()
    for directory, (filename, count) in RECEIPTS.items():
        path = ROOT / directory / filename
        if filename.endswith(".json"):
            entries = read_json(path)["SHA256"]
        else:
            pairs = []
            for line in path.read_text(encoding="utf-8").splitlines():
                sha, name = line.split(maxsplit=1)
                pairs.append((local_name(name), sha))
            entries = unique_pairs(pairs)
        require(len(entries) == count, f"historical receipt length: {directory}")
        group = {directory + "/" + local_name(k) for k in entries}
        group.add(directory + "/" + filename)
        require(group == {n for n in manifest if n.startswith(directory + "/")},
                f"historical inventory: {directory}")
        # The root payload hashes were computed from disk immediately above.
        for name, sha in entries.items():
            require(manifest[directory + "/" + local_name(name)]["sha256"] == sha,
                    f"historical SHA-256: {directory}/{name}")
        v3.update(group)
    require(len(v3) == 180 and sum(manifest[n]["size"] for n in v3) == 242970811
            and set(manifest)-v3 == {NESTED, "README_V3_ARTIFACT.md", "verify_v3_artifact.py"},
            "v3 payload layout")
    print("PASS five historical manifests: 175 digests, 180 files, 242970811 bytes")


def dominance():
    data = read_json(ROOT / CODEC / "extremal.json")
    rows, transitions = data["rows"], data["dominators_d_1_to_39"]
    require(len(rows) == len(transitions) == 26 and rows[0] == [[2, 1], 0], "DAG norm rows")
    checks = 0
    for row_id, ((a, c), targets) in enumerate(zip(rows, transitions)):
        require(len(targets) == 39 and a and all(type(x) is int and x > 0 for x in a)
                and a == sorted(a, reverse=True) and type(c) is int and c >= 0, f"row {row_id}")
        require(a[0]**10 <= 3**10 * 5**c and sum(a)**10 <= 6**10 * 5**c,
                f"DAG row tail bound {row_id}")
        for d, j in enumerate(targets, 1):
            require(type(j) is int and 0 <= j < len(rows), f"DAG dominator {j}")
            b, h = rows[j]
            left, right = 0, 0
            for k in range(max(len(a), len(b), d)):
                left += b[k] if k < len(b) else 0
                right += (a[k+1] if k+1 < len(a) else 0) + (a[0] if k < d else 0)
                require(left**10 * 5**(c+d+1) >= right**10 * 5**h,
                        f"DAG dominance: row {row_id}, d={d}, prefix={k+1}")
                checks += 1
    require(checks == 20415 and 126**10 <= 2**10 * 5**41 and 129**10 <= 5 * 126**10,
            "DAG tail or total")
    print("PASS Theorem 17 / Table S10: 26 rows, 1014 transitions, 20415 integer prefixes and both tail bounds")


def negative_power_two(beta):
    """Rational enclosure of 2**(-beta) by outward-rounded dyadic square roots."""
    remaining = Fraction(beta)
    scale = 1 << 192
    lo = hi = scale
    factor_lo = factor_hi = scale // 2
    for _ in range(72):
        # If r bounds x*scale, sqrt(r*scale) bounds sqrt(x)*scale.
        factor_lo = math.isqrt(factor_lo * scale)
        factor_hi = math.isqrt(factor_hi * scale) + 1
        remaining *= 2
        if remaining >= 1:
            remaining -= 1
            lo = lo * factor_lo // scale
            hi = (hi * factor_hi + scale - 1) // scale
    # The discarded fractional exponent is in [0, 2**-72).
    return Fraction(lo * factor_lo, scale**2), Fraction(hi, scale)


def entropy_and_grammar():
    grammar = read_json(ROOT / TTSP / "grammar.json")
    row, = [r for r in grammar["adaptive"] if r["start"] == 2]
    letters = row["leaves"]
    require(len(letters) == len(grammar["recipes"]) == 304, "grammar length")
    hist = Counter()
    for i, (p, u, v, cost, shear, flag) in enumerate(letters):
        require(p > 1 and 0 <= u < p and 0 <= v < p and shear == 0 and flag in (0, 1),
                f"grammar letter {i}")
        hist[cost] += 1
        for pp, uu, vv, *_ in letters[:i]:
            g = math.gcd(p, pp)
            require((u-uu) % g or (v-vv) % g, f"compatible residue classes at letter {i}")
    require(math.lcm(*(r[0] for r in letters)) == 360 and
            sum(Fraction(1, r[0]**2) for r in letters) == 1 and hist == HISTOGRAM,
            "grammar LCM, area or Table S12 histogram")
    lower, _ = negative_power_two("0.32893039973")
    _, upper = negative_power_two("0.32893039974")
    require(sum(n * lower**c for c, n in hist.items()) > 1 >
            sum(n * upper**c for c, n in hist.items()), "Kraft-sum root")
    for c in range(2, 8):
        s = 1
        while (s+1)**11 <= 5**c:
            s += 1
        require((16+s)**44 <= 16**44 * 5**(3*c-4), f"rigidity integer margin c={c}")
    require(2**11 < 5**5, "rigidity margin for c >= 8")
    with localcontext() as ctx:
        ctx.prec = 70
        gamma, xi = D(5).ln() / D(2).ln() / 11, D("0.0022")
        y = 22 * xi
        near = ((gamma+y)*(gamma+y).ln()-gamma*gamma.ln()-y*y.ln())/D(2).ln() + (10+8*gamma)*xi
        far = (1-xi)*gamma
        require(near < D("0.205835") < D("0.210619") < far and
                max(near, far)+gamma < D("0.42170436") < 2*gamma, "near/far exponent")
    print("PASS Theorem 19 (TTSP): 304 disjoint letters, LCM 360, area 1, Table S12; "
          "0.32893039973 < beta < 0.32893039974")
    print(f"PASS rigidity: six integer margins; near={near:.12f}, far={far:.12f}, ceiling={far+gamma:.12f}")


def planar():
    def apply(z, vector):
        return [sum(z**(3 + bin(j).count("1") + 2*(j == 3)) * vector[j]
                    for j in range(4) if not (i & j)) for i in range(4)]
    # Power iteration only selects a positive test vector. The final two
    # componentwise rational inequalities certify the spectral-radius bounds.
    z, _ = negative_power_two("0.38254226587")
    vector = [1] * 4
    for _ in range(48):
        product = apply(z, vector)
        largest = max(product)
        vector = [int(x * 10**22 / largest) for x in product]
    lo, _ = negative_power_two("0.38254226586")
    _, hi = negative_power_two("0.38254226588")
    require(min(vector) > 0 and all(a > b > c for a, b, c in
            zip(apply(lo, vector), vector, apply(hi, vector))), "planar Collatz-Wielandt bracket")


def dictionaries():
    final = read_json(ROOT / TTSP / "digit_search.json")["final"]
    bounded = read_json(ROOT / TTSP / "bounded_verify.json")
    widths = set()
    expected_hist = {8: [1, 117, 5980, 149821, 1151338, 645866, 2],
                     10: [1, 158, 10570, 302198, 1534855, 105343]}
    for r in final:
        if r["q"] != 9:
            continue
        digits, hist = r["D"], r["hist"]
        width, n = len(digits)+3, 5**9
        require(digits == sorted(set(digits)) and digits[0] == 1 and width not in widths,
                f"dictionary identity: width {width}")
        widths.add(width)
        require(sum(hist) == n and hist[0] == 1 and all(type(v) is int and v >= 0 for v in hist)
                and hist == expected_hist.get(width, hist), f"residue histogram: width {width}")
        taps = [5**j * f * d % n for j in reversed(range(9)) for f in (5, 3, 2) for d in digits]
        # Bit k of reach[c] means residue k is attainable with at most c taps.
        # Descending costs prevent reuse of a tap; rotation adds its weight
        # modulo n. Differences between adjacent populations give the minima.
        mask = (1 << n) - 1
        reach = [1] * len(hist)
        for w in taps:
            if w:
                for cost in range(len(hist)-1, 0, -1):
                    if reach[cost] != mask:
                        prev = reach[cost-1]
                        reach[cost] |= ((prev << w) & mask) | (prev >> (n-w))
        totals = [bin(bits).count("1") for bits in reach]
        minima = [v-u for v,u in zip(totals, [0]+totals[:-1])]
        require(reach[-1] == mask and minima == hist, f"minimum-tap recurrence: width {width}")
        for name in ("examplesA", "examplesB"):
            require(len(r[name]) == 4, "dictionary example count")
            for residue, indices in zip((0, 1, n//2, n-1), r[name]):
                require(len(set(indices)) == len(indices) and all(0 <= k < len(taps) for k in indices)
                        and sum(taps[k] for k in indices) % n == residue, "dictionary example")
        masses = [v * 3**i * 4**(len(hist)-1-i) for i, v in enumerate(hist)]
        total, weighted = sum(masses), sum(i*v for i, v in enumerate(masses))
        a, b = r["useA"], r["useB"]
        require(len(a) == len(b) == len(taps) and all(0 <= v <= total for v in a+b)
                and total == r["total"] and weighted == r["weighted"] == sum(a) == sum(b),
                f"tap masses: width {width}")
        with localcontext() as ctx:
            ctx.prec = 70
            mu = D(weighted) / total
            lam = D(sum(x*y for x, y in zip(a, b))) / total**2
            h = (D(total).ln()-mu*(D(3)/4).ln())/D(2).ln() - 2*(len(hist)-1)
            rate = 2*h / (90+2*mu+2*lam)
            record, = [v for v in bounded if v["q"] == 9 and v["D"] == digits]
            require(record["width"] == width and all(abs(D(record[k])-value) < D("1e-55") for k, value in
                    zip(("entropy", "mean_taps", "mean_collision", "rate"), (h, mu, lam, rate))),
                    f"dictionary moments: width {width}")
            if width == 8:
                require(rate > D("0.423064003") > 2*D(5).ln()/D(2).ln()/11, "width-eight separation")
            if width == 10:
                require(rate > D("0.426612960"), "width-ten lower bound")
        print(f"PASS Theorem 19 width {width}: {n} residues, h={h:.9f}, mu={mu:.9f}, "
              f"lambda={lam:.9f}, rate={rate:.12f}")
    require(widths == set(range(6, 11)), "dictionary widths")
    planar()
    print("PASS Theorem 19 planar: 4x4 Collatz-Wielandt certificate, 0.38254226586 < beta < 0.38254226588")


def physical(record, rank):
    n, edges = record["V"], record["edges"]
    require(record["E"] == len(edges) and record["b"] == rank == len(edges)-n+1 and
            len({(u,v) for u,v,_ in edges}) == len(edges), f"rank-{rank} physical size")
    adj = [[] for _ in range(n)]
    incoming = set()
    for i, (u, v, observed) in enumerate(edges, 1):
        require(0 <= u < v < n and observed in (0, 1), "non-simple topological physical witness")
        adj[u].append((v, i if observed else 0))
        incoming.add(v)
    require(incoming == set(range(1,n)) and all(adj[:-1]), f"untrimmed rank-{rank} physical DAG")
    words = set()
    layers = [0]*4
    def walk(u, word):
        if u == n-1:
            require(word not in words, f"rank-{rank} silent multiplicity exceeds one")
            words.add(word)
            if len(word) < 4:
                layers[len(word)] += 1
            return
        for v, label in adj[u]:
            walk(v, word + (label,) if label else word)
    walk(0, ())
    require(layers == record["empty"] and len(words) == record.get("full_words", len(words)),
            f"rank-{rank} physical layer vector")
    return layers


def circuits():
    base = ROOT / CIRCUITS
    families = read_json(base / "physical.json")
    zero = read_json(base / "circuit_check.json")["from_zero"]
    require(len(families) == 10 and len(zero) == 9, "physical witness inventory")
    for b, optimum in enumerate(OPTIMA, 1):
        record = read_json(base / f"full_{b}.json")
        family = families[b-1]
        require(family["b"] == record["b"] == b and family["full_exact"] == record["max"] ==
                record["initial_physical_lower"] == optimum, f"rank-{b} optimum record")
        for key, value in (("eligible_wirings", [1,2,5,11,60,260,1073,5267,40868,413954]),
                           ("weighted_nodes", [1,20,173,458,3882,21624,117809,601819,6575227,114093144])):
            require(record[key] == value[b-1], f"rank-{b} {key}")
        z, s, p = (physical(family[k], b) for k in ("zero", "spine", "parallel"))
        require(z[0] == 0 and s[0] == p[0] == 1 and max(s[3], p[3]) == optimum,
                f"rank-{b} optimum witnesses")
        if b <= 9:
            witness = zero[b-1]
            solver = witness["solver"]
            layers = [[1, 0, 0, 0]]
            for gate, (u,v,x,y) in enumerate(solver["improving_witness"], 1):
                require(0 <= u < gate and 0 <= v < gate and 0 <= x <= 3 and 0 <= y <= 3,
                        f"rank-{b} gate {gate}")
                layers.append([(layers[u][j-x] if j >= x else 0) +
                               (layers[v][j-y] if j >= y else 0) for j in range(4)])
            actual = physical(witness["literal"], b)
            require(solver["b"] == b == len(layers)-1 and solver["max"] == optimum and
                    layers[-1] == actual and actual[0] == 1 and actual[3] == optimum,
                    f"rank-{b} from-zero witness")
    print("PASS Theorem 14 / Table S9: 10 optimum records; 30 family and 9 from-zero physical witnesses; "
          "rank 9 40868/6575227, rank 10 413954/114093144")


def checked_zip(*sequences, strict=False):
    """Python 3.9 equivalent of zip(strict=True) used by archived modules."""
    if not strict:
        return zip(*sequences)
    sentinel = object()
    def pairs():
        for row in itertools.zip_longest(*sequences, fillvalue=sentinel):
            if any(value is sentinel for value in row):
                raise ValueError("zip(strict=True): unequal input lengths")
            yield row
    return pairs()


def response(graph, hull):
    """Count complete label sequences, then remove each position in turn.

    Most vertices in these graphs have an entirely silent suffix. Store its
    count as one integer; keep a word dictionary wherever an observed suffix
    is possible. This computes the same literal hull on the whole graph.
    """
    edges = [[] for _ in range(graph.n)]
    for u, v, label in graph.edges:
        edges[u].append((v, label))
    memo = [None] * graph.n
    memo[1] = 1
    def visit(u):
        cached = memo[u]
        if cached is not None:
            return cached
        silent = 0
        words = {}
        for v, label in edges[u]:
            data = visit(v)
            if type(data) is int:
                if not label:
                    silent += data
                else:
                    key = (label,)
                    words[key] = words.get(key, 0) + data
            else:
                for word, count in data.items():
                    key = (label,) + word if label else word
                    words[key] = words.get(key, 0) + count
        if words and silent:
            words[()] = words.get((), 0) + silent
        memo[u] = words or silent
        return memo[u]
    full = visit(0)
    require(isinstance(full, dict), "missing labeled words in V3-C")
    deleted = Counter()
    for word, count in full.items():
        for i in range(len(word)):
            deleted[word[:i] + word[i+1:]] += count
    return hull((full.get(w, 0), deleted[w]) for w in full.keys() | deleted.keys())


def order_width(graph, order):
    n = graph.n
    pos = {v: i for i, v in enumerate(order)}
    require(len(order) == len(pos) == n and min(pos) == 0 and max(pos) == n-1,
            "invalid elimination permutation")
    later = [set() for _ in range(n)]
    u, v = sorted((pos[0], pos[1]))
    later[u].add(v)
    for u, v, _ in graph.edges:
        i, j = pos[u], pos[v]
        if i > j:
            i, j = j, i
        later[i].add(j)
    width = 0
    for neighbors in later:
        width = max(width, len(neighbors))
        if len(neighbors) > 1:
            # The fill clique is first needed at its earliest member. At that
            # member's elimination its own later-neighbor clique propagates
            # all remaining fill pairs, so each clique is sent just once.
            parent = min(neighbors)
            neighbors.remove(parent)
            later[parent].update(neighbors)
    return width


def check_c(audit):
    import bench_c
    import block
    rows = (audit.read("v3c_tw_random_raw.csv") + audit.read("v3c_tw_explicit.csv") +
            audit.read("v3c_tw_collapse.csv"))
    lookup = {}
    for r in rows:
        key = (int(r["m"]), int(r.get("s", 0)), r["family"],
               int(r["replicate"]) if r["family"] == "random" else 0)
        require(key not in lookup, f"duplicate V3-C case {key}")
        lookup[key] = r
    expected = {(m,s,f,i) for m in audit.WIDTHS for s in audit.BLOCKS if s <= m
                for f in ("random", *audit.FAMILIES) for i in (range(10) if f == "random" else (0,))}
    expected.update((m,0,f,0) for m in audit.WIDTHS for f in audit.FAMILIES)
    require(len(expected) == 380 and set(lookup) == expected, "V3-C design")
    with audit.gzip.open(audit.RESULTS / "v4_tw_width_certificates.jsonl.gz", "rt") as stream:
        for line in stream:
            cert = json.loads(line)
            key = tuple(cert["case"])
            r = lookup.pop(key)
            m, s, family, i = key
            seed = audit.seed_for("C", m, i) if family == "random" else None
            terms, digits = bench_c.target(m, family, seed)
            if s:
                blocks, explicit, minfill = [], [], []
                require(len(cert["blocks"]) == (m+s-1)//s, f"block count: {key}")
                for start, b in zip(range(0, m, s), cert["blocks"]):
                    g, _, _ = block.compile_block(terms[start:start+s], terms[-1][0], b["mode"], b["q"])
                    require(g.n == b["V"], f"block size: {key}")
                    for kind, widths in (("explicit", explicit), ("minfill", minfill)):
                        order = b[kind+"_order"]
                        require(order[-2:] == [0,1], f"nonterminal-last order: {key}")
                        w = order_width(g, order)
                        require(w == b[kind+"_width"], f"{kind} block width: {key}")
                        widths.append(w)
                    blocks.append(g)
                ew, mw = max(explicit), max(minfill)
                require(ew == int(r["explicit_tw_ub"]) and mw == int(r["minfill_tw_ub"]) and
                        min(ew,mw) == int(r["tw_ub"]), f"composed treewidth: {key}")
                graph = block.combine(blocks)
            else:
                graph, _ = (bench_c.zero_graph(m, terms) if family == "zero"
                            else bench_c.arithmetic_graph(m, family, terms, digits))
                require(order_width(graph, cert["elimination_order"]) == int(r["tw_ub"]) <=
                        int(r["structural_bound"]) <= 6, f"collapse width: {key}")
            require((graph.n, len(graph.edges), graph.n+len(graph.edges)) ==
                    tuple(int(r[k]) for k in ("V", "E", "B")), f"graph size: {key}")
            edges = "".join(f"{u} {v} {o}\n" for u,v,o in graph.edges).encode()
            require(audit.digest(edges) == cert["graph_sha256"] == r["labeled_edges_sha256"],
                    f"graph digest: {key}")
            actual = response(graph, block.hull)
            require(actual == terms and len(actual) == m == int(r["hull_width"]) and
                    r["response_match"] == "1" and bench_c.response_digest(actual) ==
                    r["target_sha256"] == r["response_sha256"], f"literal full-domain response: {key}")
    require(not lookup, "V3-C missing certificates")
    return len(rows)


def benchmarks():
    sys.path.insert(0, str(ROOT / BENCH / "src"))
    audit = importlib.import_module("verify")
    a = audit.audit_a()
    require((a["hash_matches"], a["sanity_graph_draws"]) == (300,110), "V3-A totals")
    print("PASS Suite SP: 300/300 paired hull digests; 110 independent small-graph sanity checks")
    b = audit.audit_b()
    rows = audit.read("v3b_r2_raw.csv")
    timeouts = {r["graph_sha256"] for r in rows if r["status"] == "timeout"}
    require(all(r["method"] == "Exact" for r in rows if r["status"] == "timeout"), "non-Exact timeout")
    unpaired = [r for r in rows if r["graph_sha256"] in timeouts and r["method"] != "Exact"]
    require(len(unpaired) == 78 and all(r["status"] == "ok" and
            r["exact_error"] == r["exact_error_decimal"] == "NA" for r in unpaired), "unpaired NA")
    require((b["runs"], b["ok"], b["timeouts"], b["independent_extreme_ray_checks"]) ==
            (780,741,39,442), "V3-B totals")
    maxima = []
    for epsilon, rounded in (("1/10", "3.42030e-12"), ("1/20", "1.52033e-12")):
        errors = [Fraction(r["exact_error"]) for r in rows if r["epsilon"] == epsilon and
                  r["exact_error"] != "NA"]
        require(len(errors) == 221 and max(errors) <= Fraction(epsilon) and
                format(float(max(errors)), ".5e") == rounded, f"V3-B paired losses at {epsilon}")
        maxima.append(rounded)
    print("PASS Suite R2: 780 runs, 741 complete, 39 Exact timeouts, 78 unpaired NA; "
          f"442/442 exact loss bounds; maxima {maxima[0]} (0.1), {maxima[1]} (0.05)")
    require(check_c(audit) == 380, "V3-C case count")
    print("PASS Suite TW: 380/380 elimination-order certificates and reconstructed full-domain responses")


def check():
    integrity()
    dominance()
    entropy_and_grammar()
    dictionaries()
    circuits()
    benchmarks()


def replay_probe(name, source):
    """Each historic experiment has its own modules named block, graphs, etc."""
    sys.path.insert(0, str(source))
    if name == "codec":
        import codec
        import audit
        if sys.version_info < (3, 10):
            codec.zip = audit.zip = checked_zip
        rng = Random(20261201)
        for width in (2,3,4,6,8):
            for case in range(4):
                codec.check(*codec.generate(width, rng, case))
        require(audit.norm_verify() == 20415, "archived norm replay")
        print("PASS replay codec: 20 round trips at five widths; archived dominance audit: 20415 prefixes")
    elif name == "grammar":
        import certify
        result = certify.certify_grammar()
        require(result["letters"] == 304 and result["modulus_lcm"] == 360 and
                result["hist"] == HISTOGRAM and len(result["physical"]) == 72, "physical TTSP recipes")
        print("PASS replay grammar: 304 physical TTSP recipes and budgets; 72 composed encode/decode tests")
    elif name == "circuits":
        import circuit_check
        result = circuit_check.unpruned(last=3)
        require(result == {"maximum": [1,2,4], "distinct_extensions_per_prefix_summed": [9,193,6622]},
                "unrestricted binary-adder replay")
        print("PASS replay circuits: ranks 1-3 optima 1,2,4; unrestricted prefix counts 9,193,6622")
    elif name == "benchmarks":
        import verify
        if sys.version_info < (3, 10):
            verify.zip = checked_zip
        result = {"suite_A": verify.audit_a(), "suite_B": verify.audit_b(), "suite_C": verify.audit_c()}
        require(result == read_json(verify.RESULTS / "audit.json"), "archived benchmark verifier")
        print("PASS replay benchmarks: archived audit_a(), audit_b(), audit_c() agree with the sealed receipt")
    else:
        raise ValueError(f"unknown replay {name}")


def nested_39(action):
    # v2's CLI explicitly rejects Python 3.9. Call the same original functions
    # in a child process, providing the one missing built-in keyword it uses.
    import runpy
    module = runpy.run_path("verify_artifact.py")
    if action == "check":
        module["check_delivery"]()
    else:
        root = Path.cwd()
        sys.path[:0] = [str(root / p) for p in ("v2_auditing/src", "v2_synthesis/src",
                                                "v2_synthesis/provenance", "v2_auditing/artifact")]
        import verify_r1_regressions
        import verify_r2_regressions
        verify_r1_regressions.zip = verify_r2_regressions.zip = checked_zip
        module["replay"](python_only=True)
    print(f"PASS {action}: 0 failures")


def replay():
    with tempfile.TemporaryDirectory(prefix="p01-v3-") as temp:
        scratch = Path(temp).resolve()
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(scratch))
        nested = scratch / "v2"
        with ZipFile(ROOT / NESTED) as archive:
            archive.extractall(nested)
        # -I isolates user site/PYTHONPATH, -B disables .pyc, -S skips site initialization.
        python = [sys.executable, "-I", "-B", "-S"]
        loader = "import runpy,sys; api=runpy.run_path(sys.argv[1]); "
        for action in ("check", "replay"):
            if sys.version_info >= (3,10):
                args = ["verify_artifact.py", action] + (["--python-only"] if action == "replay" else [])
            else:
                args = ["-c", loader + "api['nested_39'](sys.argv[2])", __file__, action]
            subprocess.run(python + args, cwd=nested, env=env, check=True)
        for name, directory, fixtures in (
            ("codec", CODEC, ["extremal.json"]), ("grammar", TTSP, ["grammar.json"]),
            ("circuits", CIRCUITS, []), ("benchmarks", BENCH + "/src", []),
        ):
            working = scratch / name
            working.mkdir()
            source = ROOT / directory
            for filename in fixtures:
                shutil.copyfile(source / filename, working / filename)
            args = ["-c", loader + "api['replay_probe'](sys.argv[2],sys.argv[3])", __file__, name, source]
            subprocess.run(python + args, cwd=working, env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("proofs", "check", "replay"),
                        help="proofs runs the current certificate checks. check and replay require the historical nested archive.")
    args = parser.parse_args()
    if sys.version_info < (3,9) or not __debug__:
        parser.error("use Python 3.9+ with assertions enabled")
    if args.action == "proofs":
        for test in (circuits, dominance, entropy_and_grammar, dictionaries, planar):
            test()
        return
    if not (ROOT / MANIFEST).is_file():
        parser.error("This action needs the historical archive. In Git, use 'proofs' "
                     "or run python3 -B verify_artifact.py --light from the repository root.")
    check()
    print("PASS check: 0 failures", flush=True)
    if args.action == "replay":
        replay()
        print("PASS replay: 0 failures")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        import traceback
        traceback.print_exc()
        sys.exit("FAIL: " + (str(error) or type(error).__name__))

"""Run the Round 1 checks. Build and scratch files stay under auditing/build."""
import csv
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from fractions import Fraction as F
from functools import cache
from pathlib import Path

from exact import Gap, hull, ratio, starts, trace_oracle
from instances import adversary, expanded, fixed_degree_er, graph, reduction, topological
from reduction_detail import capped_decision

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
SNAPSHOT = RESULTS / "timing_source_snapshot/solver_3ab.cpp"
PUBLISHED_EPS = ("0.1", "0.05", "0.01")
SCALE = 10**15


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(args, tmp, **kwargs):
    return subprocess.run(args, env={**os.environ, "TMPDIR": str(tmp)}, capture_output=True,
                          text=True, check=True, **kwargs).stdout


def prepare(tmp):
    fixed = ROOT / "build/solver"
    flags = ["-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror"]
    proc = subprocess.run(["g++", *flags, ROOT / "src/solver.cpp", "-o", tmp / "fixed"],
                          env={**os.environ, "TMPDIR": str(tmp)}, capture_output=True, text=True)
    check(proc.returncode == 0 and not proc.stderr and not proc.stdout, proc.stderr or proc.stdout)
    (tmp / "fixed").replace(fixed)
    archive = json.loads((SNAPSHOT.parent / "sha256.json").read_text())
    check(sha(SNAPSHOT) == archive[str(SNAPSHOT.relative_to(ROOT))], "timing snapshot changed")
    old = tmp / "archived_solver"
    command(["g++", "-std=c++17", "-O3", "-fopenmp", SNAPSHOT, "-o", old], tmp)
    return fixed, old, dict(compiler=command(["g++", "--version"], tmp).splitlines()[0],
                            flags=flags, diagnostics="", fixed_binary_sha256=sha(fixed),
                            snapshot_source_sha256=sha(SNAPSHOT), replay_binary_sha256=sha(old))


def write_graph(tmp, nv, edges):
    path = tmp / "graph.txt"
    with path.open("w") as stream:
        stream.write(f"{nv} {len(edges)}\n")
        stream.writelines(f"{u} {v} {o}\n" for u, v, o in edges)
    return path


def solve(binary, path, method, eps):
    tmp = path.parent
    output = tmp / "output.hull"
    output.unlink(missing_ok=True)
    fields = command([binary, path, method, eps, output], tmp, timeout=180).split()
    check(len(fields) == 9 and fields[0] == "ok", (path, method, eps, fields))
    lines = tuple(tuple(map(int, line.split())) for line in output.read_text().splitlines())
    check(len(lines) == int(fields[4]) and bool(lines), (method, eps, "output width"))
    return lines, dict(kernel_ms=float(fields[1]), peak_RSS_KiB=int(fields[2]),
                       peak_states=int(fields[3]), output_width=len(lines))


def at(lines, x):
    return max(p*x + q for p, q in lines)


def decimal(value):
    with localcontext() as ctx:
        ctx.prec = 28
        return str(Decimal(value.numerator) / Decimal(value.denominator))


def c1(tmp, fixed, old, compiler):
    payload = command([sys.executable, "-B", compiler, "TTSP-Norm",
                       json.dumps(C1_LINES), "--edges"], tmp)
    data = json.loads(payload)
    nv, edges = topological(data["V"], [(u, v, int(bool(o))) for u, v, o in data["edges"]])
    check((nv, len(edges)) == (482, 826) and len({(u,v) for u,v,o in edges}) == 826,
          "counterexample graph dimensions or simplicity")
    path = write_graph(tmp, nv, edges)
    exact, _ = solve(fixed, path, "Exact", "0")
    check(exact == C1_LINES == trace_oracle(nv, edges), "physical exact counterexample")
    n = 10**9
    midpoint = 1 + F(3, 2*n)
    check(starts(exact)[1:] == [1 + F(1,n), 1 + F(2,n)], "counterexample breakpoints")
    old_hull, _ = solve(old, path, "FPTAS", "1e-22")
    check(old_hull == (exact[0], exact[-1]), "snapshot did not discard middle line")
    excess = at(exact, midpoint) / at(old_hull, midpoint) - 1
    loss = 1 - at(old_hull, midpoint) / at(exact, midpoint)
    check(excess == F(1, 2000000007000000006) > F("1e-22") and
          loss == F(1, 2000000007000000007), "snapshot error")
    trials = []
    tokens = ("1e-22", "1/10000000000000000000000", "1e-30", "2.5e-30", "1e-400",
              *PUBLISHED_EPS, "1", "+25E-1")
    for token in tokens:
        eps = F(token)
        lines, stats = solve(fixed, path, "FPTAS", token)
        peak, reverse = ratio(exact, lines), ratio(lines, exact)
        check(peak <= 1+eps and reverse <= 1, ("C1", token))
        if eps <= F("1e-22"):
            check(lines == exact and peak == 1, ("C1 middle line", token))
        points = sorted(set(starts(exact) + starts(lines) + [midpoint]))
        trials.append(dict(eps=token, delta=str(min(eps,1)/(4*nv)), lines=lines,
                           max_exact_over_output=str(peak), max_output_over_exact=str(reverse),
                           finite_checks=[dict(x=str(x), exact=str(at(exact,x)),
                                               output=str(at(lines,x))) for x in points],
                           limiting_slopes=[exact[-1][0], lines[-1][0]], **stats))
    check(trials[-1]["lines"] == trials[-2]["lines"], "eps > 1 cap")
    # On this graph the three-line span is exactly the last grouping decision.
    # The two perturbations also distinguish near-identical rational CLI inputs.
    S, P = sum(exact[0]), exact[-1][0]
    phi = [(x-1)*P/(S+(x-1)*P) + (F(p,P)-F(p+q,S))/2
           for x,(p,q) in zip(starts(exact),exact,strict=True)]
    boundary = nv*(phi[-1]-phi[0])**2
    boundary_tests = []
    for eps,width in [(boundary*(1-F(1,10**80)),3),(boundary,2),(boundary*(1+F(1,10**80)),2)]:
        lines,_ = solve(fixed,path,"FPTAS",str(eps))
        check(len(lines) == width, ("inclusive squared threshold", eps))
        boundary_tests.append(dict(eps=str(eps),width=width))
    invalid = ("0", "-1", "1/0", "0/7", ".", "1e", "1e+", "1.2.3", "2/3/4", "1xyz", "nan")
    for token in invalid:
        proc = subprocess.run([fixed, path, "FPTAS", token, tmp / "unused.hull"],
                              text=True, capture_output=True)
        check(proc.returncode == 2 and "invalid tolerance" in proc.stderr, ("bad input", token))
    return dict(V=nv, E=len(edges), graph_sha256=sha(path), compiler_sha256=sha(compiler),
                exact_lines=exact, breakpoint_x=list(map(str, starts(exact)[1:])),
                archived=dict(eps="1e-22", delta="1/1000000000000000", lines=old_hull,
                              x=str(midpoint), exact=str(at(exact,midpoint)),
                              output=str(at(old_hull,midpoint)), relative_loss=str(loss),
                              relative_excess=str(excess),
                              exact_over_output=str(at(exact,midpoint)/at(old_hull,midpoint))),
                fixed=trials, inclusive_group_boundary=boundary_tests, rejected_tokens=invalid)


C1_LINES = ((10**18, 2*10**9+3), (10**18+10**9, 10**9+2), (10**18+2*10**9, 0))


@cache
def log_bounds(eps):
    # log(1+eps) = 2 atanh(z); bound the strictly positive tail geometrically.
    z = eps/(2+eps)
    k = 16
    low = 2*sum(z**(2*j+1)/(2*j+1) for j in range(k))
    return low, low + 2*z**(2*k+1)/((2*k+1)*(1-z*z))


def legacy_probe(tmp, keys):
    # Replay the exact snapshot expression, including stod and the extra minus one.
    statement, = (line.strip() for line in SNAPSHOT.read_text().splitlines()
                  if line.strip().startswith("long long dl="))
    source = tmp / "probe.cpp"
    source.write_text("#include <algorithm>\n#include <cstdint>\n#include <cmath>\n"
                      "#include <iostream>\n#include <string>\nint main() { struct {int n;} g;"
                      "std::string s; while (std::cin >> s >> g.n){double eps=std::stod(s);"
                      + statement + "std::cout << dl << '\\n';}}\n")
    command(["g++", "-std=c++17", "-O3", source, "-o", tmp / "probe"], tmp)
    measured = command([tmp / "probe"], tmp, input="".join(f"{e} {v}\n" for e,v in keys))
    return dict(zip(keys, map(int, measured.split()), strict=True))


def archive_audit(tmp):
    tables = {}
    counts = defaultdict(Counter)
    archive_pairs = {}
    for label in ("3a", "3b"):
        with (RESULTS / f"{label}_raw.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        max_v = max(int(row["V"]) for row in rows)
        fptas = [r for r in rows if r["method"].startswith("FPTAS")]
        archive_pairs[label] = {(r["family"],r["size"],r["param"],r["p_obs"],r["seed"],r["method"]):
                                (r["sha256"],r["V"],r["E"],r["status"],r["ms"]) for r in fptas}
        check(len(archive_pairs[label])==len(fptas), "duplicate trial within CSV")
        check({r["method"][5:] for r in fptas} == set(PUBLISHED_EPS), "archival eps")
        max_graphs = {(r["family"], int(r["size"]), int(r["seed"]), r["sha256"])
                      for r in rows if int(r["V"]) == max_v}
        tables[label] = dict(csv_sha256=sha(RESULTS / f"{label}_raw.csv"), rows=len(rows),
                             instances=len({(r["config"],r["seed"]) for r in rows}),
                             distinct_graph_hashes=len({r["sha256"] for r in rows}), max_V=max_v,
                             max_V_instances=sorted(max_graphs), fptas_rows=len(fptas),
                             status_counts=dict(Counter(r["status"] for r in fptas)))
        for r in fptas:
            counts[r["method"][5:],int(r["V"])][label] += 1
    check(archive_pairs["3b"].items() <= archive_pairs["3a"].items(), "3B is a paired 3A subset")
    keys = sorted(counts, key=lambda k:(F(k[0]),k[1]))
    measured = legacy_probe(tmp, [*keys, ("1e-22", 482)])
    check(measured["1e-22",482] == 1, "legacy clamp on counterexample")
    per_setting = []
    losses = []
    for e,v in keys:
        eps = F(e)
        lo, hi = (bound/(2*v) for bound in log_bounds(eps))
        floor = math.floor(lo*SCALE)
        check(floor == math.floor(hi*SCALE), ("uncertified floor", e, v))
        num = measured[e,v]
        check(num == floor-1 and num > 1, ("historical quantization", e, v, num, floor))
        actual = F(num, SCALE)
        loss_lo, loss_hi = lo-actual, hi-actual
        check(F(1,SCALE) < loss_lo <= loss_hi < F(2,SCALE), ("quantization loss", e,v))
        sym = f"ln({1+eps})/{2*v}"
        per_setting.append(dict(eps=e, V=v, csv_rows=dict(counts[e,v]), delta_exact=sym,
                                safe_delta=str(eps/(4*v)), floor_scaled=floor,
                                old_numerator=num, old_delta=str(actual),
                                error_exact=f"{sym} - {actual}"))
        losses.append((loss_lo,loss_hi))
    def summary(indices):
        indices = list(indices)
        i = min(indices, key=lambda j:per_setting[j]["floor_scaled"])
        row = per_setting[i]
        # Decimal logs have not participated in any ordering or floor decision.
        lo, hi = (x/(2*row["V"]) for x in log_bounds(F(row["eps"])))
        check(all(j == i or log_bounds(F(keys[j][0]))[0]/(2*keys[j][1]) > hi
                  for j in indices), "unique minimum log")
        check(F(row["safe_delta"]) == min(F(per_setting[j]["safe_delta"]) for j in indices),
              "minimum safe delta")
        result = dict(min_delta_exact=row["delta_exact"], min_delta_decimal=decimal(lo),
                      min_delta_rational_enclosure=list(map(str,(lo,hi))),
                      min_safe_delta=row["safe_delta"], min_floor_scaled=row["floor_scaled"],
                      min_old_numerator=row["old_numerator"], old_delta_at_min=row["old_delta"],
                      error_at_min_exact=row["error_exact"], error_at_min_decimal=decimal(losses[i][0]),
                      clamp_activations=0)
        for mode in ("min","max"):
            index = (min if mode=="min" else max)(indices, key=lambda j:losses[j][0])
            l,h = losses[index]
            check(all(j == index or (h < losses[j][0] if mode=="min" else l > losses[j][1])
                      for j in indices), "quantization error ordering")
            result[f"{mode}_quantization_loss"] = dict(exact=per_setting[index]["error_exact"],
                                                       rational_enclosure=list(map(str,(l,h))),
                                                       decimal=decimal(l))
        return result
    for label, info in tables.items():
        info.update(summary(i for i,k in enumerate(keys) if label in counts[k]))
    return dict(tables=tables, combined=summary(range(len(keys))), settings=per_setting,
                by_eps={e:summary(i for i,k in enumerate(keys) if k[0]==e) for e in PUBLISHED_EPS},
                unique_FPTAS_runs=tables["3a"]["fptas_rows"],
                row_accounting="3B repeats the corresponding 3A trials; counts include timeouts.",
                log_certificate="z=eps/(2+eps); 16 terms of 2*sum(z^(2j+1)/(2j+1)); "
                                "tail < 2*z^33/(33*(1-z^2)). All comparisons use rational endpoints.",
                quantizer="max(1, floor(1e15*log1p(stod(eps))/(2V))-1); "
                          "compiled snapshot expression checked at every distinct (eps,V).")


def reductions():
    cases = []
    for items,target,x in [([2],1,(3,2)), ([2],1,(4,3)), ([1,2],1,(4,3))]:
        a,b = x
        stages,generated = reduction(items,target,x)
        nv,edges = expanded(stages)
        gap = Gap(nv,edges)
        _,z,*_ = gap.maxima()
        physical = trace_oracle(nv,edges)
        check(physical == gap.envelope(z), "physical reduction envelope")
        pairs = [(1,0)]
        for stage in stages:
            pairs = [(p*r, q*r+p*s) for p,q in pairs for r,s in stage]
        scaled = [a*p+b*q for p,q in pairs]
        check(all(d%b==0 for d in scaled), "canonical divisibility")
        scores = [d//b for d in scaled]
        optimum = at(physical,F(a,b))
        check(optimum == max(scores), "canonical score must attain physical optimum")
        subset_yes = target in {sum(v for i,v in enumerate(items) if mask >> i & 1)
                                for mask in range(1<<len(items))}
        tests = [("generated",generated,subset_yes)]
        if len(items) == 2:
            # beta divides the generated threshold here. Move within the same
            # threshold cell, then test both sides of the strict optimum cutoff.
            tests.extend([("same_integer_threshold",generated+1,True),
                          ("just_below_optimum",b*max(scores)-1,True),
                          ("just_above_optimum",b*max(scores)+1,False),
                          ("negative_integer_threshold",-1,True)])
        for source,threshold,expected in tests:
            integer,rem = divmod(threshold,b)
            check([d>threshold for d in scaled] == [s>integer for s in scores],
                  (items,source,"rounding"))
            check((optimum>integer) == capped_decision(gap,z,x,integer) == expected,
                  (items,source,"decision"))
            if source == "negative_integer_threshold":
                check(capped_decision(None,None,x,integer), "must accept before accessing gap tables")
            cases.append(dict(items=items,target=target,x=x,V=nv,E=len(edges),source=source,
                              reduction_generated_L_prime=str(generated),L_prime=str(threshold),
                              L=str(integer),remainder=rem,canonical_scores=list(map(str,scores)),
                              physical_optimum=str(optimum),decision="YES" if expected else "NO"))
    first = cases[0]
    check((first["L_prime"],first["L"],first["canonical_scores"],first["decision"]) ==
          ("681248735","340624367",["340623360","340623348"],"NO"), "referee M3")
    with (RESULTS / "reduction_mixed.jsonl").open() as stream:
        original = [json.loads(line) for line in stream]
    remainders = Counter(int(r["threshold"]) % r["x"][1] for r in original)
    check(remainders == {0:500}, "archived 500 remainder counts")
    return dict(cases=cases,archival_remainders=remainders,
                generated_YES_limitation="For n>=2, Q^2/(32*M^3*B')=M*beta^2*B'/8 "
                    "is a multiple of beta because 16 divides M. Every generated L' then "
                    "has zero remainder. For n=1, 0<T<sum(a) precludes a YES instance. "
                    "The nonzero-remainder YES tests explicitly supply decision thresholds.")


def half_products(items, branches):
    # Each pair stores the slope after dividing out one common factor per stage.
    # In the branch without the item, intercept/slope increases by c*item.
    states = [(0,1,0)]
    for i,(item,(absent,present)) in enumerate(zip(items,branches,strict=True)):
        states = ([(s+item,p*absent,mask) for s,p,mask in states] +
                  [(s,p*present,mask | (1<<i)) for s,p,mask in states])
    return sorted(states)


class SerialOracle:
    """Exact direction queries on the guarded serial reduction, in two halves.

    Every stage's word hull is checked on its physical graph. Composition sends
    (p,q),(r,s) to (pr,qr+ps). All coefficients are nonnegative; replacing a
    stage by its hull suffices at x>=1 (the shifted direction is still >=1).
    """
    def __init__(self, items, stages):
        self.c = F(stages[0][0][1],stages[0][0][0]*items[0])
        self.factor = 1
        branches = []
        for item,stage in zip(items,stages,strict=True):
            (a,b),(d,e) = stage
            check(e == 0 and F(b,a) == item*self.c, "serial intercept increment")
            check(trace_oracle(*expanded([stage])) == hull(stage), "physical single-stage hull")
            common = math.gcd(a,d)
            self.factor *= common
            branches.append((a//common,d//common))
        self.split = len(items)//2
        self.left = half_products(items[:self.split], branches[:self.split])
        right = half_products(items[self.split:], branches[self.split:])
        self.right_by_sum = defaultdict(list)
        for s,p,mask in right:
            self.right_by_sum[s].append((p,mask))
        self.maximum_slope = self.factor * math.prod(max(a,b) for a,b in branches)

        # Upper hull of lines p*y + p*s where y=x/c+s_left is positive.
        # Keep raw integer crossings; only their ordering is needed.
        self.right_hull = []
        for s,p,_ in sorted(right,key=lambda r:(r[1],-r[0])):
            if self.right_hull and p == self.right_hull[-1][0]:
                continue
            while self.right_hull:
                prev,ss,start_n,start_d = self.right_hull[-1]
                num,den = prev*ss-p*s,p-prev
                if num*start_d > start_n*den:
                    break
                self.right_hull.pop()
            if not self.right_hull:
                num,den = 0,1
            self.right_hull.append((p,s,num,den))

    def witness(self, line):
        p,q = line
        s = F(q,p)/self.c
        check(s.denominator == 1 and p % self.factor == 0, "noncanonical output")
        target = p//self.factor
        for omitted,weight,mask in self.left:
            for rw,rm in self.right_by_sum.get(s.numerator-omitted,()):
                if weight*rw == target:
                    return mask | (rm << self.split)
        raise AssertionError("output line has no physical word witness")

    def value(self, x):
        # left is ordered by omitted sum. The optimal right line moves forward.
        y = x/self.c
        i = 0
        best = 0
        for s,p,_ in self.left:
            query = y.numerator + s*y.denominator
            while i+1 < len(self.right_hull):
                _,_,num,den = self.right_hull[i+1]
                if num*y.denominator > den*query:
                    break
                i += 1
            r,t,_,_ = self.right_hull[i]
            best = max(best, p*r*(query + t*y.denominator))
        return self.factor*self.c*best/y.denominator

    def certify(self, lines):
        masks = [self.witness(line) for line in lines]
        # On an interval where output is affine, a ratio of any true line to
        # output is monotone or constant. The maximum is at an output contact
        # or the limiting slope; this covers all exact-hull breakpoints too.
        check(lines == hull(lines), "ordered active output")
        points = starts(lines)
        checks = [dict(x=str(x), exact_over_output=str(self.value(x)/at(lines,x))) for x in points]
        checks.append(dict(x="infinity",exact_over_output=str(F(self.maximum_slope,lines[-1][0]))))
        return dict(max_exact_over_output=str(max(F(r["exact_over_output"]) for r in checks)),
                    lower_certified=True, physical_word_masks=masks, support_checks=checks)


def cross_section(tmp, fixed, old):
    # One preselected seed across the 3A large and 3B ablation cells.
    configs = [(f,n,w,p) for n in (256,2048) for f,w,p in
               [("layer",4,.5),("er",4.0,.6),("ttsp",0,.6)]]
    configs += [("adversarial",n,0,0) for n in (4,8,14,16,32)]
    cases = []
    for family,size,param,p in configs:
        seed = 0
        trial = RESULTS / "trials" / f"{family}_{size}_{param}_{p}_{seed}.json"
        archive = json.loads(trial.read_text())
        info = archive["instance"]
        rng_seed = info["seed_offset"]+seed
        oracle = None
        if family == "adversarial":
            items,_,stages = adversary(size,rng_seed)
            nv,edges = expanded(stages)
            oracle = SerialOracle(items,stages)
        elif family == "er":
            nv,edges = fixed_degree_er(size,param,p,rng_seed)
        else:
            nv,edges = graph(family,size,param,p,rng_seed)
        path = write_graph(tmp,nv,edges)
        check(sha(path)==info["sha256"] and (nv,len(edges))==(info["V"],info["E"]),
              ("regenerated graph",trial.name))
        exact = None
        if family != "adversarial" or size <= 14:
            exact,_ = solve(fixed,path,"Exact","0")
        certificates = {}
        runs = []
        for e in PUBLISHED_EPS:
            lines,stats = solve(fixed,path,"FPTAS",e)
            replay,_ = solve(old,path,"FPTAS",e)
            if lines not in certificates:
                if oracle:
                    cert = oracle.certify(lines)
                    if exact is not None:
                        check(ratio(exact,lines)==F(cert["max_exact_over_output"]) and
                              ratio(lines,exact)<=1, "serial oracle vs physical Exact")
                else:
                    cert = dict(max_exact_over_output=str(ratio(exact,lines)),
                                lower_certified=ratio(lines,exact)<=1)
                certificates[lines] = cert
            cert = certificates[lines]
            check(cert["lower_certified"] and F(cert["max_exact_over_output"]) <= 1+F(e),
                  ("uniform approximation",family,size,e))
            historical = archive["methods"]["FPTAS"+e]
            runs.append(dict(eps=e,identical_to_snapshot_replay=(lines==replay),
                             identical_to_exact=(F(cert["max_exact_over_output"])==1),
                             archived_status=historical["status"], archived_ms=historical.get("ms"),
                             **cert, **stats))
        cases.append(dict(family=family,size=size,param=param,p_obs=p,seed=seed,seed_offset=info["seed_offset"],
                          V=nv,E=len(edges),graph_sha256=info["sha256"],in_3b=info["ablation"],
                          oracle=("exact physical envelope" if not oracle else
                                  "exact two-half canonical support and physical stage hulls"),
                          physical_Exact_width=len(exact) if exact else None,runs=runs))
    all_runs = [r for row in cases for r in row["runs"]]
    return dict(cases=cases,graphs=len(cases),runs=len(all_runs),uniform_passes=len(all_runs),
                exact_envelope_matches=sum(r["identical_to_exact"] for r in all_runs),
                snapshot_envelope_matches=sum(r["identical_to_snapshot_replay"] for r in all_runs),
                clock="single pinned CPU; solver kernel_ms excludes graph parsing and output",
                min_ms=min(r["kernel_ms"] for r in all_runs),max_ms=max(r["kernel_ms"] for r in all_runs))


def main():
    os.environ["OMP_NUM_THREADS"] = "1"
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(0)
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{cpu})
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    compilers = [ROOT.parent / s / "src/compiler.py" for s in ("synthesis","v2_synthesis")]
    compiler = next(path for path in compilers if path.is_file())
    with tempfile.TemporaryDirectory(prefix="r1_", dir=build) as scratch:
        tmp = Path(scratch)
        fixed,old,provenance = prepare(tmp)
        result = dict(host=platform.node(), kernel=platform.release(), pinned_cpu=cpu,
                      compiler=provenance,
                      sources={str(p.relative_to(ROOT)):sha(p) for p in
                               [ROOT/"src"/name for name in ("solver.cpp","verify_r1_regressions.py",
                                "reduction_detail.py","exact.py","instances.py")]})
        result["C1"] = c1(tmp,fixed,old,compiler)
        result["archive_3ab"] = archive_audit(tmp)
        result["M3"] = reductions()
        result["cross_section"] = cross_section(tmp,fixed,old)
        result.update(completed_utc=datetime.now(timezone.utc).isoformat(),status="passed",failures=0)
        report = tmp / "verification.json"
        report.write_text(json.dumps(result,indent=2)+"\n")
        report.replace(RESULTS/"regression_r1_verification.json")
    print(f"PASS, 0 failures, {result['cross_section']['runs']} stratified FPTAS runs", flush=True)


if __name__ == "__main__":
    main()

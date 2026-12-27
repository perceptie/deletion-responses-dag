"""Deterministic public-CLI regressions. All generated graphs and binaries are temporary."""
import argparse
import hashlib
import json
import os
import platform
import random
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from exact import Gap, hull, starts, thin, trace_oracle
from first_round import path_oracle
from instances import topological
from verify_r1_regressions import C1_LINES, F, at, check, reductions, solve, write_graph

ROOT = Path(__file__).resolve().parents[1]
FLAGS = ["-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror"]
SWAPPED = [(0, 2, 1), (2, 1, 1), (1, 4, 0), (1, 3, 0), (3, 4, 0), (0, 4, 0)]
SEED = 20261130
N_PERM = 12


def synthesis_src():
    unified = ROOT.parents[1] / "synthesis_and_treewidth" / "synthesis" / "src"
    if (unified / "compiler.py").is_file():
        return unified
    for name in ("v2_synthesis", "synthesis"):
        src = ROOT.parent / name / "src"
        if (src / "compiler.py").is_file():
            return src
    return None


def compiler_options():
    options = shlex.split(os.environ.get("CPPFLAGS", ""))
    if os.environ.get("BOOST_INCLUDEDIR"):
        options += ["-I", os.environ["BOOST_INCLUDEDIR"]]
    elif sys.platform == "darwin" and shutil.which("brew"):
        prefix = subprocess.run(["brew", "--prefix", "boost"], capture_output=True, text=True)
        include = Path(prefix.stdout.strip()) / "include"
        if prefix.returncode == 0 and include.is_dir():
            options += ["-I", str(include)]
    return options


def toolchain():
    options = compiler_options()
    candidates = [os.environ["CXX"]] if os.environ.get("CXX") else ["g++", "clang++"]
    for name in candidates:
        if shutil.which(name):
            probe = subprocess.run([name, "-std=c++17", *options, "-x", "c++", "-fsyntax-only", "-"],
                                   input="#include <boost/multiprecision/cpp_int.hpp>\nint main(){}\n",
                                   capture_output=True, text=True)
            if probe.returncode == 0:
                return name, options
    return None


def build(tmp, chain):
    name, options = chain
    for target in ("solver", "core_solver"):
        proc = subprocess.run([name, *FLAGS, *options, ROOT/"src"/(target+".cpp"), "-o", tmp/target],
                              capture_output=True, text=True)
        check(proc.returncode == 0 and not proc.stderr and not proc.stdout,
              f"{target} build: {proc.stderr or proc.stdout}")
    return dict(compiler=subprocess.check_output([name, "--version"], text=True).splitlines()[0],
                flags=FLAGS, diagnostics="", executables=2)


def relabel(edges, ids):
    return [(ids[u], ids[v], o) for u, v, o in edges]


def sorted_gap(n, edges):
    # The historical independent Python reference expects topological vertex IDs.
    n, edges = topological(n, edges)
    gap = Gap(n, edges)
    lines = gap.envelope(gap.maxima()[1])
    check(lines == trace_oracle(n, edges), "gap DP vs physical word counts")
    return lines


def ttsp():
    reference = ROOT/"src/fixtures/ttsp_482.graph"
    check(hashlib.sha256(reference.read_bytes()).hexdigest() ==
          "c5127cd6b49b382867934f7166d2e8a238692d66ab14dfc549ed9282b264ba02", "TTSP fixture hash")
    lines = reference.read_text().splitlines()
    n, m = map(int, lines[0].split())
    edges = [tuple(map(int,line.split())) for line in lines[1:]]
    check((n,m,len(edges)) == (482,826,826), "TTSP size")
    src = synthesis_src()
    if src:
        sys.path.insert(0, str(src))
        from compiler import compile_graph
        graph, _ = compile_graph(C1_LINES, "TTSP-Norm")
        regenerated = topological(graph.n, [(u,v,int(bool(o))) for u,v,o in graph.edges])
        check(regenerated == (n,edges), "regenerated TTSP vs fixture")
    return n, edges


def critical_tolerances(n):
    s, p = sum(C1_LINES[0]), C1_LINES[-1][0]
    phi = [(x-1)*p/(s+(x-1)*p) + (F(a,p)-F(a+b,s))/2
           for x,(a,b) in zip(starts(C1_LINES), C1_LINES, strict=True)]
    boundary = n*(phi[-1]-phi[0])**2
    shift = F(1, 10**120)
    return [boundary*(1-shift), boundary, boundary*(1+shift)]


def python_checks():
    for ids in ([0,1,2,3,4], [0,2,1,3,4]):
        edges = relabel(SWAPPED,ids)
        _, full, deleted = path_oracle(5,edges)
        lines = hull((full[w],deleted[w]) for w in full.keys() | deleted.keys())
        check(lines == sorted_gap(5,edges) == ((2,0),) and at(lines,F(2))==4, "five-vertex oracle")
    n, edges = ttsp()
    exact = sorted_gap(n,edges)
    check(exact==C1_LINES, "482-vertex gap DP and physical words")
    for eps in (F("1e-22"), F("1e-400")):
        check(thin(exact,eps/(4*n))==exact, "tiny rational tolerance")
    check([len(thin(exact,eps/(4*n))) for eps in critical_tolerances(n)]==[3,2,2], "boundary")
    cases = reductions()["cases"]
    first = cases[0]
    check((len(cases),first["remainder"],first["L_prime"],first["L"],first["decision"]) ==
          (7,1,"681248735","340624367","NO"), "Theorem 4 remainder")
    print("PASS Python: both five-vertex encodings give 2x (value 4 at x=2); "
          "482 vertices / 826 edges, 3 exact lines, critical widths 3/2/2; 7 threshold checks")


def reject(args, message):
    proc = subprocess.run(args, text=True, capture_output=True, timeout=10)
    check(proc.returncode == 2 and message in proc.stderr, (args[2:], proc.returncode, proc.stderr))
    return dict(exit_code=proc.returncode, stderr=proc.stderr.strip())


def fixtures(affine):
    # Mandatory observed prefix/suffix force witness reconstruction on both sides.
    # Four observed cut edges, plus a disjoint four-label path to be trimmed.
    edges = [(0,1,1), (1,2,0), (1,3,0), (4,6,0), (5,6,0), (6,10,1),
             (2,4,1), (3,4,1), (2,5,1), (3,5,1),
             (0,7,1), (7,8,1), (8,9,1), (9,10,1)]
    if affine:
        edges.append((1,6,0))
    return 11, edges


def check_permutations(tmp, solver, core):
    cases = []
    for affine in (True, False):
        mode = "affine" if affine else "const"
        n, edges = fixtures(affine)
        expected = ((1,4),) if affine else ((0,4), (1,0))
        check(sorted_gap(n,edges) == expected, mode)
        rng = random.Random(SEED)
        seen = set()
        metrics = None
        for i in range(N_PERM + 1):
            ids = list(range(1,n-1))
            if i:
                rng.shuffle(ids)
            check(tuple(ids) not in seen, "duplicate permutation")
            seen.add(tuple(ids))
            path = write_graph(tmp, n, relabel(edges, [0,*ids,n-1]))
            for method, eps in [("Exact","0"), ("GapDAG","0"), ("FPTAS","0.1")]:
                check(solve(solver,path,method,eps)[0] == expected, (mode, i, method))
            out = subprocess.check_output([core, path, mode, "4"], text=True, timeout=10).split()
            fixed = [int(out[k]) for k in (0,1,2,3,7,8,9,10)]
            check(len(out)==12 and fixed[0]==fixed[-1]==1 and fixed[-2]==1, (mode, i, fixed))
            check(fixed[4:6] == [11 if affine else 10, 8], ("physical core size", fixed))
            if metrics is None:
                metrics = fixed
            check(fixed == metrics, ("invariance", mode, i))
        cases.append(dict(mode=mode, seed=SEED, labelled_graphs=len(seen),
                          random_permutations=N_PERM, solver_checks=3*len(seen),
                          valid_core_certificates=len(seen), hull=expected,
                          A=metrics[1], Z=metrics[2], B=metrics[3], core_edges=metrics[4],
                          core_vertices=metrics[5], deleted=metrics[6]))
    return cases


def cpp_checks(tmp, solver, core):
    counter = []
    for ids in ([0,1,2,3,4], [0,2,1,3,4]):
        graph = write_graph(tmp, 5, relabel(SWAPPED, ids))
        for method, eps in [("BruteForce","0"), ("Exact","0"), ("FPTAS","0.1")]:
            lines, _ = solve(solver,graph,method,eps)
            check(lines == ((2,0),) and at(lines,2)==4, (method, ids))
            counter.append(dict(ids=ids, method=method, tolerance=eps, lines=lines, at_2=4))
    permutations = check_permutations(tmp,solver,core)
    bad_graphs = [
        ("2 2\n0 1 1\n1 0 0", "directed cycle"),
        ("4 4\n0 1 0\n1 2 1\n2 0 0\n2 3 0", "directed cycle"),
        ("", "header"), ("1 0", "header"), ("2 -1", "header"),
        ("2 1\n0 1", "edge"), ("2 1\n-1 1 1", "edge"), ("2 1\n0 2 1", "edge"),
        ("2 1\n1 0 2", "edge"), ("2 1\n0 0 1", "edge"), ("2 0", "source-to-sink"),
        ("2 1\n0 1 0\n1", "unexpected data"),
    ]
    for data, detail in bad_graphs:
        graph.write_text(data)
        reject([solver,graph,"Exact","0",tmp/"unused"], detail)
        reject([core,graph,"const","4"], detail)
    n, edges = ttsp()
    graph = write_graph(tmp,n,edges)
    digest = hashlib.sha256(graph.read_bytes()).hexdigest()
    check(digest=="c5127cd6b49b382867934f7166d2e8a238692d66ab14dfc549ed9282b264ba02", "TTSP hash")
    mode_errors = {}
    for name in ("Exact","GapDAG","Pareto","NoPrune","CycleBound","BruteForce"):
        mode_errors[f"{name} 0.1"] = reject([solver,graph,name,"0.1",tmp/"unused"],
                                            "tolerance must be 0 except for FPTAS")
    mode_errors["Foo 0"] = reject([solver,graph,"Foo","0",tmp/"unused"], "unknown method")
    invalid = ("0", "-1", "1/0", "0/7", ".", "1e", "1e+", "1.2.3", "2/3/4", "1xyz", "nan")
    for token in invalid:
        reject([solver,graph,"FPTAS",token,tmp/"unused"], "invalid tolerance")
    for method, eps in [("Exact","0"), ("FPTAS","1e-22"), ("FPTAS","1e-400")]:
        check(solve(solver,graph,method,eps)[0]==C1_LINES, (method,eps))
    widths = []
    for eps in critical_tolerances(n):
        widths.append(len(solve(solver,graph,"FPTAS",str(eps))[0]))
    check(widths==[3,2,2], ("critical tolerance", widths))
    return dict(five_vertex=counter, permutations=permutations, cycle_rejections=4,
                other_graph_rejections=(len(bad_graphs)-2)*2, method_tolerance_rejections=6, mode_errors=mode_errors,
                unknown_mode_rejections=1, malformed_FPTAS_rejections=len(invalid),
                ttsp=dict(vertices=n, edges=len(edges), graph_sha256=digest, exact_width=3,
                          fptas_widths={"1e-22":3,"1e-400":3}, critical_tolerances=[str(x) for x in critical_tolerances(n)], critical_widths=widths))


def run(tmp, chain):
    provenance = build(tmp, chain)
    return dict(build=provenance, **cpp_checks(tmp,tmp/"solver",tmp/"core_solver"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="save evidence to this file")
    parser.add_argument("--verify",action="store_true",help="allow Python-only replay when C++ is unavailable")
    options = parser.parse_args()
    python_checks()
    chain = toolchain()
    if not chain and options.verify and not options.report:
        print("C++ compiler or Boost unavailable; Python replay passed, 0 failures")
        return
    if not chain:
        raise SystemExit("C++17 compiler and Boost headers required for C++ regressions")
    with tempfile.TemporaryDirectory(prefix="dag_r2_") as scratch:
        result = run(Path(scratch),chain)
    result.update(host=platform.node(), kernel=platform.release(),
                  affinity=sorted(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None,
                  omp_num_threads=os.environ.get("OMP_NUM_THREADS"), status="passed", failures=0)
    result["sources_sha256"] = {name:hashlib.sha256((ROOT/"src"/name).read_bytes()).hexdigest()
                                for name in ("solver.cpp","core_solver.cpp","verify_r2_regressions.py")}
    if options.report:
        options.report.write_text(json.dumps(result, indent=2)+"\n")
    print("PASS: 6 five-vertex runs; 78 permuted/baseline hulls; 26 valid core certificates;"
          " 4 cycle and 20 other input rejections; 18 method/tolerance rejections;"
          " TTSP widths 3/3/3; critical widths 3/2/2; 0 failures")


if __name__ == "__main__":
    main()

# Path ambiguity in directed acyclic networks under a shared deletion budget

[Zixi Wang](https://orcid.org/0009-0005-0050-1598) and [Weimin Wu](https://orcid.org/0000-0002-1958-1920), The State Key Laboratory of Industrial Control Technology, Institute of Cyber-Systems and Control, Zhejiang University, Hangzhou 310027, China

[Supplementary material](supplementary/Supplementary_Material.pdf) · [Figures and sources](figures/) · [Paired comparisons](analysis/) · [Additional analyses](additional_analysis/) · [Archived measurements](https://github.com/perceptie/deletion-responses-dag/releases/tag/v1.0.0)

Two sensors can distinguish six routes better in one layout than in another, both with and without a missed detection. Append the same fork to both layouts, allow one loss over the whole route, and the ranking reverses. The [first diagram](figures/assets/fig01_switch.pdf) shows the six traces. The [construction check](analysis/check_constructions.py) enumerates the records.

We study which comparisons survive an extension, how hard it is to decide a reversal, how large a graph can be needed to represent the answers and how many prefix records must be kept if the continuation is unknown. The repository contains the solvers, finite certificates and synthetic networks used to answer these questions.

## Run the checks

Use Python 3.9 or later with assertions enabled. The following commands run offline from the repository root and leave the saved results intact.

```sh
python3 -B verify_artifact.py --light
python3 -B analysis/placement.py
python3 -B analysis/continuations.py
python3 -B analysis/check_constructions.py
python3 -B analysis/check_structures.py
python3 -B analysis/check_four.py
python3 -B analysis/check_ranges.py
python3 -B analysis/check_decisions.py
python3 -B analysis/check_capacity.py --retrace
python3 -B analysis/check_grid.py
python3 -B additional_analysis/replay.py .
```

The first command checks the stored results available in Git, the source list, Python syntax and selected mathematical certificates. It omits the replay that needs the large compressed hull file. The next nine commands recompute the three tables in [analysis](analysis/), check the small examples, extremal constructions and structural proofs, and directly enumerate the 65,780 paths of the Fig. 8(a), column 12 example. The [decision check](analysis/check_decisions.py) runs 32 searches over extensions on all 16 two-bit Boolean relations and 30 fixed-fork tests on the nonempty ones (Supplement B.4). It also enumerates deletion outcomes for 300 silent or single-sensor extensions (Supplement A.3). `analysis/check_capacity.py --retrace` rebuilds 304 graph constructions and the forward and reverse tap weights used for the prefix-capacity bounds (omit `--retrace` to use saved weights). The final command runs the nine additional untimed checks in [additional_analysis](additional_analysis/), verifying 4,334 archived inputs and reproducing `corridor_optima.tsv` and `extension_choices.tsv` byte for byte. This repository contains the calculation, additional analysis, and figure code cited in Supplement F.1. Use the PDF linked at the top of this page for the accompanying supplement.

### What the comparisons measure

The analysis uses 720 pairs of equal-budget layouts, 360 on grids and 360 on serial corridors. It reuses the recorded inputs without retiming the solvers. A strict reversal means that two common extensions give opposite strict rankings.

- With at most two losses, 67 grid pairs and no corridor pairs admit a reversal. Comparing zero and two losses identifies all 67 in this sample. The unweighted and weighted two-loss queries give opposite rankings on 19 pairs.
- Restricting the extension to one added sensor leaves 18 of the 67 reversals. The fixed fork in Fig. 1 detects 17. An independent [path enumeration](analysis/check_grid.py) reconstructs the remaining pair from the plain grid in Fig. 8(a), column 12.
- Even the three separate allowances miss an endpoint of the attainable interval in 121 pairs. [continuations.csv](analysis/continuations.csv) supplies exact rational endpoints and integer directions for both radii. The last two columns include bypasses.
- At one loss, neither measured layout uniquely identifies every path on any of the 360 corridors. Reallocating the same budget succeeds in all 264 feasible trials. [corridors.csv](analysis/corridors.csv) gives the thresholds and layout hashes.

### Locate the evidence

| Directory | Contents |
| --- | --- |
| [auditing_and_multideletion](auditing_and_multideletion/) | Exact and approximate solvers, ordered small graphs, recognition, prefix summaries, series–parallel and two-loss benchmarks |
| [synthesis_and_treewidth](synthesis_and_treewidth/) | Realizations, minimum-depth and frontier checks, shared constructions and elimination orders |
| [certificates](certificates/) | Context tests, encodings, addition circuits, integer inequalities, growth recurrences, residue dictionaries and planar examples |
| [corridor_case_study](corridor_case_study/) | Generator with master seed 20261206, all 4,320 synthetic deployments and their measured outputs |
| [analysis](analysis/) | Untimed comparisons, corrections and independent construction checks |
| [additional_analysis](additional_analysis/) | Nine additional untimed verification scripts and exact corridor placement tables (`corridor_optima.tsv`, `extension_choices.tsv`) |
| [figures](figures/) | Fifteen vector PDFs (Figs. 1–8 and SF1–SF7), offline Python/TikZ/PGFPlots generators, frozen inputs and verification scripts |

### Full replay of the original measurements

[Release v1.0.0](https://github.com/perceptie/deletion-responses-dag/releases/tag/v1.0.0) preserves the original archive and an earlier supplement. The ZIP predates the additional analyses and new figures. It includes two files too large for ordinary Git storage, `paired_hulls.jsonl.gz` for 9,237 pairs of one-loss envelopes and `empty_costs.bin.gz` for the dense prefix enumeration. Download `deletion-responses-dag-artifact-v1.0.zip` and check its SHA-256 against `b34ef8ecbcdfe507e4c3da14b2ca7c15f509f203b9de8319453d7171c9aa0c99`. Extract it in an empty directory outside the checkout. Run these commands at the extracted root.

```sh
python3 -B seal.py verify
python3 -B verify_artifact.py
```

The manifest covers 9,510 files. These checks validate archived outputs and replay the paired envelopes. They do not repeat the timed runs or exhaustively regenerate all the finite searches.

## Rebuild the figures

See [figure dependencies and verification details](figures/README.md). From the repository root, choose a fresh output directory outside `figures/` and run:

```sh
python3 -B figures/checks/verify_inputs.py
python3 -B figures/build.py --trace --out /tmp/deletion-responses-rebuilt
python3 -B figures/checks/verify.py /tmp/deletion-responses-rebuilt
```

The first command verifies the 12 frozen input tables and recomputes all eight data extracts in `figures/AMC/data/`. The second compiles all 15 vector PDFs (Figs. 1–8 and SF1–SF7) and 300 dpi PNG previews via pdfLaTeX/TikZ/PGFPlots, exporting generated TeX sources to `trace/`. The third compares all 30 rebuilt files against `figures/checks/reference.sha256` (byte-for-byte identity depends on TeX Live and font versions). The 15 compiled vector PDFs are also stored in [figures/assets](figures/assets/).

## Recompute from source

Use the Git checkout for new runs. It corrects newline handling in two launch scripts from the original release and runs the bounded-width check after the dictionary search and topology build have both finished. To create an isolated copy, run `python3 -B verify_artifact.py --part sources`, then execute this Python snippet from the checkout for each new working directory. The example stops if `timing-run` already exists.

```python
import json
import shutil
from pathlib import Path

dest = Path("timing-run")
dest.mkdir()
for name in json.loads(Path("replay_inputs.json").read_text())["replay_inputs"]:
    target = dest / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(name, target)
```

### Synthesis without CPU pinning

Run from the root of the 129-file copy for a correctness check. Timings on a different host should be kept separate from the original measurements.

```sh
cd synthesis_and_treewidth/synthesis
python3 -B synthesis_portable.py recompute . --jobs 4
python3 -B synthesis_portable.py summary .
python3 -B src/frontiers.py
python3 -B src/report.py
python3 -B src/examples_and_timing.py
```

### Linux timing runs

The reference host used two Xeon Platinum 8280L processors, 56 physical cores, 112 logical CPUs, 125.5 GiB of RAM, Ubuntu 24.04.2, GNU g++ 13.3.0, Boost 1.83 and Python 3.12.3. Builds use C++17 with `-O3 -Wall -Wextra -Werror`. The scripts use GNU time, timeout, prlimit and taskset.

[run_fresh.sh](run_fresh.sh) makes a new tree under `replays/` for the original CPU assignments. Its hardware manifest and final checks assume the reference host, including its compiler, Python and Boost versions, CPU count and sibling mapping. The root `preflight.json` is produced by that wrapper. Keep those checks intact when testing the archived measurements.

#### Other Linux hosts

Use the following Bash commands in a separate, fresh 129-file tree. They follow Supplement F.2, including postprocessing. Both suite build scripts require **g++ 13.3.0**. Use Python 3.12 with assertions enabled, Boost headers under `/usr/include` and the tools listed above. Keep enough storage for temporary files, including a dense array of about 4.1 GiB. Run any `--smoke` test in a different copy because the road driver skips existing results.

Select CPUs from your allowed affinity mask, one logical CPU per physical core. Set `CORES` to a Linux CPU list of 1 to 48 entries, for example `CORES=0-3` only if these CPUs meet those conditions. Use a dedicated Bash session. The first block sets `N` from the resulting mask and keeps both audit pools within it. The measurements are sequential across suites. The certificate tasks run in order, so `bounded_verify.py` runs in the last stage after both `digit_search.json` and `graph_checks` exist.

```bash
# Run in Bash from a fresh 129-file copy, with CORES already set.
set -euo pipefail
unset VERIFY_LIGHT
export LC_ALL=C CXX=g++ PYTHONDONTWRITEBYTECODE=1
python3 -B -c '
import json
from pathlib import Path
listed = set(json.loads(Path("replay_inputs.json").read_text())["replay_inputs"])
present = {p.as_posix() for p in Path(".").rglob("*") if p.is_file()}
if present != listed:
    raise SystemExit("Use a new copy with only the files in replay_inputs.json")'
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
pinned() { taskset -c "$CORES" "$@"; }
N=$(pinned python3 -B -c '
import os
from pathlib import Path
cpus = sorted(os.sched_getaffinity(0))
def core(i):
    base = Path(f"/sys/devices/system/cpu/cpu{i}/topology")
    return tuple((base/key).read_text() for key in ("physical_package_id", "core_id"))
if not __debug__ or not 1 <= len(cpus) <= 48 or len(set(map(core, cpus))) != len(cpus):
    raise SystemExit("Enable assertions and select 1 to 48 distinct physical cores")
print(len(cpus))')
FIRST=$(pinned python3 -B -c 'import os; print(min(os.sched_getaffinity(0)))')
export AUDIT_THREADS="$N" CORE_THREADS="$N" AUDIT_LIMIT_MIB=768
export AUDIT_WORKERS="$N" AUDIT_VERIFY_WORKERS="$N"
test ! -e local-environment.txt
{
    date -u
    printf 'requested CPUs %s, worker count %s\n' "$CORES" "$N"
    pinned python3 -B -c 'import os; print(sorted(os.sched_getaffinity(0)))'
    g++ -dumpfullversion
    python3 -V
    grep '^#define BOOST_VERSION ' /usr/include/boost/version.hpp
    lscpu
} > local-environment.txt
bash run_existing.sh build

(
    cd synthesis_and_treewidth/synthesis
    mkdir -p results
    pinned python3 -B synthesis_portable.py suite . --jobs "$N"
    for tool in frontiers report examples_and_timing; do
        taskset -c "$FIRST" python3 -B "src/$tool.py"
    done
)
(cd synthesis_and_treewidth/treewidth && pinned python3 -B src/run.py C --jobs "$N")
(cd auditing_and_multideletion/envdp && pinned python3 -B src/run.py A B --jobs "$N")
(
    cd auditing_and_multideletion/auditing
    export TMPDIR="$PWD/build"
    pinned python3 -B src/portable_benchmark.py manifest
    pinned python3 -B src/portable_benchmark.py benchmark.py --jobs "$N"
    pinned python3 -B src/portable_benchmark.py core_bench.py --jobs "$N"
    pinned python3 -B src/suite1.py
    pinned python3 -B src/dense_check.py
    pinned python3 -B src/structural_detail.py
    pinned python3 -B src/portable_benchmark.py reductions --jobs "$N"
    pinned python3 -B src/literal_reduction.py
    taskset -c "$FIRST" build/frontier
    taskset -c "$FIRST" python3 -B src/verify_r2_regressions.py --report results/solver_regressions.json
    pinned python3 -B src/report.py
)
for part in context codec circuits finite dense dictionary topology grammar; do
    taskset -c "$FIRST" bash certificates/run.sh "$part"
done
pinned python3 -B corridor_case_study/bench.py
taskset -c "$FIRST" python3 -B corridor_case_study/tables.py
```

Continue at the same directory in the same shell. Rebuild the 3A pairs, compute the TW, SP and R2 summaries, then verify the six components, summary statistics and 49 deterministic fingerprints. Keep any terminal log outside the measured directory. When all checks pass, the last two commands seal and verify the new files. A seal alone checks file integrity.

```bash
pinned python3 -B auditing_and_multideletion/auditing/replay_pairs.py --generate
(cd synthesis_and_treewidth/treewidth/src && python3 -B -c 'import summarize; summarize.suite_c()')
(cd auditing_and_multideletion/envdp/src && python3 -B -c 'import summarize; summarize.suite_a(); summarize.suite_b()')
for part in sources synthesis auditing envdp certificates corridor; do
    python3 -B verify_artifact.py --part "$part" --output "verification-$part.json"
done
python3 -B -c 'import summary_checks as s; print(s.audit(), s.flagship())'
python3 -B -c 'from pathlib import Path; import baseline; print(baseline.check(Path.cwd()))'
python3 -B seal.py write
python3 -B seal.py verify
```

The new environment is recorded in `local-environment.txt` and the suite manifests. Keep the root `hardware.py` and the unqualified `verify_artifact.py` checks for the reference configuration, since they use its processor assignments or hardware assertions. Timeouts and memory limits can change completion counts and invalidate a comparison with the reference. Investigate any failed verification before reporting results. A different machine or execution schedule gives new timings.

## License

Released under the [MIT License](LICENSE).

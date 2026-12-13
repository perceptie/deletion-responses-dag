# Path ambiguity in directed acyclic networks under a shared deletion budget

[Zixi Wang](https://orcid.org/0009-0005-0050-1598) and [Weimin Wu](https://orcid.org/0000-0002-1958-1920), Zhejiang University

[Supplementary material on the main branch](https://github.com/perceptie/deletion-responses-dag/blob/main/supplementary/Supplementary_Material.pdf) · [Figures and sources](figures/) · [Paired comparisons](analysis/) · [Archived measurements](https://github.com/perceptie/deletion-responses-dag/releases/tag/v1.0.0)

Two sensors can distinguish six routes better in one layout than in another, both with and without a missed detection. Append the same fork to both layouts, allow one loss over the whole route, and the ranking reverses. The [first diagram](figures/assets/fig01_switch.pdf) shows the six traces. The [construction check](analysis/check_constructions.py) enumerates the records.

We study which comparisons survive an extension, how large a graph can be needed to represent the answers and how many prefix records must be kept if the continuation is unknown. The repository contains the solvers, finite certificates and synthetic networks used to answer these questions.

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
python3 -B analysis/check_capacity.py --retrace
```

The first command checks the stored results available in Git, the source list, Python syntax and selected mathematical certificates. It omits the replay that needs the large compressed hull file. The remaining commands recompute the three tables in [analysis](analysis/), check the small examples and extremal constructions, and replay structural checks from the supplement. The last command rebuilds 304 graph constructions and the forward and reverse tap weights used for the prefix-capacity bounds. Omit `--retrace` to check the rates using saved weights. This commit fixes the source code, data, analysis and editable figures cited in Supplement F.1. The PDF inside this commit is from an earlier revision. Use the PDF linked at the top of this page for the text accompanying these calculations.

### What the comparisons measure

The analysis uses 720 pairs of equal-budget layouts, 360 on grids and 360 on serial corridors. It reuses the recorded inputs without retiming the solvers. A strict reversal means that two common extensions give opposite strict rankings.

- With at most two losses, 67 grid pairs and no corridor pairs admit a reversal. Comparing zero and two losses identifies all 67 in this sample. The unweighted and weighted two-loss queries give opposite rankings on 19 pairs.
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
| [figures](figures/) | Six editable PowerPoint diagrams, nine SVG plots, fifteen PDF exports and two build scripts |

### Full replay of the original measurements

[Release v1.0.0](https://github.com/perceptie/deletion-responses-dag/releases/tag/v1.0.0) preserves the original archive and an earlier supplement. The ZIP predates the additional analyses and new figures. It includes two files too large for ordinary Git storage, `paired_hulls.jsonl.gz` for 9,237 pairs of one-loss envelopes and `empty_costs.bin.gz` for the dense prefix enumeration. Download `deletion-responses-dag-artifact-v1.0.zip` and check its SHA-256 against `b34ef8ecbcdfe507e4c3da14b2ca7c15f509f203b9de8319453d7171c9aa0c99`. Extract it in an empty directory outside the checkout. Run these commands at the extracted root.

```sh
python3 -B seal.py verify
python3 -B verify_artifact.py
```

The manifest covers 9,510 files. These checks validate archived outputs and replay the paired envelopes. They do not repeat the timed runs or exhaustively regenerate all the finite searches.

## Rebuild the figures

See [figure dependencies and fonts](figures/README.md). From the checkout, write regenerated files to a separate folder.

```sh
export FIG_OUT_DIR="$(mktemp -d)"
python3 -B figures/source/build_data_figures.py
python3 -B figures/source/build_pptx_figures.py
```

The native PowerPoint diagrams are Figs. 1, 2, 5, 7, SF1 and SF2. LibreOffice can export the slides to PDF automatically. The remaining figures are computed directly from the measurements, paired tables and mathematical formulas.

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

[run_fresh.sh](run_fresh.sh) creates a clean tree in `replays/` and uses the original CPU assignments. Its final baseline checks assume the reference hardware and compiler. On other hosts follow Supplement F.2 on a new 129-file copy. Choose a Linux CPU list `CORES` containing one logical CPU per selected physical core and a worker count `N` equal to the number selected. The road driver skips existing results.

1. Set `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and `NUMEXPR_NUM_THREADS` to 1. Run `bash run_existing.sh build` in the clean root.
2. For 2A–2D, in `synthesis_and_treewidth/synthesis`, create `results/` and use `taskset -c "$CORES" python3 -B synthesis_portable.py suite . --jobs "$N"`. Run the three `src/` scripts listed above.
3. With at most 48 workers, run `python3 -B src/run.py C --jobs "$N"` in `synthesis_and_treewidth/treewidth` and `python3 -B src/run.py A B --jobs "$N"` in `auditing_and_multideletion/envdp` within the selected CPU mask.
4. For 3A–3D, in `auditing_and_multideletion/auditing`, export `AUDIT_THREADS`, `CORE_THREADS`, `AUDIT_WORKERS` and `AUDIT_VERIFY_WORKERS` with value `$N`. Run the individual commands in the audit branch of [run_existing.sh](run_existing.sh) in order, adapting all CPU pins and `--jobs` arguments. The wrapper itself sets the four variables to 32. This includes the manifest, benchmarks, reductions, independent checks and reports.
5. Run `bash certificates/run.sh PART` from the clean root for each of `context`, `codec`, `circuits`, `finite`, `dense`, `dictionary`, `topology` and `grammar` in order. The last stage runs `bounded_verify.py`, which needs both `digit_search.json` and the local `graph_checks` executable.
6. Use `taskset -c "$CORES" python3 -B corridor_case_study/bench.py` followed by `python3 -B corridor_case_study/tables.py`. Use a separate fresh directory for a preliminary `--smoke` run.
7. See the final steps of [run_fresh.sh](run_fresh.sh) for paired hull generation, summaries and host-specific verification.

## Software and figures

OpenAI Codex (GPT-6) and Google Antigravity (Gemini 4) assisted with implementation and debugging. Codex also assisted with mathematical checks, placement analyses and figure scripts. The calculations and verification commands run without model calls.

Released under the [MIT License](LICENSE).

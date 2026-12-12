# Deletion responses and path ambiguity in directed acyclic networks

[Zixi Wang](https://orcid.org/0009-0005-0050-1598) and [Weimin Wu](https://orcid.org/0000-0002-1958-1920), Zhejiang University

Which routes could have produced a sensor log if some detections were lost? Extending a route can change which log has the most explanations. This repository contains the algorithms, proofs, measurements and examples for studying that change and for choosing which edges to monitor.

[Current supplementary material](supplementary/Supplementary_Material.pdf) · [Editable figures](figures/assets/) · [Placement analysis](analysis/) · [Original archived measurements](https://github.com/perceptie/deletion-responses-dag/releases/tag/v1.0.0)

The Git checkout contains the revised supplement and figure sources along with the placement analysis. Release v1.0.0 retains the original measurements and an earlier supplement. Use the PDF linked above for the current theorem and table numbers. The [analysis and figure snapshot](https://github.com/perceptie/deletion-responses-dag/tree/60dd2648b7cdb93f86b8bffc4797a5ccda8dbb4b) is pinned in Supplement F.1.

## Directory Layout

- `synthesis_and_treewidth/`: Inverse synthesis benchmarks (Suites 2A--2D), exact frontier rays, and block-shared / constant-treewidth collapse benchmarks (Suite TW) with elimination-order certificates.
- `auditing_and_multideletion/`: Forward auditing benchmarks (Suites 3A--3D), series--parallel tree evaluator `SP-EnvDP` (Suite SP), and two-deletion exact/FPTAS auditing (Suite R2).
- `certificates/`: Deterministic Python and C++17 proof certificates (context congruence, Wheatstone uniqueness, zero-join codec, 20,415 path-norm prefix inequalities, rank 1--10 binary-adder searches, 304-letter mod-360 TTSP grammar, width 6--10 residue dictionaries, finite budget enumerations through B=75, and planar Collatz--Wielandt / K_{3,3} witnesses).
- `corridor_case_study/`: Synthetic urban arterial-grid (G1) and highway series--parallel corridor (G2) generator (`models.py`, master seed `20261206`), benchmark driver (`bench.py`), all 4,320 per-instance compressed JSON records (`results/`), and aggregated CSV tables.
- `analysis/` runs the paired comparisons and reconstructs correcting layouts from the original inputs without retiming the solvers.
- `figures/` *(Git repository)*: Native editable PPTX mechanism diagrams, SVG/PDF data figures, and portable Python generation scripts.
- `supplementary/` *(Git repository)*: Companion Supplementary Material PDF (`Supplementary_Material.pdf`).

## Complete Sealed Release Archive

Two compressed data files exceed GitHub's 100 MB single-file Git limit and are hosted in [GitHub Release v1.0.0](https://github.com/perceptie/deletion-responses-dag/releases/tag/v1.0.0):

- `auditing_and_multideletion/auditing/results/paired_hulls.jsonl.gz` (1.3 GB, 9,237 exact/approximate paired integer convex hulls)
- `certificates/round2_probeB_ttsp_hierarchy/empty_costs.bin.gz` (157 MB, finite-budget DP binary table)

All other C++17 solvers, Python drivers, mathematical certificates, summary tables, all 4,320 road-network deployments, figure sources (`figures/`), and the Companion Supplementary Material (`supplementary/Supplementary_Material.pdf`) are included directly in this Git repository.

### Verification in a clone

Use Python 3.9 or later with assertions enabled. The first command checks the archived results available in Git and parses the Python files required for fresh runs. The second checks both derived CSVs and the 264 feasible trials, including their layout hashes.

```bash
python3 -B verify_artifact.py --light
python3 -B analysis/placement.py
```

For just the finite certificate checks from Tables S9–S12, use `python3 -B certificates/reference_verify.py proofs`. The binary-adder search checks the three-deletion formula through rank ten. Section D proves the formula at every rank.

To run the complete manifest and full hull-replay audit (including all 9,237 paired hulls), download `deletion-responses-dag-artifact-v1.0.zip` from [Release v1.0.0](https://github.com/perceptie/deletion-responses-dag/releases/tag/v1.0.0), check its SHA-256 against `b34ef8ecbcdfe507e4c3da14b2ca7c15f509f203b9de8319453d7171c9aa0c99`, unpack it outside the clone and run the following commands from the unpacked root.

```bash
python3 -B seal.py verify
python3 -B verify_artifact.py
```

## Reproducing Figures

Five editable PowerPoint diagrams (1, 2, 4, 7 and SF1) and seven quantitative plots (3, 5, 6, 8 and SF2–SF4) are supplied with twelve PDF exports. Use NumPy and Matplotlib for the plots, and python-pptx and lxml for the diagrams. The scripts use Times New Roman and STIX. If LibreOffice is on the path, the diagram script exports the slides to PDF automatically. Otherwise export them from PowerPoint.

```bash
python3 -B figures/source/build_data_figures.py
python3 -B figures/source/build_pptx_figures.py
```

Set `FIG_OUT_DIR` to keep regenerated files separate from `figures/assets/`. For data plots, `ARTIFACT_DIR` selects the measurement tree and `ANALYSIS_DIR` selects the derived tables. By default both come from the clone. `FIG_FONT_DIR` can point to a directory containing the Times New Roman font files for Impress.

## Fresh source checks

Run `python3 -B verify_artifact.py --part sources` in the clone. The original release still serves as the measurement archive. For new runs, use the Git sources, which correct newline escaping in the synthesis and hardware launchers. Do not replace files inside an unpacked release.

Copy just the 129 paths in `replay_inputs.json` to a new directory, preserving their relative paths (Supplement F.2). To check the synthesis computations without CPU affinity on a workstation, run the following in that clean directory. It needs no existing results. Recorded times from this check are unsuitable for comparisons with the pinned experiments.

```sh
cd synthesis_and_treewidth/synthesis
python3 -B synthesis_portable.py recompute . --jobs 4
python3 -B synthesis_portable.py summary .
python3 -B src/frontiers.py
python3 -B src/report.py
python3 -B src/examples_and_timing.py
```

## Full Timing Regeneration from Source (Linux)

Original timing measurements were collected on a dual-socket Intel Xeon Platinum 8280L Linux workstation (56 physical cores, 112 logical CPUs, 125.5 GiB RAM, Ubuntu 24.04.2, GNU `g++` 13.3.0 with `-std=c++17 -O3 -Wall -Wextra -Werror`, Boost 1.83, Python 3.12.3).

Use a separate Linux source tree with GNU `g++` 13.3.0, Boost 1.83, Python 3.12, GNU `time`, `timeout`, `prlimit` and `taskset`. The build scripts check the compiler version.

1. Copy only the source files listed in `replay_inputs.json` into a clean source-only working directory (preserving archived outputs, since `corridor_case_study/bench.py` skips existing per-instance result files).
2. Build all C++17 solvers:
   ```bash
   bash run_existing.sh build
   ```
3. Run individual suites with your chosen worker count `N`:
   - **Synthesis (Suites 2A--2D):** inside `synthesis_and_treewidth/synthesis/`, run:
     ```bash
     mkdir -p results
     taskset -c <CORES> python3 -B synthesis_portable.py suite . --jobs N
     python3 -B src/frontiers.py
     python3 -B src/report.py
     python3 -B src/examples_and_timing.py
     ```
     where `<CORES>` lists exactly `N` pinned CPUs.
   - **Treewidth (Suite TW) & SP / r=2 (Suites SP, R2):** with `1 <= N <= 48` and at least `N` distinct physical cores in the Linux affinity mask:
     ```bash
     (cd synthesis_and_treewidth/treewidth && python3 -B src/run.py C --jobs N)
     (cd auditing_and_multideletion/envdp && python3 -B src/run.py A B --jobs N)
     ```
   - **Auditing (Suites 3A--3D):** inside `auditing_and_multideletion/auditing/`, export `AUDIT_THREADS=N` and `CORE_THREADS=N`, run `python3 -B src/portable_benchmark.py` for `manifest`, `benchmark.py --jobs N`, `core_bench.py --jobs N`, and `reductions --jobs N`, followed by the auxiliary checks in `run_existing.sh` (`audit` target).
   - **Certificates:** run `bash certificates/run.sh <part>` in order for `context`, `codec`, `circuits`, `finite`, `dense`, `dictionary`, `topology`, and `grammar`.
   - **Urban Road Case Study (C1--C3):** run `taskset -c <physical-core-list> python3 -B corridor_case_study/bench.py` (or `--smoke` for a quick check) followed by `python3 -B corridor_case_study/tables.py`.

## Software and figures

The revised diagrams use editable PowerPoint shapes. The data plots are computed from the stored measurements, the placement tables and the stated mathematical bounds. OpenAI Codex (GPT-6) assisted with analysis code, proof checks and figure scripts. OpenAI Codex and Google Antigravity assisted with earlier software development and debugging. The verification commands above work offline without AI services.

## License

Released under the [MIT License](LICENSE).

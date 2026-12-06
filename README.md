# Deletion Responses in Directed Acyclic Networks

Official code, mathematical proof certificates, computational benchmarks, figure sources, and companion supplementary material for:

> **Deletion Responses in Directed Acyclic Networks: Context Congruence, Treewidth Phase Laws, Extremal Inversion, and Exact Capacity**  
> Zixi Wang and Weimin Wu  
> State Key Laboratory of Industrial Control Technology, Institute of Cyber-Systems and Control, Zhejiang University, Hangzhou 310027, China

Repository: https://github.com/perceptie/deletion-responses-dag  
Full Reproduction Artifact Release: https://github.com/perceptie/deletion-responses-dag/releases/tag/v1.0.0

## Directory Layout

- `synthesis_and_treewidth/`: Inverse synthesis benchmarks (Suites 2A--2D), exact frontier rays, and block-shared / constant-treewidth collapse benchmarks (Suite TW) with elimination-order certificates.
- `auditing_and_multideletion/`: Forward auditing benchmarks (Suites 3A--3D), series--parallel tree evaluator `SP-EnvDP` (Suite SP), and two-deletion exact/FPTAS auditing (Suite R2).
- `certificates/`: Deterministic Python and C++17 proof certificates (context congruence, Wheatstone uniqueness, zero-join codec, 20,415 path-norm prefix inequalities, rank 1--10 binary-adder searches, 304-letter mod-360 TTSP grammar, width 6--10 residue dictionaries, finite budget enumerations through B=75, and planar Collatz--Wielandt / K_{3,3} witnesses).
- `corridor_case_study/`: Synthetic urban arterial-grid (G1) and highway series--parallel corridor (G2) generator (`models.py`, master seed `20261206`), benchmark driver (`bench.py`), all 4,320 per-instance compressed JSON records (`results/`), and aggregated CSV tables.
- `figures/` *(Git repository)*: Native editable PPTX mechanism diagrams, SVG/PDF data figures, and portable Python generation scripts.
- `supplementary/` *(Git repository)*: Companion Supplementary Material PDF (`Supplementary_Material.pdf`).

## Complete Sealed Release Archive

Two compressed data files exceed GitHub's 100 MB single-file Git limit and are hosted in [GitHub Release v1.0.0](https://github.com/perceptie/deletion-responses-dag/releases/tag/v1.0.0):

- `auditing_and_multideletion/auditing/results/paired_hulls.jsonl.gz` (1.3 GB, 9,237 exact/approximate paired integer convex hulls)
- `certificates/round2_probeB_ttsp_hierarchy/empty_costs.bin.gz` (157 MB, finite-budget DP binary table)

All other C++17 solvers, Python drivers, mathematical certificates, summary tables, all 4,320 road-network deployments, figure sources (`figures/`), and the Companion Supplementary Material (`supplementary/Supplementary_Material.pdf`) are included directly in this Git repository.

### Quick Verification on a Cloned Repository

```bash
python3 -B verify_artifact.py --light
```

To run the complete manifest and full hull-replay audit (including all 9,237 paired hulls), download `deletion-responses-dag-artifact-v1.0.zip` from [Release v1.0.0](https://github.com/perceptie/deletion-responses-dag/releases/tag/v1.0.0), unpack it into a clean directory, and run:

```bash
python3 -B seal.py verify
python3 -B verify_artifact.py
```

## Reproducing Figures

All four native editable PowerPoint mechanism diagrams (`figures/assets/*.pptx`) and seven Matplotlib/SVG data figures (`figures/assets/*.{pdf,svg}`) can be regenerated directly from this repository:

```bash
python3 -B figures/source/build_data_figures.py
python3 -B figures/source/build_pptx_figures.py
```

Set `ARTIFACT_DIR` (defaults to the repository root) or `FIG_OUT_DIR` (defaults to `figures/assets/`) to customize paths.

## Full Timing Regeneration from Source (Linux)

Original timing measurements were collected on a dual-socket Intel Xeon Platinum 8280L Linux workstation (56 physical cores, 112 logical CPUs, 125.5 GiB RAM, Ubuntu 24.04.2, GNU `g++` 13.3.0 with `-std=c++17 -O3 -Wall -Wextra -Werror`, Boost 1.83, Python 3.12.3).

To regenerate timings cleanly on a Linux workstation (requiring GNU `g++` 13.3.0---or relaxing the version guard in `treewidth/build.sh` and `envdp/build.sh` for newer GCC---Boost 1.83+, Python 3.12+, GNU `time`, `timeout`, `prlimit`, and `taskset`):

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

## License

Released under the [MIT License](LICENSE).

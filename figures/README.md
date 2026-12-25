# Figures for *Path ambiguity in directed acyclic networks under a shared deletion budget*

This directory supplies the frozen numerical inputs, Python generators, LaTeX templates, and verification scripts for all eight article figures (`Fig. 1`--`Fig. 8`) and seven supplementary figures (`SF1`--`SF7`), together with the 15 compiled vector PDFs in `figures/assets/`. In the journal submission bundle, the vector PDFs are distributed in `LaTeX.zip` under `figures/assets/`, the offline figure sources in `FigureSources.zip`, and standalone single-file TeX sources in `EditableFigures.zip`.

## Reproduce and verify all 15 figures offline

From the repository root (or an unpacked `FigureSources.zip` root) **containing** `figures/`, choose a fresh output directory (for example `/tmp/rebuilt`) outside `figures/` and run:

```sh
python3 -B figures/checks/verify_inputs.py
python3 -B figures/build.py --trace --out rebuilt
python3 -B figures/checks/verify.py rebuilt
```

- The first command checks the 12 frozen raw input tables and recomputes all eight data extracts in `figures/AMC/data/`.
- The second renders all 15 vector PDFs and 300 dpi RGB PNGs into `rebuilt/` and exports the generated TikZ/TeX sources and plot coordinates into `rebuilt/trace/`.
- The third verifies all 30 rebuilt files against `figures/checks/reference.sha256`.

For a selective rebuild of specific figures (e.g., `Fig. 1` and `SF7`), run:

```sh
python3 -B figures/build.py --fig 1 SF7 --trace --out selected
```

Optional geometry and contrast checks (requiring `pymupdf` from `figures/requirements.txt`):

```sh
python3 -B figures/checks/measure.py rebuilt > measure.json
python3 -B figures/checks/contrast.py rebuilt > contrast.json
```

The reference build used Python 3.12.14 (with assertions enabled), TeX Live 2026 (`pdfTeX 1.40.29`, `NewTX`, `TikZ`, `PGFPlots` compat 1.18), and the bundled `elsarticle.cls`. All figures match the exact 466.25 bp (164.48 mm) single-column text width of the article and supplement. Byte-for-byte PDF identity depends on software and font versions; on other installations, verify geometry, labels, and rendered appearance.

## Figure numbers and generator entry points

| Figure | Source ID | Generator | Output PDF | Data / Construction |
|---|---|---|---|---|
| Fig. 1 | AMC-01 | `AMC/fig01.py` | `fig01_switch.pdf` | `paths.py` (fork reversal) |
| Fig. 2 | AMC-02 | `AMC/fig02.py` | `fig02_bypass.pdf` | Silent bypass counts |
| Fig. 3 | AMC-03 | `AMC/fig03.py` | `fig03_compilation.pdf` | `AMC/data/runtime.json` |
| Fig. 4 | AMC-04 | `AMC/fig04.py` | `fig04_budget.pdf` | `AMC/data/width.json` |
| Fig. 5 | AMC-06 | `AMC/fig06.py` | `fig05_rates.pdf` | `AMC/data/rates.json` and proved bounds |
| Fig. 6 | AMC-07 | `AMC/fig07.py` | `fig06_corridor.pdf` | `paths.py` (corridor reallocation) |
| Fig. 7 | AMC-08 | `AMC/fig08.py` | `fig07_layouts.pdf` | `AMC/data/layout.json`, `pairs.csv` |
| Fig. 8 | AMC-09 | `AMC/fig09.py` | `fig08_intervals.pdf` | `AMC/data/intervals.json`, `pairs.csv`, `continuations.csv` |
| SF1 | AMC-S1 | `AMC/figS1.py` | `sf01_gap.pdf` | Gap coefficient decomposition |
| SF2 | AMC-S2 | `AMC/figS2.py` | `sf02_sharing.pdf` | Guard labels and shared suffixes |
| SF3 | AMC-S3 | `AMC/figS3.py` | `sf03_radix.pdf` | `AMC/data/radix.json` |
| SF4 | AMC-05 | `AMC/fig05.py` | `sf04_cores.pdf` | Core extraction and visited vertices |
| SF5 | AMC-S4 | `AMC/figS4.py` | `sf05_switches.pdf` | Analytic multi-deletion ratios |
| SF6 | AMC-S5 | `AMC/figS5.py` | `sf06_coverage.pdf` | `AMC/data/placement.json` |
| SF7 | AMC-S6 | `AMC/figS6.py` | `sf07_timings.pdf` | `AMC/data/timing.json` |

## Evidence and licenses

- `figures/inputs.sha256` locks all 25 frozen inputs, extracts, and class files.
- Comparisons in Fig. 8 are classified from exact rational ratios before display rounding; Fig. 5(c) displayed bounds round outward (`<0.42171` and `\ge 0.42306`) while arrows remain anchored to the proved bounds.
- The input data license is in `figures/checks/raw/inputs/LICENSE`. The bundled `figures/classes/elsarticle.cls` retains its original license notice.

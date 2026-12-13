# Figures for the article and supplement

Each figure has a vector PDF for typesetting and an editable source in [assets](assets/). The two scripts build all 15 from graph constructions, formulas, recorded measurements and the [placement analyses](../analysis/). No external images are needed.

| PDF | Editable file | Subject |
| --- | --- | --- |
| [Fig. 1](assets/fig01_switch.pdf) | [PPTX](assets/fig01_switch.pptx) | A common fork reverses the ranking of two layouts on six paths |
| [Fig. 2](assets/fig02_bypass.pdf) | [PPTX](assets/fig02_bypass.pptx) | A bypass distinguishes equal serial responses |
| [Fig. 3](assets/fig03_compilation.pdf) | [SVG](assets/fig03_compilation.svg) | Computation on supplied decompositions and the cost of exact comparison |
| [Fig. 4](assets/fig04_budget.pdf) | [SVG](assets/fig04_budget.svg) | Budget and certified width of shared constructions |
| [Fig. 5](assets/fig05_cores.pdf) | [PPTX](assets/fig05_cores.pptx) | Minimum-edge examples with and without an exact match |
| [Fig. 6](assets/fig06_rates.pdf) | [SVG](assets/fig06_rates.svg) | Path growth, prefix capacity and bounds at fixed treewidth |
| [Fig. 7](assets/fig07_corridor.pdf) | [PPTX](assets/fig07_corridor.pptx) | Two placements of eight sensors on twenty edges |
| [Fig. 8](assets/fig08_layouts.pdf) | [SVG](assets/fig08_layouts.svg) | Equal budgets and feasibility of correcting one loss |
| [Fig. 9](assets/fig09_intervals.pdf) | [SVG](assets/fig09_intervals.svg) | Matched ratios under all serial extensions |
| [SF1](assets/sf01_gap.pdf) | [PPTX](assets/sf01_gap.pptx) | Counting inside a gap between retained labels |
| [SF2](assets/sf02_sharing.pdf) | [PPTX](assets/sf02_sharing.pptx) | Guards, pooling and a shared path count |
| [SF3](assets/sf03_radix.pdf) | [SVG](assets/sf03_radix.svg) | Ratio of radix to grouping budgets |
| [SF4](assets/sf04_switches.pdf) | [SVG](assets/sf04_switches.svg) | Two extremal constructions at two, three and four deletions |
| [SF5](assets/sf05_coverage.pdf) | [SVG](assets/sf05_coverage.svg) | Coverage, full traces and one-loss identifiability |
| [SF6](assets/sf06_timings.pdf) | [SVG](assets/sf06_timings.svg) | Scaling of kernel times and a paired wall-time comparison |

## Rebuild in a separate folder

Run from the repository root in an environment with the packages listed below.

```sh
python3 -B analysis/placement.py
python3 -B analysis/continuations.py
export FIG_OUT_DIR="$(mktemp -d)"
python3 -B figures/source/build_pptx_figures.py
python3 -B figures/source/build_data_figures.py
```

- [PowerPoint script](source/build_pptx_figures.py) creates grouped, editable slides. With `soffice` or `libreoffice` on the path it also exports the six PDFs. Otherwise export from PowerPoint. Straight graph edges are attached to vertex ports. Check freeform arcs, sensor marks and annotations after moving individual nodes.
- [Data script](source/build_data_figures.py) builds nine pairs of SVG and PDF files. It looks for the measured suites at the repository root and for the three derived CSV files under `analysis/`. To read another copy use `ARTIFACT_DIR` and `ANALYSIS_DIR`, respectively. The release archive alone predates the derived CSV files.
- Without `FIG_OUT_DIR` both scripts write to `figures/assets/`. The reference environment was Python 3.12.14, python-pptx 1.0.2, lxml 6.2.0, Matplotlib 3.11.2, NumPy 2.5.5, LibreOffice 26.8.3.1. The slides use Arial and Times New Roman. Set `FIG_FONT_DIR` to a directory of these TrueType fonts if needed for LibreOffice export. Matplotlib uses Arial when available, with Liberation Sans and DejaVu Sans as alternatives, and STIX for mathematics. Recheck labels after font substitution. PDF metadata can differ across exports.

OpenAI Codex (GPT-6) assisted in developing the drawing and plotting scripts. The source code specifies all graph objects, statistical summaries, scales and encodings.

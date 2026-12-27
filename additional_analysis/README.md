# Untimed analyses for the article

*Path ambiguity in directed acyclic networks under a shared deletion budget*

## Reproduction

Use Python 3.9 or later with assertions enabled. Only the standard library is needed. Extract this package into its own directory. Obtain a clean copy of [the source and analysis snapshot](https://github.com/perceptie/deletion-responses-dag/tree/paper-20261227) at tag `paper-20261227`. Set `ROOT` to its root directory, which contains `analysis/`, `auditing_and_multideletion/` and `corridor_case_study/`. From the directory containing this README, run

```sh
python3 -B replay.py "$ROOT"
```

The program checks 4,334 input files against `inputs.sha256` before importing code from the snapshot. It runs the nine checks below and compares the regenerated tables with `corridor_optima.tsv` and `extension_choices.tsv`. The checks read the export without editing it. No external service, new timing experiment, compiler, figure package or large release archive is required. See Supplement F.1 for the separate release checks and Supplement F.2 for fresh measurements. The public snapshot predates the present manuscript and the additional calculations in this package.

## What each script checks

| Script | Question and evidence |
|---|---|
| `check_rankings.py` | Which intervals and single-sensor comparisons follow from the stored exact hulls? Enumerate vertices of normalized polytopes using rational arithmetic and check endpoint directions and decision certificates. For two losses and a choice between the two layouts, compare the minimax decisions with unrestricted suffixes and with at most one new sensor. Print the paired counts and trial keys for changed choices. Check agreement with the three separate tests on the unrestricted choice and report each understatement of the chosen worst factor. These checks concern the fixed sample. Also check the five- and six-vertex constructions. |
| `check_margins.py` | When do allowance tests overstate the initial leader’s guaranteed factor? For the same strict leaders, compare the extreme allowances alone, all three allowances, mixtures of two coordinates and the extra equal-weight direction. Repeat selected counts for distinct ordered pairs of markings. Verify the examples on the grid and corridor. The numerical cutoffs are illustrative. |
| `check_paired_results.py` | Which measurements can be paired? Match runs on the same inputs, separate unavailable references and check the losses of two-deletion approximations. |
| `check_generator_baselines.py` | Reconstruct the 330 and 80 guarded subset-sum inputs. Check the one- and two-record bounds and enumerate the one-loss branch choices through 16 stages. The stored exact runs remain the error references. |
| `check_corridors.py` | Reconstruct every G2 deployment, decompose the network into arms, compare the two-line response with the stored one-loss support and check the archived identification witnesses. |
| `check_bundle_support.py` | Compare the truncated products with both stored supports in every nonnegative direction. Enumerate 19,683 bounded multiplicity profiles for the optional two-loss factors. |
| `check_corridor_optima.py` | Reconstruct the same-budget optima, check each attainable value by convolution and compare two dynamic programs with a lower bound on the required budget. The small-graph check enumerates all markings on four test networks. |
| `check_grid_cover.py` | Compare the chain criterion with path enumeration for every edge marking and every choice of diagonals on four small grids. Check the recorded one-loss identification outcomes and the planar bound on G1. |
| `check_extensions.py` | Compare two additional placement rules at the same budget. Compute the best worst-case factor over arbitrary suffixes and over suffixes with at most one monitored edge. On seven small corridors, compare both classes against every exact-cost placement. |

## Corridor table

The key is vertex count `V`, shortcut probability `eta` and zero-based replicate `rep`. Columns `E`, `m`, `triples` and `deficit` are edge count, sensor budget, number of three-arm bundles and twice the cycle rank minus the budget. The three H columns are one-loss ambiguities for priority, uniform sampling and optimal reallocation. The optimal witness has integer coefficients `A`, `AD`, `AC` for the function max(Ax + AD, AC). The peak is the maximum number of states in a layer of the cost-indexed computation with the witness value as an upper bound. It is unrelated to the recorded solver times.

Order bundles from source to sink, and arms by length and then lexicographically by their edge indices. Use the edge order of the generated graph. In the 264 feasible cases the masks match the archived witnesses. For the 96 smaller budgets use the recorded terminal choice in Supplement F. At a deficit of two, clear the first two-arm bundle. For larger sampled deficits use the three-arm bundles first. When moving to one mark per arm, keep the first edge. The mask digest is SHA-256 of the UTF-8 graph file in the snapshot format, with zero-based vertices, a first line `V E`, then lines `tail head monitored` using single spaces, flags 0 or 1 and LF after every line.

To save a new table choose an unused output filename and run

```sh
python3 -B check_corridor_optima.py "$ROOT" --table reproduced.tsv
```

The four minimum values describe these 360 trials. The algorithm applies to any series of bundles with a fixed upper bound on the arm count.

## Choosing a layout before extension

The second table uses the same key and edge order. `H_two_pass` initially sets aside a shortest arm of each bundle and marks one edge of each other arm before making a second pass. `H_triples_first` starts with two marks on those arms. If the budget is short, change successive three-arm bundles to one mark per arm, then remove second marks from two-arm bundles as needed. In both rules fill any surplus in edge order, including edges on the arms initially set aside. `H_min` is the optimum at the current terminal.

In `extension_choices.tsv`, the columns beginning with `now` use the layout in `corridor_optima.tsv`. Those beginning with `triples_first` use the second rule. The suffixes `all` and `one` give the worst ratio to a placement chosen after seeing the extension, over all serial suffixes and those with at most one monitored edge, respectively. Both ratios are exact. Digests identify the two alternative markings. Rebuild the table with

```sh
python3 -B check_extensions.py "$ROOT" --table choices.tsv
```

The program keeps two feasible full layouts throughout the search. If one of them already dominates a partial layout at every weight, no remaining bundle can improve that partial layout. The script checks this dominance at the end of the constant segment and at infinity. It evaluates each remaining pair at all possible breakpoints, including the contribution of the surviving suffix label in the one-sensor case.

Only `check_corridor_optima.py` prunes by a bound for the current terminal. On a bundle of arm lengths (1, 2, 2) with two sensors that cutoff would discard the best layout for unrestricted extensions. The test compares both exact responses on this graph. On the fourteen sampled corridors with a deficit of two sensors the script also checks the worst factors of the two-pass rule against the complete set of alternatives.

For the 132-vertex grid with no diagonals and replicate 11, `check_rankings.py` checks the four records from the three suffix traces empty, g and gh. It tests every nonnegative integer direction of total weight at most two, so the minimum path counts with and without the one-sensor restriction can be checked separately.

# Path ambiguity and sensor placement

Run these commands from the repository root using Python 3.9 or later with assertions enabled.

```sh
python3 -B analysis/placement.py
python3 -B analysis/continuations.py
python3 -B analysis/check_constructions.py
python3 -B analysis/check_structures.py
python3 -B analysis/check_four.py
python3 -B analysis/check_ranges.py
python3 -B analysis/check_decisions.py
python3 -B analysis/check_capacity.py --retrace
```

The first two commands recompute three tables in memory and check the saved CSVs. They use the standard library and the [instance generator](../corridor_case_study/models.py). With `--write`, the first replaces only `pairs.csv` and `corridors.csv`, the second only `continuations.csv`. These are post hoc calculations on archived synthetic instances, performed without retiming the solvers.

## How to read the comparisons

Each row in [pairs.csv](pairs.csv) compares a uniform sample of links with a selection ranked by path count. Both spend the same rounded 40% budget. The 720 rows are indexed by family, vertex count, shortcut probability and replicate. Different shortcut probabilities reuse seeds. Four further Bernoulli deployments per input bring the full study to 4,320.

| Columns | Meaning |
| --- | --- |
| `A_*` | Maximum number of paths with the same full trace |
| `one_*` | Maximum number of compatible paths after at most one deletion |
| `two_*` | Maximum number after at most two deletions |
| `weighted_*` | Maximum of 3a₀ + 2a₁ + a₂, with aⱼ counting paths with exactly j deletions |
| `d_uniform` | Cycle rank less the silent cycle rank in the uniform placement |
| `*_certified_worse` | One if the priority lower bound strictly exceeds the uniform upper bound from Theorem 3. A zero leaves the direction undecided by that test. |

Table 5 reports directions and certificates. Table 6 classifies the serial intervals. Table S16 gives within-pair log₂ ratios at shortcut probability 0.15. A positive value means a higher priority score. In 19 pairs the weighted score increased while the unweighted two-deletion count decreased.

## Comparing all extensions

[continuations.csv](continuations.csv) has one row per matched pair and radius (1 or 2). For each graph the script checks the seeds, edge list, budget and SHA-256 of the marked graph. It verifies the integer hulls against the recorded solver digests. Exact1 stores the counts for exactly zero and exactly one deletion. Exact2 uses cumulative counts. We convert both to cumulative coordinates before comparing them.

Let P denote path priority and Q the uniform sample. For a common serial extension, the ratio of maximum ambiguities P/Q ranges over the rational points of the closed interval in columns `lower` and `upper`. The corresponding primitive direction vectors are `lower_ray` and `upper_ray`. Their entries, in reverse order and scaled by a common integer, count parallel paths with each number of labels in a realizing extension. Maximizing the ratio on a normal cone of the denominator reduces to testing its extreme rays. Interchanging P and Q gives the minimum. The script uses exact integer and rational arithmetic.

`relation` classifies this **serial** interval. The values `lower` and `higher` indicate strict dominance in every extension. Values ending in `_or_equal` include a tie at one endpoint. The singleton [1, 1] is `equal`. A `reversal` requires both strict directions. This happens in 34 grid pairs at radius one and 67 at radius two. Neither radius gives a reversal on the sampled corridors.

The coordinate maxima at successive allowances are the profile of each layout. With p and q denoting the two profiles, the sharp upper bound from these data alone is R(p,q) = Σⱼ (pⱼ − pⱼ₋₁)/qⱼ, with the term preceding p₀ set to zero. The columns `profile_lower` and `profile_upper` give 1/R(q,p) and R(p,q). Strict bounds below or above one certify 545/565 strictly one-sided intervals at radius one and 493/532 at radius two. The column `identical_layout` compares the two marked graphs. At radius two, 87 of the 105 corridor ties for every extension have identical sensors.

At radius two, the zero- and two-loss queries already reveal all 67 strict reversals in these 720 comparisons. Testing the two-loss and weighted queries reveals 19. The three separate allowances miss at least one endpoint in 121 comparisons, including 11 of the 67 reversals. For G1 with 64 vertices, shortcut probability zero and replicate ID 9 (the tenth trial), every coordinate ratio is 1/3 but the serial range has endpoints 12/37 and 5/12. The directions (2, 0, 3) and (3, 1, 0) attain these values.

The last four columns address a larger class of substitutions. `empty_priority` and `empty_uniform` store the cumulative counts for the empty record. `context_min` and `context_max` also allow bypasses of the network. For example, in G1 at 64 vertices, shortcut probability 0.30 and replicate ID 9 (the tenth trial), the radius-two serial minimum is 59/128. With 30 silent bypass paths, the worst counts become 30 and 69, giving the context minimum 10/23. Supplement A derives the calculation. When only the profiles p and q are known, the corresponding sharp outer bounds with bypasses are 1/(1 + R(q,p)) and 1 + R(p,q).

### One added sensor

For an extension with at most one new sensor, write a for the number of silent paths and b for the number of paths traversing that sensor. Each stored cumulative vector v gives two linear forms in (a,b). An empty external record gives a vᵣ + b vᵣ₋₁ matches. A surviving external label gives b vᵣ. Maximizing over both families and sweeping their breakpoints gives the interval in `single_lower`, `single_upper`. The columns with suffix `_ab` give the corresponding primitive path counts. `single_profile_lower` and `single_profile_upper` give the sharp outer bounds from the final two allowances in Supplement A.3.

The columns `unextended` and `fixed_fork` compare the two layouts at (1, 0) and (1, 1). At radius one, 10 of 720 pairs admit both strict rankings with at most one new sensor, and these two tests detect 9. At radius two the respective counts are 18 and 17. In the remaining radius-two case, Fig. 9(a) row 12, a suffix with three silent paths and four paths sharing one sensor suffices. Its 1,343 and 1,328 matches come from different external records.

To check this example directly, run `python3 -B analysis/check_grid.py` from the repository root. It reconstructs both layouts from the seed and binomial path counts, checks their hashes and lists all 65,780 paths in each. Grouping by record length keeps only one length in memory at a time. The script tests the integer splits up to seven paths and gives the strict range 61/53 < b/a < 79/58. The only winning split on seven paths is (3, 4). This optional independent check does not read the stored envelopes.

## Reconstructing the layouts

For each of the 360 corridor trials, [corridors.csv](corridors.csv) gives the budget, the threshold from Theorem 20, the two measured one-deletion maxima and a SHA-256 digest when a correcting layout exists. In each bundle the algorithm sets aside a shortest arm, breaking ties by edge order. It marks two edges on every other arm and spends any surplus in edge order. Serial convolution verifies that one loss leaves exactly one compatible route in each of the 264 feasible cases. Neither measured layout achieved this in any of the 360 trials. Deduplicating the sorted lists of directed edges leaves 351 numbered topologies and 255 feasible ones.

The digest covers the marked graph in generator order. Encode the vertex and edge counts on the first line, then one row per edge with tail, head and a 0/1 sensor flag. Fields use single spaces and each line ends in LF. An infeasible budget has digest `NA`. The results describe synthetic instances and contain no field measurements.

## Checks of the constructions

[check_constructions.py](check_constructions.py) enumerates deletion patterns for the six-path layouts of Fig. 1 at radii 1 to 5 and for the five-vertex example of Supplement A. It checks the upper bound by building paired layouts for 370 profile pairs, including constant profiles. On all 361 pairs with positive allowance it also attains the one-sensor bound using the last two coordinates. The examples are separate from the 720 experimental pairs.

[check_structures.py](check_structures.py) enumerates paths and single deletions directly on the 19,910 small ordered graphs of Table S1. Among 2,453 one-gap cases, 339 attain equality and four of these have silent edges on the flanking chains. The script also runs the 1,000 encoding round trips against the bound of Lemma 1 and recomputes the two-column path recurrence for two-terminal series–parallel networks through budget 100. The scripts run offline and change no archived data.

[check_ranges.py](check_ranges.py) enumerates the records of the five-path example that ties in series. It also constructs 80 prescribed pairs of serial and context ranges at each of radii one and two. It verifies all four endpoints from the two ordinary and two augmented support functions by exact rational arithmetic.

[check_four.py](check_four.py) verifies the remaining four-deletion case in Theorem 14. A hypothetical family of 37 insertion sets would give a connected multigraph whose incidence columns extend to an eleven-edge circulation. With 8 to 11 edges, respectively, the filtered enumerations contain 20, 966, 21,003 and 60,459 candidates. Their maximum counts of balanced four-subsets are 36, 30, 36 and 24. Four bundles and a silent bypass attain 36.

[check_decisions.py](check_decisions.py) tests the two reductions in Theorem 6 on all 16 Boolean relations on two bits. One or both bits serve as the distinguished input. This yields 30 fixed-fork comparisons with a feasible assignment, 32 tests with an unknown extension and 96 individual target queries. The fixed-fork tests and target queries check strict inequalities in both directions. The unknown-extension tests compare exact envelopes, independently of the target queries. The script also enumerates deletion outcomes on 12 short guarded examples at radii one to four, using path multiplicities and the same one-label fork. For Supplement A.3 it evaluates 300 silent or single-sensor extensions, with both external records included whenever feasible. This checks the tie at two arms, the reversal from three arms onwards in the tested family, and the lower endpoint for the restricted extensions. These finite checks complement the proofs.

[check_capacity.py](check_capacity.py) rebuilds the twelve building blocks of Section E, constructs a simple directed graph for each of the 304 recipes with the (32, 1) seed, counts paths by label and checks the partition of the 360 × 360 residue grid. It encloses the five bounded-width rates by rational arithmetic. With `--retrace`, it also reconstructs both tap scans for every residue modulo 5⁹ in all five dictionaries, including the mass carried by each tap. Without this option it reads the saved position weights. Python 3.10 or later speeds up the full scans with native bit counting.

## Timing boundaries

[placement.py](placement.py) also reads the 20 corridor trials with 2,048 vertices, shortcut probability 0.15 and Bernoulli coverage 0.40 from [runs.csv](../corridor_case_study/runs.csv). It reports kernel and wall times in milliseconds for Exact1 and the solver with a supplied decomposition. The latter wins all 20 kernel comparisons and none of the process-time comparisons. The two methods use different input channels. These figures summarize recorded runs and do not isolate the cost of any individual overhead.

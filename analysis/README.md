# Sensor placement on synthetic networks

From the repository root, run `python3 -B analysis/placement.py` to recompute both tables in memory and compare them with the checked-in CSVs. The script uses the Python standard library and the [generator](../corridor_case_study/models.py). The optional `--write` flag replaces only the two tables in this directory. This is an untimed analysis of archived instances.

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

Table 5 reports summaries of the within-pair log₂ ratios. A positive value means the priority placement admits more explanations. The unweighted and weighted two-deletion comparisons can disagree.

## Reconstructing the layouts

For each of the 360 corridor trials, [corridors.csv](corridors.csv) gives the budget, the threshold from Theorem 20, the two measured one-deletion maxima and a SHA-256 digest when a correcting layout exists. In each bundle the algorithm leaves the shortest arm for last, breaking ties by edge order. It marks two edges on every other arm and spends any surplus in edge order. Serial convolution verifies that one loss leaves exactly one compatible route in each of the 264 feasible cases. Neither measured layout achieved this in any of the 360 trials. Deduplicating the sorted lists of directed edges leaves 351 numbered topologies and 255 feasible ones.

The digest covers the marked graph in generator order. Encode the vertex and edge counts on the first line, then one row per edge with tail, head and a 0/1 sensor flag. Fields use single spaces and each line ends in LF. An infeasible budget has digest `NA`. The results describe synthetic instances and contain no field measurements.

## Timing boundaries

The script also reads the 20 corridor trials with 2,048 vertices, shortcut probability 0.15 and Bernoulli coverage 0.40 from [runs.csv](../corridor_case_study/runs.csv). It reports kernel and wall times in milliseconds for Exact1 and the solver with a supplied decomposition. The latter wins all 20 kernel comparisons and none of the process-time comparisons. The two methods use different input channels. These figures summarize recorded runs and do not isolate the cost of any individual overhead.

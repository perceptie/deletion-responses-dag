# Sensor placement on synthetic networks

Run these commands from the repository root using Python 3.9 or later with assertions enabled.

```sh
python3 -B analysis/placement.py
python3 -B analysis/continuations.py
```

They recompute three tables in memory and check the saved CSVs. Both use the standard library and the [instance generator](../corridor_case_study/models.py). With `--write`, the first replaces only `pairs.csv` and `corridors.csv`, the second only `continuations.csv`. These are post hoc calculations on archived synthetic instances, performed without retiming the solvers.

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

The last four columns address a larger class of substitutions. `empty_priority` and `empty_uniform` store the cumulative counts for the empty record. `context_min` and `context_max` also allow bypasses of the network. For example, in G1 at 64 vertices, shortcut probability 0.30 and replicate 9, the radius-two serial minimum is 59/128. With 30 silent bypass paths, the worst counts become 30 and 69, giving the context minimum 10/23. Supplement A derives the calculation.

## Reconstructing the layouts

For each of the 360 corridor trials, [corridors.csv](corridors.csv) gives the budget, the threshold from Theorem 20, the two measured one-deletion maxima and a SHA-256 digest when a correcting layout exists. In each bundle the algorithm sets aside a shortest arm, breaking ties by edge order. It marks two edges on every other arm and spends any surplus in edge order. Serial convolution verifies that one loss leaves exactly one compatible route in each of the 264 feasible cases. Neither measured layout achieved this in any of the 360 trials. Deduplicating the sorted lists of directed edges leaves 351 numbered topologies and 255 feasible ones.

The digest covers the marked graph in generator order. Encode the vertex and edge counts on the first line, then one row per edge with tail, head and a 0/1 sensor flag. Fields use single spaces and each line ends in LF. An infeasible budget has digest `NA`. The results describe synthetic instances and contain no field measurements.

## Timing boundaries

The script also reads the 20 corridor trials with 2,048 vertices, shortcut probability 0.15 and Bernoulli coverage 0.40 from [runs.csv](../corridor_case_study/runs.csv). It reports kernel and wall times in milliseconds for Exact1 and the solver with a supplied decomposition. The latter wins all 20 kernel comparisons and none of the process-time comparisons. The two methods use different input channels. These figures summarize recorded runs and do not isolate the cost of any individual overhead.

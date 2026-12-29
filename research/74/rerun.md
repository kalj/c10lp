# #74: the far-cell flaws re-probed (2026-12-29 evening). H4' / H5 have no support.

## Rerun
Three tiersample runs at 4e382ac (default tables), `--farspan 4 --hops <the 21 of FLAWS.md> --keys 21 --pack 5`:
seed 1301077 with `--builds 6`, seeds 1302077 and 1303077 with `--builds 12`. 146 builds in all, kept on benny
(c10lp-own77/out/flaws21*_builds). Far sets are pooled per flaw.

How to read the output below:
- "old" is the original record: honoured builds / controls, and the far cells set in all honoured builds and in no control.
- "new" counts builds with ALL those cells set (out of honoured builds), and controls with any of them set (out of controls).

```
```

In all 18 flaws with an old record, the old far cells are set in only part of the builds that use the hop
(1/28 to 21/30), and in controls too (16 of 18).

## Expected number of chance verdicts in the old runs
Far-span records on the results branch (any entry with a far verdict, seeded controls left out):

| run | far entries | measured (>= 2 controls) | "code lacks a far cell" |
|---|---|---|---|
| r3-283 | 2,124 | 1,947 | 3 |
| r3-284 | 2,416 | 2,184 | 7 |
| r3-285 | 383 | 354 | 0 |
| r3-288 | 2,437 | 2,099 | 9 |
| r3-289 | 3,770 | 3,090 | 14 |
| r3-289z | 962 | 755 | 4 |
| local-289 | 2,764 | 2,182 | 9 |
| r3-291 | 1,470 | 1,246 | 4 |
| r3-292 | 9,692 | 8,155 | 22 |
| **all** | **26,018** | **22,012** | **72 (0.33%)** |

Honoured builds among the measured: 6 in 16,706; 4–5 in 1,867; 7–12 in 3,439. Every verdict came from a single run;
FLAWS.md records no repeat.

**The chance rate per switch.** For each of the 20 sampled flaw switches, I resampled 6 builds and 2 controls from
its pooled 146-build data and asked whether any far cell is set in all 6 and in neither control. 2,000 draws per switch.
- Mean P = **0.007** per switch (range 0 to 0.036).
- Over ~22,000 measured switches, that predicts **~150 chance verdicts**. The old runs found 72.
- The rate is measured on rim and corner switches, where routes are dense, so it likely overstates the interior rate.
  Even so, the 72 verdicts (and the 21 flaws drawn from them) are fully within what chance produces. No excess is left
  for a mechanism to explain.

## Consequence for #74
The Kepler success test asked for a mechanism that predicts the 21 flaws from position. These results remove the
thing to predict.
- **H4' (an extra hidden segment at the rim): no support.** The cells are not specific to the hop.
- **H5 (a probe artefact): supported in a general form.** The artefact is statistical, multiple comparisons at
  n = 6 / 2 controls, rather than the source-driver mechanism I first proposed.
- Falsifier for this conclusion: if a far verdict is real, it must recur at n >= 12 in a fresh seed with the cell
  absent from the controls. 0 of 18 did.
- What would change the conclusion: a far cell set in >= 90% of honoured builds and in no control, over >= 24 builds,
  for any of the 21.

## For the probe rule
A far-cell verdict needs a confirming rerun with a fresh seed, or a stricter test (e.g. >= 12 honoured builds and the
cell's control rate estimated from >= 6 controls), before it is entered as a flaw. Changes to FLAWS.md, the rim
rule, the double-probe-pass requirement and the holds are the coordinator's, after Kepler's review.

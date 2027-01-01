# Pack test: 6/3 at pack 15 vs #56's 10/4 at pack 5 (1 Jan 2027, trial only)

Nothing from this test goes into any table.

## Setup
- **Switches:** the 886 switches of #56 chunk08 + chunk09, in 3 streams (about 296 each, split with seed 84301), plus the #60 control in each stream.
- **Command:** `tiersample.py --farspan 4 --builds 6 --controls 3 --pack 15 --workers 8 --seed 10840{1,2,3} --pcodes pcodes.json`. Worktree c10lp-own56, ENTRY56, routed-file planner, the same as #56.
- **Planted errors:** 304 switches (Kepler's four kinds, 76 each, seed 84302) were given a deliberately wrong code through --pcodes, so the judging code could not tell them apart. The key was read only after all verdicts were written.
  - missing: one cell dropped from a 2-cell near code.
  - far_missing: one cell dropped from a 2-cell far code.
  - extra: a routing-zone cell of the target's LAB added.
  - moved: one cell moved by one frame or byte.
- **Run:** 20:24-20:39. All 3 streams finished on their own in 12-14 min, well before the 45-min stop. 534 builds in all; #56 used 2,485 builds and about 63 min for the same switches.

## Pass criteria (set before the run)

| Criterion | Result | |
|---|---|---|
| no confirmed -> contradicted (unplanted switches) | 0 of 580 | pass |
| no undecided -> confirmed | **1 of 1** | **fail** |
| honour rate >= 95% | 5,192 / 5,310 = 97.8% | pass |
| not-confirmed up by <= 1 point | 1 -> 5 of 581 (+0.7 point) | pass |
| no planted code confirmed | 0 of 304 | pass |

- **The failure:** R4_X15_Y22_N0_I25->C4_X16_Y23_N0_I6 was "far side undecided" at 10/4 (a far cell set in every honoured build and in some of 4 controls). At 6/3 all 3 usable controls had that far cell, so the rule read it as u's cell, not the hop's, and confirmed the switch. This is the direction the offline replay warned about: fewer controls can make "in some controls" look like "in every control".
- **Unplanted changes:**
  - confirmed -> far side not measured: 3 (only 1 usable control).
  - confirmed -> too few honoured builds: 1 (3 honoured).
  - confirmed -> far side undecided: 1.
  - undecided -> confirmed: 1 (above).
  - All other 575 stayed confirmed.
- **Planted codes, all flagged:**

| Kind | Flagged as | Count |
|---|---|---|
| extra | code cell not set | 76 of 76 |
| moved | code cell not set | 76 of 76 |
| missing | possible extra cell | 76 of 76 |
| far_missing | possible extra cell | 76 of 76 |

  The 95% upper bound on the miss rate, with 0 misses, is 3.9% per kind and 1.0% over all 304.
- **#60 control:** "code cell not set / far cell set in every honoured build, in no control: the code lacks it", as expected.

## Stage times (median seconds, 534 builds during the test)
- **Base compile (xdev times):** quartus_map 4.67, quartus_fit 2.76, quartus_asm 1.01, quartus_cpf 0.30. Total 8.7 s.
- **Forced steps (timed rcfforce calls):** quartus_cdb back-annotation 0.70 (x2), quartus_fit 2.47, quartus_asm 1.05. Total 4.9 s.
- **Per build:** about 13.7 s of Quartus. Synthesis (map) is the largest single step.

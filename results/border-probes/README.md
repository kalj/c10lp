# Border probes (#74; benny, 2026-12-30)

Coordinator's task: the border switches whose predicted code passed the corpus sweep with ≥ 3 uses
(research/74 `bordval`, spine columns X12/X29 excluded): 14,716 in all. By rule: R4 X0 763, C4 Y1 I48-59 3,654,
C4 Y0 10,299. Rules are reported in that order (smallest first), each as soon as all its batches are in.

**Method.**
- `mapping/tiersample.py --farspan 4 --hops` in worktree c10lp-bprobe. The commit is **research/74-pcodes 4d7b2f2**
  (reviewed, merged into master as 4368393).
- `--pcodes`: the switch's predicted absolute code is tested, not the switch model's (13,039 of the switches have no
  model code).
- `--far-seeded`: every batch carries one seeded wrong code (a code cell moved one row), which must come out "code cell
  not set".
- Builds: `--builds 8 --controls 3 --pack 5 --workers 5`, batches of 200.
- Planner edges: corpus-routed hops via `C10LP_FUZZ_ROUTED_FILE`. Without them a pilot reached 1 of 31 switches.
- **A verdict counts with ≥ 6 honoured builds.** Below that the switch is "too few honoured".

Files: `<rule>_verdicts.json`, one entry per PIP (verdict, honoured builds, no-path tries, controls, far verdict) plus
the seeded controls. No bits. Bitstreams stay on benny.

**Verdicts**
- **confirmed**: every code cell set in every honoured build, and no far cell left unexplained.
- **code cell not set**: the predicted code is wrong.
- **far side not measured / undecided**: the code itself held; the far side had fewer than 2 usable controls, or a cell
  that was set in some controls.
- **far flag (to replicate)**: a far cell was set in every honoured build and in no control. Per DECISIONS 2026-12-29
  this is a screening result. It counts as a flaw only if it replicates with a fresh seed (≥ 12 honoured builds,
  6 controls, ≥ 90% with the PIP, none in a control).

**Results by rule** ("too few honoured" = fewer than 6 honoured builds, both tiersample's own count and agg.py's ≥ 6 rule)

| Rule | Switches | Confirmed | Code cell not set | Far not measured | Far undecided | Far flag (to replicate) | Too few honoured | No path | Seeded caught |
|---|---|---|---|---|---|---|---|---|---|
| R4 X0 | 763 | 725 | 0 | 19 | 3 | 1 | 15 | 0 | 4 / 4 |
| C4 Y1 I48-59 | 3,654 | 3,416 | 0 | 181 | 4 | 3 | 49 | 1 | 19 / 19 |
| C4 Y0 | 10,299 | 8,833 | 0 | 357 | 45 | 489 | 568 | 6 | 52 / 52 |

Far flags to replicate: R4 X0: C4_X3_Y9_N0_I16->R4_X0_Y11_N0_I119. C4 Y1: LE_BUFFER_X17_Y5_N0_I2->C4_X17_Y1_N0_I48
(8 honoured, 3 controls), R4_X14_Y5_N0_I3->C4_X16_Y1_N0_I50 (6, 2), R4_X26_Y5_N0_I10->C4_X27_Y1_N0_I55 (6, 2).
No path: LE_BUFFER_X16_Y5_N0_I27->C4_X16_Y1_N0_I58 (0 of 11 tries routed).

**C4 Y0** (all 52 batches in at 20:02). Batches c4y0_45..49 (X4–X10, near the I/O row) ran again in full at master
**6cb108a** (`run_fix.sh`, same arguments and seeds), which has the planner fix 987ab0e: the main run's planner put
probe LUTs at LCCOMB_X6_Y0 in the I/O row, Quartus rejected those builds at fit, and their probes were lost.
`agg.py` takes those five batches from the rerun.

- **No predicted code is wrong**: 0 "code cell not set" among 10,299 switches; all 52 seeded wrong codes caught.
- **Far flags, 489** (8 honoured builds 353, 7 107, 6 29): screening results, not flaws (replication pending). They
  bunch by destination column, each column's flags in the same 3 frames: X24 90, X17 85, X33 80, X40 36, then X9 24,
  X28 19, X36 19, X37 19. That pattern points to a per-column cell the far-span reading does not account for (owner check
  per column pending), not to wrong codes.
- **Too few honoured, 568** (392 with 1–5 honoured builds, 176 below tiersample's own minimum): mostly X4–X7 next to
  the I/O row (X6 161, X5 124, X4 43, X7 25). After the planner fix every build is made; Quartus reroutes these probes.
- **Not measured, 6**: 4 with no path in any try (LE_BUFFER_X5_Y2_N0_I19->C4_X5_Y0_N0_I31, LE_BUFFER_X5_Y2_N0_I2->C4_X5_Y0_N0_I3,
  LE_BUFFER_X6_Y3_N0_I14->C4_X6_Y0_N0_I19, R4_X41_Y4_N0_I2->C4_X40_Y0_N0_I7), 2 with 7 no-path tries.
- **Possible extra cell, 1**: LE_BUFFER_X39_Y2_N0_I1->C4_X38_Y0_N0_I0 (8 honoured, 2 controls); to replicate.

## C4 Y0 replication and next-hop test (benny, 30 Dec 20:17-22:24)

Files in `replication/`. Every C4 Y0 screening result except "confirmed" (1,466 switches) ran again with fresh seeds:
tiersample `--farspan 4 --hops --pcodes --pcodes-only --far-seeded --keys 1000 --builds 16 --controls 6 --pack 5` at
research/74-ctl8 **6c98331** (master 6cb108a with the `--controls` cap raised to 8), 10 batches of about 150 (`run.sh`).
Batches stopped by the memory guard were resumed with `resume.py` (`runr2.sh`). It skips builds whose route record
exists, so no build was made twice. Planning is deterministic per seed. `c4y0_replication.json` gives, per switch, the
screening and replication verdicts, honoured builds, controls, predicted code, next hops with their table status, and,
for far flags, the flagged cells.

| Screening verdict | Switches | Confirmed | Far flag | Far undecided | Far not measured | Too few honoured | Not measured |
|---|---|---|---|---|---|---|---|
| Far flag | 489 | 57 | 428 | 3 | 1 | 0 | 0 |
| Too few honoured | 568 | 540 | 14 | 2 | 1 | 10 | 1 |
| Far side not measured | 357 | 341 | 12 | 0 | 4 | 0 | 0 |
| Far side undecided | 45 | 39 | 3 | 3 | 0 | 0 | 0 |
| Not measured | 6 | 3 | 2 | 0 | 0 | 0 | 1 |
| Possible extra cell | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| **All** | **1,466** | **981** | **459** | **8** | **6** | **10** | **2** |

- **No wrong code.** 0 "code cell not set" among the 1,466. All 10 seeded wrong codes were caught.
- **At the bar** (≥ 12 honoured builds and 6 controls): 407 confirmed, 225 far flags. 1,178 switches had ≥ 12
  honoured builds; 782 got all 6 controls (a control is only counted when the far side was measured).
- **Possible extra cell:** LE_BUFFER_X39_Y2_N0_I1->C4_X38_Y0_N0_I0 is now confirmed, with no extra cell.
- **The 3 certified switches in this set are all confirmed:**
  - C4_X6_Y4_N0_I23->C4_X6_Y0_N0_I46: 15 honoured, 5 controls.
  - R24_X4_Y3_N0_I0->C4_X22_Y0_N0_I23: 12 honoured, 4 controls.
  - R24_X4_Y3_N0_I0->C4_X27_Y0_N0_I21: 10 honoured, 4 controls.

  None reaches the 6-control bar.
- **Far flags replicate (428 of 489) but are cells of the next hop.**
  - In every honoured build, every one of the 459 far flags continues from the C4 Y0 wire into a LOCAL_INTERCONNECT_X*_Y1
    line by a hop with no table code. The far-side reader could therefore not subtract that hop's cells.
  - Most confirmed switches also continue by an uncoded hop (904 of 981). The uncoded next hop is a precondition for a
    flag, not a predictor of one.
  - **Next-hop test** (`nexthop.py`, `nexthop.json`, 40 far flags from X9, X17, X20, X21, X24, X28, X33, X36, X37, X40;
    49 flagged cells). Each switch was forced 8 times with its usual next node marked used, and 3 times with the usual
    next node:

    | Next hop | Honoured builds | Flagged cells all set | None set |
    |---|---|---|---|
    | usual (LOCAL_INTERCONNECT_X*_Y1) | 119 | 119 | 0 |
    | different (R4_X*_Y1) | 307 | 1 | 306 |

  - The one exception: in that build a context net drove the same local line (R4_X29_Y1_N0_I20 ->
    LOCAL_INTERCONNECT_X28_Y1_N0_I3), and the cell was set.
  - The flagged cells follow the next hop, not the C4 Y0 switch. **The C4 Y0 border predictions stand.**

**The 3 certified switches at the bar** (`replication/cert3.json`, `cert3_run.sh`; one batch, `--builds 32 --controls 8`,
seed 806100, 22:26–22:45). All 3 are confirmed: C4_X6_Y4_N0_I23->C4_X6_Y0_N0_I46 (30 honoured builds, 8 controls),
R24_X4_Y3_N0_I0->C4_X22_Y0_N0_I23 (22, 6), R24_X4_Y3_N0_I0->C4_X27_Y0_N0_I21 (19, 7). The seeded wrong code was caught.

## The 185 far-flag candidates at the bar not covered by the next-hop test (benny, 30 Dec ~22:55)

Kepler's amendment on #74: a replicated far flag is a flaw candidate until shown to stay with the switch under a different
next hop. `replication/farcand/` checks the 185 at-bar far flags not in the next-hop test, **in existing builds only**
(the screening runs, bprobe/bprobe2, plus the replication, next-hop and cert3 builds in c10lp-brepl). A switch counts
when any routed path uses it, not only as a probe. In every build where the switch continues to a node other than its
usual next node, `scan.py` reads the flagged cells. `recheck.py` checks the "stays" and "mixed" cases: in each such
build, does another net drive the switch's usual local line?

| Verdict | Switches |
|---|---|
| companion: cells off with a different next hop | 66 (61 directly; 5 more after the recheck) |
| stays with the switch | **0** |
| no clean evidence: the one different-next-hop build has the usual line driven by another net | 2 (R4_X29_Y2_N0_I11->C4_X28_Y0_N0_I29, R4_X24_Y2_N0_I32->C4_X24_Y0_N0_I45) |
| no evidence: no build with a different next hop | 117 |

- **Line driven or not decides the flagged cells, in both directions** (`recheck.py`):
  - 17 different-next-hop builds have the flagged cells set; in all 17, another net drives the switch's usual local line.
  - 102 have them clear; in none of them is that line driven.
- **With the usual next hop**, the flagged cells are set in every build for 184 of the 185 switches.
- The 66 companion switches have 1–22 different-next-hop builds each (median 4).
- The 117 + 2 without clean evidence need new builds (the next-hop test's method); none were made here.

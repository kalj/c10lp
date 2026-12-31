# P2: the 214 row-Y20 switches held by #51 (plan only; no Quartus runs, no table edits)

`p2_switches.json` lists each switch with its key, uses, solver counts, held-out uses and any 16 Dec sample verdict. `hops.json` is the same list as tiersample input. No code cells are included.

## What the 214 are

- **Where:** the pips that the hole rule leaves uncertified in row Y20 and whose class code the solver accepts today (`../reasons.json`). Every driver is an LE in row Y20, X1-X10, just above the hole:
  - 144 drive a C4 at Y21;
  - 49 drive an R4 in row 20;
  - 21 drive a C4 at Y16.
- **Keys:** 214 keys, one switch each. Each key has one die position, so its class code is the code at that position.
  - All are in `out/classsolve_accepted_worker.json`: they passed the held-out test.
  - None are in the merged table, because `reject_manual.json` holds them.
- **Codes:** 2 cells each. At all 214 the switch model's cells equal the solved code.
  - So after a lift they would certify as "solved for its class (corpus, equal to the model)", subject to the existence gate.
- **Evidence:**

| Measure | Min | Median | Max |
|---|---|---|---|
| Corpus builds using the switch | 19 | 248 | 1,957 |
| Specimens the solver used | 16 | 40 (cap) | 40 |
| Held-out uses | 3 | 13 | 98 |

  - 62 keys have fewer than 10 held-out uses, which is #74's bar.

## Why each is held, and does the reason still stand?

**The reason.** All 214 have one reason, Kepler's blanket hold of 16 Dec (479d5a4, #51): "a key with 1-2 switches on the die and a +hole / +spine / +sp tag; tagged keys are over-represented among the direct samples' flagged keys (7 of 263 measured vs 5 of 543 untagged)". None was flagged on its own.

**Today's evidence, from the three direct samples' files** (r3-142, r3-143, r3-144: `out/tiersample14*.json`, recounted here):

| | Tagged flagged | Untagged flagged | One-sided Fisher p |
|---|---|---|---|
| Kepler's count (r3-142 + r3-143) | 7 / 263 | 5 / 543 | 0.058 |
| All three samples | 8 / 348 | 11 / 677 | 0.30 |
| Keys with no control build | 8 / 26 | 9 / 36 | 0.41 |
| Keys with ≥ 1 control build | **0 / 322** | 2 / 636 | 1.0 |

- **Every tagged flag came from a key without a control build.** With controls, no tagged key was flagged. So the excess follows missing controls, not the tag.
- **Every flag was a "possible extra cell"**: an unexplained window cell, set in every build with no control to compare.
  - No sampled key ever had a code cell clear.
  - r3-143 re-measured the six flagged keys with 8 builds: 6 / 6 confirmed.
- **11 of the 214 were in those samples:** 10 confirmed (9 with controls) and 1 not measured.

**What doesn't stand:** the statistical case against tagged keys.

**What still stands:**
- The hold is fail-closed. For 204 of the 214 no direct measurement with controls exists; the corpus code is their only evidence.
- 62 keys have fewer than 10 held-out uses.
- The "frame-10 four-cell pattern" in the no-control flags (rows r, r+1, r+8, r+9) has had no cell-by-cell explanation since 16 Dec.
- **Conclusion:** the reason is weaker, but nothing has replaced it. A direct sample with controls is the right way out.

## Sampling plan (r3-144 style, today's tiersample)

```
C10LP_GOALD=1 C10LP_FUZZ_VARY=1 C10LP_FUZZ=<run>/builds \
  tiersample.py --farspan 4 --hops hops.json --codes out/classsolve_accepted_worker.json \
    --keys 215 --builds 8 --controls 8 --pack 5 --workers 8 --seed <new> --out out/p2.json
```

- **One design per probe.** Each key is a forced net through its switch at its own position (its only one), among other probes in packed builds.
  - 8 builds per key: at least 4 must be honoured (MIN_HONOURED = 4), and 8 leaves room for refused ones.
  - 8 controls per key: the same source routed elsewhere, with nothing routed into v (759c975).
  - 8 controls is above the replication bar of 6 (DECISIONS 2026-12-29). The far verdict needs at least 2 usable controls (#78).
  - `--pack 5` is needed for more than 5 builds or controls per key (seed offsets).
- **What is read:**
  - the code's 2 cells;
  - a window of ±3 frames and ±8 rows (the near side);
  - the far side: every routing-zone cell along the C4 / R4 wire, 4 LABs either way (#60). Cells the build's own routes explain are subtracted.
  - The tested code is the solved class code (`--codes`), equal to the model's.
- **`--keys 215`:** the 214 plus the seeded #60 control that `--hops` runs add, as in r3-292c.
- **Method checks** (a small extra run):
  - a positive control: 10 untagged accepted keys away from the hole, already used in identical designs; all must confirm;
  - a negative control: 10 of the 214 with one code cell moved one row (`--pcodes`, local file); all must come back "code cell not set".
  - If either fails, no verdict counts.
- **Cost**, scaled from r3-291 (481 keys, 12 builds + 4 controls, pack 5: about 1,500 builds in 57 min at 8 workers, peak RSS 4.1 GB):
  - about 214 × 16 / 5 ≈ 690 builds, plus about 70 for the method checks;
  - about 30 min at 8 workers (15-20 min at 16 when benny is free);
  - memory: 4-5 GB for tiersample plus about 1 GB per Quartus worker, so 12-14 GB at 8 workers;
  - disk: about 3 GB of work dirs (the per-chunk cleaner removes them). Bitstreams stay on benny.

## What confirms or withdraws a key

- **Confirmed** (the hold could be lifted for this key; Karl decides), all of:
  - at least 4 honoured builds;
  - both code cells set in every honoured build;
  - no window cell outside the code set in every honoured build, unless it is set in a control too;
  - far side "refuted" (no far cell set with the hop and in no control) with at least 2 usable controls.
- **Withdrawn** (stays held; the reason is written per key in `reject_manual.json`):
  - "code cell not set": the code is wrong. It is also a stop-and-look for the class's other keys.
  - "possible extra cell" or "far cell set in every honoured build, in no control" with at least 2 controls: the code lacks a cell.
- **Inconclusive** (stays held):
  - fewer than 4 honoured builds, fewer than 2 usable controls, or no planned path;
  - one rerun with `--builds 12` (as r3-289c / r3-292c did); a key still inconclusive after that stays held as not measurable.
- **Error bound:** if all 214 are measured with 0 wrong, the Clopper-Pearson 95% upper bound is 1.7%.

**After Karl's lift** (not part of P2):
- merge without the confirmed keys, then strict-db;
- a validation batch whose boxes include row Y20, X1-10 (e.g. SV_BOXES 1,17,10,23), so designs use these pips;
- 0 false certificates required; designs must be identical.
- Expected gain: row Y20's certified share of pips from 75% to about 92% (`../README.md`).

# Results (31 Dec, master f17d157, worktree c10lp-p2; measurement only, reject_manual.json unchanged)

**Method checks** (`run/method.sh`, `run/method_sets.json`; 52 builds, 9 min):
- Positives: 10 untagged accepted keys used in today's identical designs, away from the hole. **10 / 10 confirmed**, with 7-8 honoured builds and 2-7 usable controls each; far side refuted for all.
- Negatives: 10 of the 214 with one code cell moved one row. **9 / 9 measured came back "code cell not set".** The 10th (LE_BUFFER_X4_Y20_I26 -> C4_X3_Y21_I10) had no planned path.

**The 214** (`run/run214.sh`: 520 builds, 33 min, 8 workers, peak 2.9 GB; then `run/rerun.sh`: the 39 inconclusive with `--builds 12`, 118 builds, 11 min):

| Result | Keys | Detail |
|---|---|---|
| **confirmed** | **184** | 175 in the first pass, 9 in the rerun; both code cells set in every honoured build, no unexplained window cell, far side refuted |
| withdrawn | **0** | no "code cell not set", no "possible extra cell", no far cell lacking from the code |
| inconclusive, stays held | 30 | 18: near side confirmed, but fewer than 2 usable controls for the far side; 12: no planned path (10 of them start at LE buffer I26 or I30, the LE13 / LE15 outputs) |

- **Confirmed keys:** honoured builds min 4, median 8. Usable controls min 2, **median 3** (2: 72 keys, 3: 75, 4: 22, 5: 12, 6: 3). That is below the 8 planned: near the hole the planner finds few other targets for the same source, and controls that route into v are rejected.
  - The #78 far-side minimum is 2. Tycho, 31 Dec: the 6-control bar of 29 Dec was for re-testing flagged keys, not for unflagged ones.
- **Error bound:** tiersample's 95% upper bound is 2.09% over the first pass's 175 measured. Over all 184 measured, with 0 wrong, the Clopper-Pearson bound is 1.98%.
- **Files:**
  - `p2_results.json`: per key, the result, near / far verdict, honoured builds and usable controls (and the rerun's, where there was one).
  - `confirmed.json`: the 184 switches.
- **No code cells** are in these files, and no bitstreams were pushed.
- Lifting the hold is Karl's decision. Next (Tycho): a research branch with exactly these 184 keys out of the #51 hold, its tables compared with master's, and a validation batch over row Y20.

# #116: mul one cell off in goal D: the bisect and the corpus check (1 Jan)

Report only; no table edits. Worktrees b116 (master 70aec9f), b116o (bisect) and c10lp-m116 (master c9090317, corpora).
The per-key cell lists and the bisect's per-step cell lists are derived from Quartus builds, so they stay on benny (Karl, 29 Dec): m116-run/corpuscheck.json.gz, b116o/bisect*.log. This file has the findings and counts.

## Result

- **First bad commit:** 354fb73 (26 Dec), "#78 on by default in goal D".
  - It changes only which route nextpnr takes for mul; its own codes are not wrong. 354fb73 with C10LP_ENTRY78=0 is identical to Quartus.
  - The reference didn't change: f9415b2 (16 Dec) is identical with the same Quartus.
- **The missing cell** (946,190,6), the one named in the issue, belongs to the operand tap **R4_X15_Y6 I1 -> LOCAL_INTERCONNECT_X18_Y6 I1**: an R4 into the multiplier's line 1.
  - dsp_taps.json key `18|2|1|R4|1|-3|0`. Its table code is one cell; the real code is two cells, the table's cell plus (946,190,6).
  - Corpus: (946,190,6) is set in all 4 uses of the tap, and in none of the 71 builds of the same class where line 1 is undriven.
  - This tap is in all three bad mul routes (354fb73, master, master with #78 off) and not in the good one.
- **Earlier hypothesis withdrawn:** the multiplier output hop DSP I1 -> R4_X14_Y6 I25 is also in every bad route, but its dsp_drv code is complete.
  - 24 corpus uses; both table cells are set in every use and clear in all 86 undriven builds, and (946,190,6) is not among its cells.
  - Control, the good route's I1 -> R4_X18_Y6 I12: 20 uses, also complete.
- **Why dsptaps.py dropped the cell:** it first picks each line's candidate cells, pooled over all sources, columns and row phases.
  - A cell is kept if it is set in more than 25% of the line's uses (strict) or more than 3% with a 10x lift (loose).
  - Line 1 has 322 uses over 67 source keys, and this cell is set in at most 5 of them (1.6%). So a cell used by one rare source never becomes a candidate, and that source's code is learnt short.
  - `learn()` adds a pair partner only when the loose region holds it, which it doesn't here.

## Corpus check (all four tables learnt this way)

Fresh corpora: 1000 mulx (seed 116001, all ok) and 956 romx (seed 116002, 44 builds failed), made with mapping/m9kcorpus.py (`scripts/corpus.sh`).
- Rule per key: the cells set in every use of the hop and clear in every build of the same (column, y mod 4) where its destination is undriven.
- Window: the block column and its LAB neighbours. Script: `scripts/drvcheck.py`.

| table | keys used | in the table | keys with a missing cell (>= 3 uses) | of them with >= 10 uses |
|---|---|---|---|---|
| dsp_drv.json (multiplier output selects) | 264 | 190 | **0** | 0 |
| m9k_drv.json (ROM output selects) | 262 | 63 | **0** | 0 |
| dsp_taps.json (taps into the multiplier's lines) | 3,496 | 1,496 | **176** | 13 |
| m9k_taps.json (taps into the M9K's lines) | 2,081 | 1,496 | **21** | 0 |

**dsp_taps, where the missing cells fall:**

| uses | one-cell code, missing | one-cell code, ok | two-cell code, missing | two-cell code, ok |
|---|---|---|---|---|
| 3-5 | 97 | 93 | 20 | 288 |
| 6-9 | 46 | 103 | 0 | 263 |
| >= 10 | 13 | 80 | 0 | 138 |

- The fault sits almost entirely in **one-cell** tap codes. With 6 or more uses, 59 of 242 one-cell codes lack a cell, against 0 of 401 two-cell codes.
- Keys with 3-5 uses can hold chance cells, so their counts are an upper bound.
- m9k_taps: 21 keys with 3-5 uses (or one with 6), none with 10 or more. This needs more builds before calling it.

## Could another example or design have it

- **Any design with a multiplier** whose operands reach it through a one-cell dsp_taps code that lacks its cell. mul is the only example with a multiplier.
- **rom** uses m9k_taps and m9k_drv. m9k_drv is complete here; m9k_taps has 21 doubtful keys with few uses. rom passes now.
- Why the tripwire missed it on 26 Dec: 354fb73's check (out/examples_expected.json) covers pins, lock and the three counters, not mul or rom.
- **Certificates:** none affected. The strict chip database builds neither the M9K learnt access nor the multiplier (nextpnr/c10lp_arch_gen.py: `... and not STRICT` on both), and certify refuses DSP / M9K hops (BLOCKS).

## Bisect

- `scripts/step.sh`: goal D, mul only, each commit with its own chipdb and nextpnr binary (nextpnr before d6ed0dc, nextpnr-f1 from it). Good = identical, bad = Quartus sets (946,190,6) and ours doesn't.
- Run 1: 12 commits between 354fb73 and 6d8348e are 34 cells off, not 1, so they were skipped.
  - That state comes from the #78 one-cell hop C4_X16_Y3 I17 -> R4_X13_Y6 I25, which Quartus refused (RCF error, 78/79 branches honoured); #94's refused list removed it later.
  - All 12 also miss (946,190,6).
- Run 2 (`scripts/step2.sh`): bad = the cell missing, over 53dd3d2..0c62f3c. First bad: 354fb73.

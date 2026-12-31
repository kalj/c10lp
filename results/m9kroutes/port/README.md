# m9kport (#106): the address ports' own cells, line -> PORTAADDR[k] — benny, 31 Dec

A port is not a route node, so the last hop of every address net (local line -> PORTAADDR[k]) was never subtracted. The old model is c10lp `mapping/m9kaddr.py` + `out/m9k_addr.json` (9x512 corpus): a port picks a line with two cells, a group cell and an enable cell of its bank. Offsets here are m9k-read's (frame - F[X], unrolled - row origin); the model's frames are these + 14.

## Step 1: subtract the old model (`port1.py`, `step1.json`)

Unnamed bits per block drop from 42.0 to 36.8: 9x512 35.3 -> 21.8, 18x512 47.6 -> 34.0, the other layouts barely move. The old model knows only part of the (port, line) pairs seen. Its ports are 9x512's; other layouts number their ports differently.

## Step 2: measure the codes (`port2b.py` on raw bits, `rawreg.py`; `step2_raw.json.gz`)

Two first attempts are kept for the record:
- `port2.py` / `step2.json`: contrast subtraction removes the enable cells that lines share, so every code came out empty.
- `port2b.py` on m9k-read's unnamed bits: 16 apparent disagreements with the model on 9x512. **The model was right.** The missing cells (port 0's group frames -15..-12, (260,-27), (260,-30)) are SET in every use. They never reached the unnamed list because they lie outside the reader's block region or are named by it.

**The measurement:**
- Input: raw bits beyond the baseline (lo_quartus_0000), region frames -16..-4 and 254..263, rows -40..0, from all 17,248 measurement builds.
- **Physical port = (bank, row pair).** Each row pair carries one port in bank A's frames (group -15..-11, enable -5) and one in bank B's (group 256..260, enable 261).
- **The logical PORTAADDR[k] maps to physical ports per layout.** For example, 1x8192 uses 13 physical ports: its logical 5–12 are 9x512's 1–8; logical 0–4 are further ports, with bank A at rows -16..-7. Per layout in `summary["physical ports (row pairs) per layout"]`.
- Code per (layout, logical port, line) = AND over uses, restricted to the physical port's bank frames and rows.

**Results:**
- 1,774 (layout, logical port, line) with ≥ 3 uses.
- **450 (physical port, line) pairs, each with one code in every layout (450/450).**
- **Against the old model: 179 pairs agree in every layout, 0 disagree.** 51 pairs on the model's ports are not in it, and 220 are on ports the model doesn't have.
- **Code sizes:** 1,354 have two cells (group + enable). 420 have **one cell**: lines 39, 41, 42, 44, 46, 48, 55, 57, 60, 61, 64, 67, 69, 75 and 77, a third line group that has no enable cell. To decode it, the group cell must be set AND the bank's enable cells in the port's rows must be clear. 220 pairs have one code inside another for exactly this reason.
- **Site independence:** 831 have one code at every site with ≥ 5 uses; 712 have no such site. For 231, some sites' small samples carry extra cells, mostly frames 254/255; the global code is present at every site.

## Step 3: holdout (`rawh.py`, `port3.py`, `step3.json.gz`)

The 8,624 m9k-holdout builds were not used by any input-side measurement. **They are now used up for the address ports as well.**

| Check | Result |
|---|---|
| Sweep | **1,760 pass, 0 flag**, 14 too few |
| Dual: per cell k/K over holdout builds from **all sites** whose layout leaves the physical port unused | **0 for all 1,774**, K ≥ 1,232 |
| Decode: builds where the same physical port takes another line; this code read there (two-cell: both set; one-cell: cell set and bank enables clear) | **0 for all 1,774** |
| Decode own: the rule holds in its own uses | 1,760/1,760 |
| Control: seeded one-frame moves | 20/20 flagged |

The first run of step 3 (`step3_v1_rowkey.json.gz`) keyed ports by rows only. It found 150 "wrong" decodes, all from the two ports that share a row pair (1x8192's logical 0 in bank A and logical 7 in bank B at rows -16/-15). Fixed by the (bank, rows) key.

## Step 4: what still has no name (`port4.py`, `step4.json.gz`)

After subtracting each build's measured port codes, unnamed bits per block go from **42.0 to 26.3**:

| Layout | before | after |
|---|---|---|
| 1x8192 | 32.5 | 12.6 |
| 2x4096 | 32.9 | 14.0 |
| 4x2048 | 33.5 | 15.9 |
| 9x512 | 35.3 | 20.2 |
| 9x1024 | 38.1 | 21.8 |
| 18x512 | 47.6 | 32.4 |
| 36x256 | 74.4 | 67.0 |

- Everything left is in the block routing frames 256–285, and it grows with data width.
- Almost no offset is set in ≥ 50% of a layout's builds (2 in 18x512, 1 in 36x256), so what is left follows the build, not the layout. The list by offset with its rate per layout is in `step4.json.gz`.
- **Tested and rejected:** the data-out side, q_a[k] -> its first node M4K_BUFFER (`port4b.py`). Each q index uses one fixed buffer node, and the 79 (layout, q, buffer) keys carry no cells.
- The likeliest rest is cells of routed hops in the block routing frames that have no code yet (m9k-read step 2 found nearly all unnamed bits following routing). Address bits tied to a constant and unused data ports remain to be checked.

## Step 5: site readiness for 9x512 and 9x1024 (`inhold.py`, `port5.py`, `step5.json`)

**Input-side codes on the holdout first** (`inhold.py`, `inhold.json.gz`). The m9k-holdout builds were never used for an input-side measurement; they are now used up for this too.
- Codes: m9k-contrast step 1, replaced by the contrast result where a 3+ cell code became regular. Only 1–2 cell codes are tested.
- Sweep on holdout uses; dual over holdout builds of **all sites** with the destination undriven.

| Hops into | passed | too few uses | flag | dual > 0 |
|---|---|---|---|---|
| the block's local lines | **8,261** | 5,064 | 34 | 62 |
| the control inputs | **497** | 81 | 6 | 40 |

**Readiness.** Per site and layout, every item must be reachable over codes that passed a held-out test:

| Item | Ready if |
|---|---|
| address pin k | some line l with a passed port code (layout, k, l) (step 3: sweep, dual 0, 0 wrong decodes) AND a passed hop into LOCAL_INTERCONNECT_site_Il |
| clock | some line l with a passed hop LI_l -> M4K_LEFT_CONTROL_INPUT I0/I1 AND a passed hop into l (the BLK_CLK_BUF route has no codes and is not counted) |
| output q_a[k] | its fixed buffer has an output hop with verdict "in" in the pooled output entry |

**Result: 49 of 56 sites are ready for both 9x512 and 9x1024.** The 7 others miss only **q8**:
- They are X25_Y4, Y8, Y12, Y16, Y20, Y24, Y28 (X25 with y mod 4 = 0).
- There, q8's buffer (I8) has only 2–3 output hops: those with a tested code are out on pooled survivors, the others have too few uses.
- Every address pin and the clock is ready at all 56 sites.

**Limits:**
- "Reachable" here means the block's last hop. The hop into each local line also needs its own source reachable over certified fabric codes; that is not checked.
- The clock only counts the control-input route.

## Step 5 with "in" codes only (`port5c.py`, `step5c.json`)

What counts for each item:
- **Address pin:** an "in" port code (`../in_entry/port_codes.json.gz`) AND an "in" input hop into that line (`../in_entry/entry_candidates_v3.json.gz`).
- **Clock:** the reader's clock source. BUF is seen at all 56 sites; LI -> control-input routes with "in" codes are listed.
- **Output:** an "in" hop in `../out_entry/entry_candidates_v3.json.gz` into a local line, or into an R4/C4 wire with a certified onward switch.

**Result: 19 of 56 sites are ready for both 9x512 and 9x1024.**
- Every address pin and the clock is ready at all 56 sites. Only outputs are missing (9x512, sites): q8 27, q7 12, q3 7, q6 7.
- The 19 sites: X13_Y6, Y8, Y10, Y12, Y14, Y16, Y20, Y22, Y24, Y26, Y28; X25_Y2, Y6, Y10, Y11, Y14, Y18, Y22, Y26.
- Best for a first ROM: X13_Y6, X13_Y8, X13_Y10. All have only one "in" alternative on their scarcest item.
- Gap: thin hops alone would make only 6 of 74 missing site-layouts ready (22 builds).

**What-ifs** (not applied; for the coordinator's decision):

| Assumption | Ready sites |
|---|---|
| A: the hops whose undriven-0 third cells all pass the holdout retest (134 outputs, 4 inputs) count as 3-cell codes | 20 |
| B: also, candidates set in undriven builds are not taken as code cells (the third-cell rule needs undriven 0 as well) | **38** |

Under B: 241 more outputs and 46 more inputs become "in".

## Unnamed bits vs uncoded hops (`uncoded.py`, `uncoded.json.gz`; Tycho)

Per measurement build: uncoded hops at the block (output hops and hops into the block's lines/control inputs without any code) vs unnamed bits after the port codes.
- 2.31 uncoded hops and 26.3 unnamed bits per build.
- Builds with **0 uncoded hops (5,122) still have 22.5 unnamed bits**. So uncoded hops explain only about 4 of the 26.
- The remaining bits are spread over 1,081 offsets, none in more than 30% of the clean builds. They are mostly in frames 264–284 (bank B side, above the port codes).
- They are 2–5 times more frequent with the BUF clock than with I0/I1 at X13 (e.g. [284,-5] 60–68% vs 12–15%).
- To give the uncoded hops ≥ 10 uses: 8,700 hops, 7,668 under 10, 64,630 uses missing. Not practical as a target.

## Hypothesis 3 and the reader band (31 Dec)

**Hypothesis 3** (`uncoded3.py`, `followk.py`): hops into the local lines of the LABs next to the block, and their link to the width-dependent bits.
- The count doesn't follow. Uncoded ones correlate negatively with the unnamed bits (18x512 -0.36, 36x256 -0.59).
- Per data bit (9x512), builds grouped by the first target of q_a[k]'s net:
  - **0 cells follow the data bit**; 351 follow the destination.
  - Groups whose first target is the next LAB's local line carry no unnamed cell.
  - Groups whose first target is an R4 in the block column carry 2-cell pairs that change with the R4.
- So the bits are onward switches of R4 wires starting in the block column. No extra block configuration is needed (accepted by Tycho).

**Reader band** (`lowband.py`, `lowband.json`; Tycho's m9kblock fix: the block starts at F[X]-16, not -11):
- The unnamed-bit counts above (uncoded, hypotheses 2 and 3, followk) used m9k-read's list, which starts at -11. The port search (rawreg) covered -16..-4.
- On all 25,872 builds at all 56 sites:
  - (-13,-29) is **clear in 25,872/25,872 used blocks and set at 1,422,960/1,422,960 unused site-builds**.
  - No other cell in frames -16..-12 behaves so.
  - (-14,-34), (-13,-34) and (-13,-30) are set everywhere.

## Step 5 with output entry v4 (`port5d.py`, `step5d.json`)

Same rules as step 5c, outputs from `../out_entry/entry_candidates_v4.json.gz`.

**48 of 56 sites are ready for both 9x512 and 9x1024** (19 before the contrast). Missing:
- X13_Y1 q7; X13_Y9 q3.
- X25_Y4 q7; X25_Y8 q7.
- X25_Y12 q6 q8; X25_Y16 q6 q7 q8; X25_Y20 q6 q8; X25_Y28 q8.

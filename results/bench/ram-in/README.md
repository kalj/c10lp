# RAM inputs (#106): switches into the M9K block's lines at the RAM positions (31 Dec, benny)

**Goal (Tycho):** enough evidence at six positions (X13 and X25, rows Y9, Y10, Y11) for every input pin of a 512x9 RAM to have a way in.

**Builds (step A):**
- research/106-ram ae005aa, build type `ramp:sdpold:SITE:SEED` (write port A, read port B, old data), seeds 200-499 per position: 1,800 builds, all ok.
- Each build is lib/xdev.py plus Quartus's routing back-annotation (mapping/m9kcorpus.one).
- Even seeds measure, odd seeds test.
- Bitstreams and the lists of their set bits stay on benny.

## RAM outputs with a varied onward path (sdpoldq, 1 Jan 04:20)

**Why:** in the ramp design each read bit always went on the same way, so a switch's third cell (the onward hop's cell) was set in every use and the switch stayed out. Tycho's `ramp:sdpoldq:SITE:SEED` mode (research/106-ram 0294b86) gives each read bit q[i] its own register s[i], placed from the seed.

**Builds:** 3,360 sdpoldq builds, all 56 positions × seeds 1000-1059, 0 failed (`scripts/ramp2.py`, `conv2.py`, `aq.sh`, `aq2.sh`).
- The first 180 builds, X13 Y9-Y11, were checked before going on. Of the 24 third-cell outs there, 20 are used in them, and all 20 have their third cells clear in some use.
- Tycho's example: X13_Y9 I18 -> R4_X10_Y9 I30 goes on to C4_X10_Y10, R4_X6_Y9 and R4_X7_Y9, never LI_X12_Y9 I37, and (456,92,5) is clear in all 4 uses.

**Chain:** the same as the 56-position run, over the old and new builds together (`scripts/outallq.sh`, `finalq.py`). Same rules, stop rule, class key (y mod 4) and checks 1 and 2; nothing relaxed.

**Builds read per mode** (the route pattern `ramp-(\w+?)-` counts sdpoldq):

| step | sdpold | sdpoldq | sdpold forced | total |
|---|---|---|---|---|
| codes (measurement halves) | 2,400 | 1,680 | 1,440 | 5,520 |
| pool X13 | 2,400 | 1,680 | 1,545 | 5,625 |
| pool X25 | 2,400 | 1,680 | 1,150 | 5,230 |

**Chain steps:**
- Codes: 2,997 switches measured; controls A and B pass. Ownership: 1,338 two-cell codes.
- Checks 1 + 2: 586 of 1,338 ok.
- Pool controls: every class back on all four variants (X13 115 classes, X25 106).

**Results, after checks 1 + 2** (`x13_out_candidates.json.gz`, `x25_out_candidates.json.gz`; `out_cover.txt` per position):

| | X13 | X25 |
|---|---|---|
| **in** | **207** (26 before) | **196** (13 before) |
| out: third cell | 25 (127 before) | 19 (120 before) |
| out: check 1 (no block / cell outside the block) | 327 | 320 |
| out: class too small to pool | 36 | 43 |
| out: held | 13 | 7 |
| thin | 72 | 73 |

- **Still no position has 2 or more in for every buffer I18..I26** (X13 0 of 28, X25 0 of 28).
- The main reason is now check 1: many main outputs go into R4 wires with no ROM input into the wire or its other-column twin, so there is no block to check against.
- X13 Y9-Y11 short buffers, every destination with its uses and reason: `out_short_x13_y9_11.txt`.

**Recheck of every "in" switch** (Tycho's item 3; `scripts/recheck.py`, `recheck_all.json`):
- Scope: the four files, inputs (x13/x25_entry_candidates) and outputs (these), 1,329 "in" switches.
- Sweep and dual computed over all 10,855 builds: sdpold 4,800, sdpoldq 3,360, forced 2,695.
- **Worse verdicts: 0.**
- Control: C4_X12_Y8 I18 -> LI_X13_Y9 I65 (out, see the note above) fed in as "in" is caught, with dual k = 7 of 10,704.

## X25 with three-cell write-enable codes (1 Jan 03:05)

`x25_entry_candidates.json.gz` now has this result: same procedure and write-enable rule as X13 below.
- Builds: all builds up to the end of the X25 WE-group top-up (523 builds, `scripts/weplan2.py`, WE-group lines only, all three rows).
- Codes: from all even-seed builds; controls pass. Pooled test on the X25 builds only.
- **Sweep and dual** (both columns, as the codes): 166 WE codes pass, 7 too few. 114 three-cell codes contain their site's selection cell.
  - 1 WE sweep flag, LI_X25_Y10 I49 -> I11 as before: left out and listed in the file.
  - 1 LI switch with dual > 0 is at X13, not in this file.

| X25 | LI | WE |
|---|---|---|
| in | **404** | **55** |
| out: class too small to pool | 1,480 | 88 |
| out: codes differ between the sites of the class | 3 | 0 |
| out: held (claim untested) | 26 | 0 |
| thin | 251 | 23 |

- **Three-cell WE in at all three rows:** lines 18, 20, 25, 26, 29, 31, 33, 54, 58, 62, 66, 74, 76, 83 (14 of 18). Lines 16, 22 and 35 are in at Y9 and Y10; line 79 at Y10 and Y11.
- Classes: 253 pooled, all with equal codes and no surviving cell; controls 253/253 back on all four.
- The class with codes differing between rows, C4_X25_Y6/7/8 I16 -> LI_X25_Y9/10/11 I10, stays out (stop rule).

## X13 with three-cell write-enable codes (1 Jan 01:34)

`x13_entry_candidates.json.gz` now has this result. It replaces the 00:22 X13 file: same procedure, plus the write-enable rule below. X25 keeps its 00:22 file until its top-up is done.

**Write enable** (LOCAL_INTERCONNECT -> M4K_LEFT_CONTROL_INPUT I11), Tycho 1 Jan:
- Every measured WE code at a site contains one common cell, the WE **selection cell**. It is (-7,-31) relative to the block: "write enable" in out/m9kram_ports.json on research/106-ram.
  - X13_Y9 (510,121,5), Y10 (510,191,5), Y11 (510,10,4); X25 the same cells in frame 1178.
  - Found as the cell most WE codes of the site share: 25-28 per site.
- For a WE-group line (16 18 20 22 25 26 29 31 33 35 54 58 62 66 74 76 79 83), the switch's code is **three cells**: the selection cell, plus the line's row and group cells in I11's multiplexer.
- `scripts/raminhold3.py` takes, for LI -> I11 only, 3-cell codes that contain the site's selection cell; all three cells are the code. Switches into lines keep the 2-cell rule.
  - Codes of 4+ cells stay out (X13/X25 WE group: 5 with 4 cells, 1 with 7).
  - The one-cell-plus-selection lines (not in the WE group) stay in the file as before; they are not usable.
- **Dual K = test builds with no route into I11 at all, for all three cells** (as for every switch: the multiplexer's output undriven).
  - The row and group cells are I11's own multiplexer cells, so other lines in the same row or group set them.
  - Checked at X13_Y10 (301 test builds):
    - with only the line undriven (K 173-247 per line), the group cell reads set in 51-101 builds and the row cell in 7-16;
    - with I11 undriven, all three cells read 0.
  - A first run with "line undriven" for the row and group cells dual-failed all 95 three-cell codes. It was stopped and is not counted.
  - K with I11 undriven is about 1,500 per site (test builds of all six sites).
- **Sweep and dual:** 149 WE codes pass (95 three-cell), 14 too few.
  - 1 three-cell sweep flag, left out and listed: LI_X25_Y10 I49 -> I11 (6 test uses, dual 0.07%).
- `scripts/rampool3.py`: rampool2 plus controls on 3-cell classes too, and RAM_COL (one column's builds).

**Builds:** the earlier 3,160, plus the WE-only top-up (`scripts/weplan.py` / `weplan2.py`, chain [line, I11]) read when this run started.
- X13: 884 planned, stopped at about 600 to drop lines outside the WE group; then a 168-build WE-group top-up.
- X25: 523 WE-group builds.
- Codes from all even-seed builds (3,918 input hops; controls pass). The pooled test uses the 2,277 X13 builds.

**X13 result:**

| verdict | hops |
|---|---|
| LOCAL_INTERCONNECT: in | **416** |
| M4K_LEFT_CONTROL_INPUT (WE): in | **51** (39 three-cell) |
| LI out: class too small to pool | 1,239 |
| LI out: held (claim untested) | 46 |
| LI out: a code cell is supported in another hop's code | 1 |
| LI thin | 237 |
| WE out: class too small to pool | 74 |
| WE thin | 24 |

- **Three-cell WE in at all three rows:** lines 18, 22, 31, 33, 35, 74, 76, 79, 83 (9 of 18). Lines 16, 20, 54 and 66 are in at two rows; lines 25, 26, 29 and 58 at one.
  - E.g. line 18: uses (measurement, test) Y9 36/26, Y10 25/25, Y11 25/14.
  - Line 74: Y9 20/20, Y10 27/25, Y11 24/19.
- The 12 two-cell WE "in" are one-cell-plus-selection lines (not in the WE group; not usable).
- Classes: 258 pooled, all with equal codes and no surviving cell; controls 258/258 back on all four (3-cell classes included).
- 0 classes with codes differing between rows. Claims: 143 no evidence, 2 supported, 3 contradicted.

## Step C over everything (1 Jan 00:22): X13 and X25, ramp + forced builds

This replaces the X13-only result of 1b9de11, which is kept below for the record.

**Builds** (3,160):
- the 1,800 ramp builds;
- step B (`scripts/ramforce2.py`): 720 forced builds at X13 (seeds 1040-1759) and 600 at X25 (seeds 1800-2399), the three rows in turn.
  - Each forced build is a ramp base with up to 12 probes in one fit, each probe on its own line: WE through a listed WE-group switch (or a usable WE-group line), plus one listed switch from Tycho's ram_force.json (0db20f3) per pin of each group.
  - Quartus kept 7,103 of 8,525 forced routes at X13 (83%) and 6,100 of 7,161 at X25 (85%); a forced route that is not kept leaves Quartus's own route, an ordinary use.
- 40 trial builds at X25_Y10 (the first WE driver).
- Even seeds measure, odd seeds test, as before.

**Procedure:** as below, run by `scripts/stepc.sh`:
- codes: m9kcodes_in.py, now over routes/A + forced A;
- sweep and dual: `scripts/raminhold2.py`, over routes/B + forced B;
- pooled test: `scripts/rampool2.py`, over all.
- rampool2.py has the pool3 uint8 count fix (`../../m9kroutes/pool3fix/`): the third-cell counts are int. Nothing else changed.

**Results:**
1. **Codes:** 3,485 input hops measured (1 cell 1,284; 2 cells 2,088; 3+ 113). Controls: undriven fake hop empty, other source differs 5/5: **pass**.
2. **Sweep and dual:** 1,777 LI and 48 WE passed; 255 + 5 too few.
   - **3 sweep flags, left out and listed:**
     - C4_X12_Y9 I11 -> LI_X13_Y9 I71
     - C4_X24_Y8 I13 -> LI_X25_Y10 I55
     - R4_X23_Y10 I19 -> LI_X25_Y10 I17
   - The 4th flag of the intermediate pass, R4_X22_Y11 I31 -> LI_X25_Y11 I45, is not tested here: with a 4th measurement use its code shrank to one cell (one-cell codes stay out).
3. **Pooled test:**

| verdict | X13 | X25 |
|---|---|---|
| LOCAL_INTERCONNECT: in | **318** | **315** |
| M4K_LEFT_CONTROL_INPUT (WE): in | 0 | **3** |
| out: class too small to pool | 300 | 364 |
| out: held (a claim by another hop's code is untested) | 43 | 22 |
| out: codes differ between the sites of the class | 0 | 3 |
| thin | 242 | 215 |

- **In, per row:**
  - X13: Y9 103, Y10 112, Y11 103 (R4 221, C4 97).
  - X25: Y9 108, Y10 106, Y11 104 (R4 181, C4 134, WE 3).
- **Every hop that was in before is still in.** The 6 old third-cell outs at X13: 4 in, 2 thin. They were set by the count bug, not by evidence.
- **Codes differ between rows, left out and listed** (stop rule): C4_X25_Y6/Y7/Y8 I16 -> LI_X25_Y9/Y10/Y11 I10, one class.
- Classes: 387 pooled, all with equal codes and no surviving cell; controls 386/386 back on all four.
- Claims: 130 no evidence, 9 contradicted.
- No hop that is in has a dual above 0.
- **Lines with a way in, per position:**
  - WE group: 7-9 of 18;
  - A0 group: 9-10 of 20;
  - other lines: 27-29.
- **Write enable** is still short. The 3 that are in are LI_X25_Y10 I53 and I68, and LI_X25_Y9 I71, -> I11. Only 7 of 29 WE lines at X13, and 2 of 28 at X25, have 10 uses per half at all three rows.
  - A WE-only top-up is running: `scripts/weplan.py`, 884 builds at X13 and 839 at X25, chain [line, I11], up to 13 uses per row and half.
  - Step C reruns after it.
- `x13_entry_candidates.json.gz` and `x25_entry_candidates.json.gz`: same format as before.

## The first X13 result (31 Dec, 1b9de11): ramp builds only

The procedure is the one of `../../m9kroutes/in_entry/` on these builds. `scripts/conv.py` writes the builds' routes in the m9kroutes2 format.

1. **Codes:** mapping/m9kcodes_in.py, unchanged, on the 450 even-seed builds: per hop, the window cells set in every use, minus those set in up to 300 builds with the destination undriven (same site first). At least 3 uses.
   - 1528 input hops measured. Code sizes: 1 cell 549, 2 cells 928, 3 43, 4+ 8.
   - Controls: an undriven fake hop comes out empty (5/5), and another source into the same line differs (5/5): **pass**.
   - Unlike the ROM entry there is no contrast step: one layout, no oversized codes taken further. One-cell codes are left out.
2. **Sweep and dual** on the 450 odd-seed builds (`scripts/raminhold.py`, a copy of m9kport/inhold.py), 2-cell codes only:
   - every code cell is set in every test use (at least 3);
   - per cell k/K over the test builds of all sites with the destination undriven.
   - Result: {"LOCAL_INTERCONNECT: passed": 771, "LOCAL_INTERCONNECT: too few": 135, "M4K_LEFT_CONTROL_INPUT: passed": 16, "M4K_LEFT_CONTROL_INPUT: too few": 6}. **No sweep flag, no dual above 0.**
3. **Pooled far test, controls, claims, third cell** (`scripts/rampool.py`, a copy of m9kh-run/pool3.py, MODE in), on all 900 builds.
   - Class key: (source kind, source I, dx, dy, destination kind, destination I, column), **pooled over the three rows** (pool3's key had y mod 4).
   - n-1 rule over the 3 rows. Claims are made against all measured codes, these RAM codes included.

| verdict | hops |
|---|---|
| LOCAL_INTERCONNECT: in | 152 |
| LOCAL_INTERCONNECT: out: class too small to pool (< 3 sites or < 10 other-site uses) | 306 |
| LOCAL_INTERCONNECT: out: held: a claim by another hop's code is untested | 29 |
| LOCAL_INTERCONNECT: out: third cell (out as a 2-cell code) | 6 |
| LOCAL_INTERCONNECT: thin | 278 |
| M4K_LEFT_CONTROL_INPUT: out: class too small to pool (< 3 sites or < 10 other-site uses) | 13 |
| M4K_LEFT_CONTROL_INPUT: thin | 3 |

- **In: 152** switches into the block's lines: X13_Y9 47, Y10 54, Y11 51; from R4 86, from C4 66.
- **Classes:** 156 pooled. All have equal codes over the three rows and **no surviving cell**. 0 classes have codes differing between rows.
- **Controls:** {"all sites: back": 156, "all sites, 3 sites: back": 156, "all but one: back": 156, "all but one, 3 sites: back": 156}.
- **Claims:** {"no evidence": 62, "contradicted": 8}. 29 hops are held because a claim by another hop's code is untested.
- **Third cell:** 6 hops are out as 2-cell codes.
- **Write enable** (LOCAL_INTERCONNECT -> M4K_LEFT_CONTROL_INPUT I11): no switch has enough uses (13 out as too small to pool, 3 thin). The forced builds of step B are for these.

**Stop rule (Tycho):** a switch whose code differs between rows, or that reads set in a build that doesn't use it, is left out and listed, never repaired. At X13 neither occurs: no class has codes differing between rows, and no switch has a dual above 0.

Its file (`x13_entry_candidates.json.gz` at 1b9de11) had the same format as `../../m9kroutes/in_entry/entry_candidates_v3.json.gz` (class code, sweep, dual, uses, witness builds, pooled far test with rates, verdict and reason per hop).

## Out of the block: port B read data, M4K_BUFFER I18..I26 (1 Jan 01:53)

**Why (Tycho):** a RAM's read data bit k leaves through M4K_BUFFER I(18+k) in all 34,614 uses of his 3,846 sdpold + 30 sdpany builds. A ROM uses I(k).

**Procedure:** the ROM out entry's, on the RAM builds (ramp 200-499 + forced + top-up).
- Even seeds measure (routes/A, gA, fA: 2,340 builds); odd seeds test (routes/B, gB, fB: 2,155 builds).
1. **Codes:** `scripts/ramout_codes.py`, a copy of mapping/m9kcodes.py at ae005aa. Changes: .rbf files from several folders; only hops out of I18..I26.
   - 72 of the 207 used hops had no measuring window: their destination has no known source in out/exists_hops. 70 are R4 wires three columns left of the block (R4_X10 / R4_X22), carrying 8,950 uses.
   - For those, the window is the frames of the ROM entry's measured codes into wires of the same kind, column and row (m9k_codes_out_own), +-2, and **all bytes**. The ROM's bytes +-2 or +-10 missed them: e.g. X13_Y9 I24 -> R4_X10_Y9 I28 has its code at (781,86,5) (782,87,5), below the ROM's bytes.
   - Such hops are marked "window" in the codes.
   - Control A (undriven fake hop) PASS 5/5. Control B: no other source into the same destinations with a code, so 0/0.
   - Then mapping/m9kown.py with table_20dfaa0. Result: 150 two-cell codes with >= 10 uses; 1 empty (I25 -> R4_X10_Y9 I22, 308 uses).
2. **Sweep, site dual, all-site dual, far search:** `scripts/ramoutentry.py`, a copy of m9kh-run/outentry.py; the site tests as m9kholdout.py, inline.
   - Class code = the site's own 2-cell code. All-site dual K >= 1,846.
3. **Pooled far test, third cell, claims:** `scripts/rampool_out.py`, a copy of pool3.py MODE out with the int fix.
   - Class key pooled over the rows (no y mod 4). The RAM output codes join the claims.
4. **entry106:** the 10 entry106 switches out of I18..I26 at the six positions. 9 are used in these builds, **all 9 with the same code**. The 10th (X25_Y11 I19 -> R4_X26_Y11 I5) is not used here.

**Result: not enough.** Tycho's bar is, at each X13 position, every buffer with >= 2 switches in, to different destinations. No buffer reaches it.

| | in | out: class too small to pool | third cell | surviving cells | < 3 test uses |
|---|---|---|---|---|---|
| X13 | **15** | 52 | 6 | 6 | 1 |
| X25 | **3** | 52 | 15 | 0 | 0 |

- **X13 in:** each row has one switch per buffer I18, I21, I23, I25 (LI_X14, lines 25 19 16 21) and I26 (LI_X12 line 12). I19, I20, I22 and I24 have none.
- **X25 in:** I26 -> LI_X24 line 12 at each row.
- **Why the R4 switches can't pool:** the main R4 destination of a buffer is a different R4 track at each row. E.g. X13 I18 -> R4_X10 I30 at Y9, I27 at Y10, I33 at Y11. The class key holds the track index, so each class has one site.
  - The ROM entry pooled by y mod 4 over 28 rows. Y9, Y10 and Y11 are three different y mod 4.
- **Third cell / surviving cells:** these hit the LI_X14 switches of I19, I20, I22 and I24, and most LI_X26 ones at X25. They are out as the stop rule says.
- Per buffer, the destinations Quartus uses with their (measurement / test) uses and verdicts: `out_short.txt`.

## Out of the block at all 56 positions (1 Jan 02:40): still not enough

This replaces the Y9-Y11 result above in `x13_out_candidates.json.gz` and `x25_out_candidates.json.gz`: all 28 positions per column.

**Builds:** ramp:sdpold at the 50 other positions (X13 and X25, every row except Y9-Y11), seeds 200-259: 3,000 builds, 0 failed. Added to everything before.

**Chain** (`scripts/outall.sh`):
1. ramout_codes.py: 606 hops, control A pass.
2. m9kown.py.
3. **Tycho's two checks on the windows** (`scripts/ramout_check.py`, per hop in `out_check.json`):
   - (1) the code lies in one 4-frame x 2-row mux block with the ROM entry's codes into the same wire. With fewer than 2 such codes, the same wire at the other column is added, frames shifted by 668. The ROM codes are trusted, so one is enough.
   - (2) where the ROM has another source into the very same wire, the codes differ.
   - 290 of 606 hops pass both; the rest are out and listed, with the reason.
4. ramoutentry (out entry).
5. `scripts/rampool_out4.py`: pool3 MODE out with **the ROM's class key (y mod 4)** and the int fix.
   - Classes pool 3-7 sites. Controls: every control comes back (X13 61/61, X25 33/33).
   - Tycho checked in his sdpold builds that the R4 three columns left has the same track at every row with the same y mod 4.

**Result:** X13 **26 in**, X25 **13 in**. No position has two switches in for every buffer I18..I26. Per position and buffer: `out_cover.txt`.

| X13 | hops |
|---|---|
| in | 26 |
| out: third cell | 127 |
| out: ROM-window check (no block: no ROM input 48, ROM inputs not in one block 27) | 75 |
| out: class too small to pool | 46 |
| out: surviving cells | 26 |
| thin | 17 |
| out: held claim | 9 |
| out: < 3 test uses | 2 |

- X25: in 13, third cell 120, class too small 83, ROM-window checks 38, surviving cells 18, held 5, thin 1.
- Tycho's example X13_Y9 I24 -> R4_X10_Y9 I28, code (781,86,5) + (782,87,5), is in: pooled over 5 sites, both checks pass.

**Why so many third cells: the fixed ramp design.** In every ramp build the read data takes the same path onward, so the onward hop's cells travel with the buffer's switch.
- Example: X13_Y9 I18 -> R4_X10_Y9 I30. Its "third cell" (456,92,5) is set in 157/157 test uses and 0/318 builds with the wire undriven.
  - In all 157 uses the wire goes on to LI_X12_Y9 I37.
  - The released table gives (456,92,5) to R4_X11_Y9 I31 -> LI_X12_Y9 I37, i.e. the onward hop.
- Every third cell is a table cell of another switch: X13 in 46 of the 127 third-cell outs, X25 in 99 of 120.
- The others are mostly several cells at a time (up to ~20), in the fixed logic that takes the data (LI destinations).
- These stay out, as the stop rule says.
- More builds of the same design won't separate them. That needs builds where the onward path of each read bit varies.

**Note (1 Jan 03:15):** the X25 WE run's sweep/dual (all builds) found one LI switch with dual > 0: C4_X12_Y8 I18 -> LI_X13_Y9 I65, code (496,71,4) + (498,112,5), dual 1/2,090.
- Its cell (496,71,4) reads set without the switch in c10_016__ramp-sdpold-X13_Y11-s4249__vidor.
- It was already out in the X13 file ("a code cell is supported in another hop's code"); the new evidence is recorded on it.
- Its class (dx -1, dy -1) has no other row in the file. No "in" switch changes.

## X13 with the 3,020 X13_Y11 top-up builds (1 Jan 09:30): `x13_entry_candidates_c5.json.gz`

Step C again (`stepc5.sh`, `raminhold5.py`, `rampool5.py`) over the same route snapshot as `x13_entry_candidates.json.gz`
(files older than 1 Jan 00:43:30; the codes step on it reproduces the earlier codes file exactly) plus the 3,020 X13_Y11 builds
of seeds 5000-8019 (`conv3.py`: even seeds measure, odd seeds hold out). 3,580 X13 builds in the codes step (was 2,277).

| | pushed file (ee1ab925 / 23208e7) | c5 |
|---|---|---|
| LOCAL_INTERCONNECT in | 416 | 538 |
| M4K_LEFT_CONTROL_INPUT in | 51 | 65 |
| pooled classes | 258 | 286 (codes differing 0) |
| claims contradicted | 3 | 4 |

- In before and out now: 0. The 467 hops in both files have the same class code.
- The 136 newly in: 122 LI + 14 WE-group; before 106 "thin", 23 absent, 7 out.
- C4_X12_Y8 I18 -> LI_X13_Y9 I65 (the 23208e7 note) is not in the c5 file (not in).
- Loaded (m9kramentry with the pushed X25 entry and out files): X13_Y11's thinnest inputs have 12 (WE), 13 (B0), 14 (D0, D1)
  ready lines, and no pin needs a LUT (the pushed file: WE 3, B0/D0/D1 7, seven pins through a LUT).
- Not yet the default: `x13_entry_candidates.json.gz` is unchanged, so every table load stays as it was until Tycho swaps it.
  The 100-design comparison (same X13_Y11 seeds, old vs c5 file) runs now.

## For review: ready lines per input pin and position, pushed X13 file vs c5 (1 Jan ~10:00)

What the numbers are: `mapping/m9kramentry.py` (at e9893b6) loads the entry and out candidate files, checks every switch against the
released table, and writes out/m9kram_strict.json. Per position, `pins` lists for each block input pin (A0-A8 write address, B0-B8
read address, D0-D8 data, WE write enable) the block lines that may drive it: a line counts when its switch into the pin is in, and
the line itself can be driven from an LE output over certified switches. "(LUT)" = m9kramentry's `from`: the pin can only be
reached through a LUT in the LAB next to it. "ready" = every pin can have a line of its own at the same time, every data bit has a way
out, and the position is ready for a ROM.

Both columns come from the same load (the pushed X25 entry and both out files, --switches c10lp-bl5/out/strict_switches_goald.json);
only the X13 entry file differs: `x13_entry_candidates.json.gz` (old) or `x13_entry_candidates_c5.json.gz` (c5). The X25 positions
don't depend on it (same in both; a difference would be shown as "(old n)"). Made by `ready_table.py`.

| pin | X13_Y9 old | X13_Y9 c5 | X13_Y10 old | X13_Y10 c5 | X13_Y11 old | X13_Y11 c5 | X25_Y9 | X25_Y10 | X25_Y11 |
|---|---|---|---|---|---|---|---|---|---|
| A0 | 11 | 12 | 11 | 11 | 11 | 15 | 11 | 10 | 10 |
| A1 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| A2 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| A3 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| A4 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| A5 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| A6 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| A7 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| A8 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| B0 | 12 | 12 | 8 | 8 | 7 (LUT) | 13 | 9 | 9 | 9 |
| B1 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| B2 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| B3 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| B4 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| B5 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| B6 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| B7 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| B8 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| D0 | 12 | 12 | 8 | 8 | 7 (LUT) | 14 | 9 | 9 | 9 |
| D1 | 12 | 12 | 8 | 8 | 7 (LUT) | 14 | 9 | 9 | 9 |
| D2 | 12 | 12 | 8 | 8 | 7 (LUT) | 14 | 9 | 9 | 9 |
| D3 | 12 | 12 | 8 | 8 | 7 (LUT) | 14 | 9 | 9 | 9 |
| D4 | 11 | 12 | 11 | 11 | 11 | 14 | 11 | 10 | 10 |
| D5 | 11 | 12 | 11 | 11 | 11 | 15 | 11 | 10 | 10 |
| D6 | 11 | 12 | 11 | 11 | 11 | 15 | 11 | 10 | 10 |
| D7 | 11 | 12 | 11 | 11 | 11 | 14 | 11 | 10 | 10 |
| D8 | 12 | 12 | 8 | 8 | 7 (LUT) | 14 | 9 | 9 | 9 |
| WE | 11 | 11 | 6 | 6 | 3 (LUT) | 12 | 9 | 9 | 9 |
| ready | True | True | True | True | True | True | True | True | True |
| pins through a LUT | 0 | 0 | 0 | 0 | 7 | 0 | 0 | 0 | 0 |

- A1-A8 and B1-B8 have 20 ready lines everywhere, both files (the ROM entry's lines).
- The thin pins are A0, B0, D0-D8 and WE. With the old file X13_Y11 had WE 3, B0 / D0-D3 / D8 7, and those seven pins only through
  a LUT. With c5 they have 12-15 and none needs a LUT. X13_Y9 gains one line on A0 and D4-D7; X13_Y10 doesn't change.
- Weakest position with c5: X13_Y10 (WE 6; B0, D0-D3, D8 8), then X25_Y9-Y11 (9 each).

### Old vs c5 on the same 100 X13_Y11 designs (e9893b6, nextpnr d569b76f)

`x13cmp.py` (the first 100 seeds >= 845000 that romval puts at X13_Y11; 9x512 RAM, RV_RAM=1), in two worktrees that differ only in
the X13 entry file (`setupcmp.sh`; `cmp.sh` runs both at once, --jobs 7 each, started 09:42 next to other runs):

| | certified | identical | DIFFERENT | time |
|---|---|---|---|---|
| c5 (tables c8bda2e1dee94274) | 100 of 100 | 100 | 0 | mean 22 s per design; 621 s wall for all 100 |
| old (tables 6ee0dc248b5b141c) | 5 of 5 done | 5 | 0 | 474-624 s per design; stopped after 5 done (09:54, Tycho), not counted as failures |

## Evidence table from the benchmark RAM designs: `entry106ram_seen_bench.json` (Kepler's review, Tycho 1 Jan 11:15)

`mapping/m9kused.py --ram --table` from research/106-ram 6f63ecd9 (C10LP_GOALD=1 C10LP_RAM106=1), in a scratch copy (`git archive 6f63ecd9`
with links to the designs' files; no checkout written to). It has the same form as out/entry106ram_seen.json on the branch.

| batch | certified + identical | in the table |
|---|---|---|
| ram-val b1 (c10lp-ram106) | 536 | 536 |
| ram-small-val a, b, sanity (c10lp-rs106) | 297 + 281 + 12 | 590 |
| ram-narrow-val b1 + sanity | 295 + 12 | 0: files gone |
| ram-comb-val 9-bit, narrow, sanity | 254 + 276 + 22 | 0: files gone |

- **1,126 designs, 0 left out by m9kused** (each compared identical again, and its switches belong to its file).
- 6 positions for 512 words (X13_Y11 37 designs, the others 99-100) and 6 for 16-256 words (96-100 each).
- 547 of the 1,048 RAM entry switches are used (the committed table has 407), and 2,372 port codes.
- **Missing: the 825 designs of ram-narrow-val and ram-comb-val.** Their worktrees (c10lp-rnv106, c10lp-rc106) were retired at 10:04 this
  morning (retire.sh, after their results were pushed), and their ypnr_*, quartus_*_forced.rbf and decoded_*.pkl went with them. The records
  are still in results/bench/ram-narrow-val and ram-comb-val. Getting these designs back needs a rebuild (romval, same seeds).
- One table, not two joined with --merge: m9kused writes a table only when some design has 512 words, which ram-small-val's don't. So both
  sets went into one scratch copy (their design names don't overlap).

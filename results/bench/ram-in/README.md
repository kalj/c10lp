# RAM inputs (#106): switches into the M9K block's lines at the RAM positions (31 Dec, benny)

**Goal (Tycho):** enough evidence at six positions (X13 and X25, rows Y9, Y10, Y11) for every input pin of a 512x9 RAM to have a way in.

**Builds (step A):**
- research/106-ram ae005aa, build type `ramp:sdpold:SITE:SEED` (write port A, read port B, old data), seeds 200-499 per position: 1,800 builds, all ok.
- Each build is lib/xdev.py plus Quartus's routing back-annotation (mapping/m9kcorpus.one).
- Even seeds measure, odd seeds test.
- Bitstreams and the lists of their set bits stay on benny.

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

# Status

Updated 2026-12-13 12:40. Day-by-day detail: RESEARCH_LOG.md; review points: GitHub issues on kalj/c10lp.

## Summary

**Goals** for the 10CL016 (Arduino MKR Vidor 4000):
- **(A) Quartus-free blinky**: reached 2026-11-25.
- **(B) Verilog → Yosys → nextpnr → our assembler → a working bitstream, without Quartus**: reached 2026-12-01.
- **(C) Full reliability without Quartus**: a file the flow certifies is correct by construction; every bit it sets is
  measured or proven; anything else is refused. **Met 2026-12-10, released as tag goal-c (2026-12-11).** Since the
  release, fail-closed fixes only: one cell spelling in the switch model (#13), and 3,235 switches at the die's edges
  no longer certified (#40: rules and class codes offered wire indices the edge columns / rows don't drive; strict db
  now c53c7854..., 196,754 switches). The five examples re-routed and were re-recorded on the board 2026-12-13: all
  pass, and each file is bit-identical to Quartus's build with our routing forced. **Not covered by the certificate:**
  an async clear's release timing; `make design` warns when an async clear drives >= 2 registers over ordinary routing
  (no recovery / removal check; #38).
- **(D) One mode, the whole chip** (the current goal, defined 2026-12-11): one database of verified entries only,
  placement and routing anywhere on the die, every result certified, no penalty against today's standard mode.
  Switch codes solved per position class from many builds, as Project X-Ray / Prjtrellis do. Criteria D1-D6 below.
- **Later (E onward, agreed order):** carry chains, all block-memory modes, multipliers, PLLs, global clocks; a timing
  model; general I/O and pin constraints; the other Cyclone IV E / Cyclone 10 LP dies; usability.

**Where things stand**
- **Works today:** `make design V=FILE TOP=MODULE`: LUT logic, registers with enable / async / sync clear, inputs
  D1..D4, output D5, one ROM and an 8 × 8 multiply. Twelve designs run on the board.
- **Goal C validation** (`docs/VALIDATION.md`, generated from the committed results): since the rule fix of 2026-12-09 16:45
  **1,446 certified fresh designs, every one bit-identical to Quartus's build, 0 false**. Fixes since (#13, #40,
  2026-12-12 / 13) only removed switches; none of these designs used a removed one (the one exception, see #40, was
  bit-identical every time it was used). The designs come from three generators (the original one;
  a broader one with multi-level logic, async / sync clears, enables, fan-out and many observed registers, #3; an
  enable-line batch, #4), in 25+ regions of the measured neighbourhood X4-X9 / Y8-Y14. Outside it nothing certifies in
  goal C (no certifiable pin path to D5 from there). The record has exercised 6,586 of the 199,283 strict switches (#5).
- **Goal C gap found and closed fail-closed (#47, 2026-12-14):** a registered LE whose combinational output is also used got no output select from the assembler (Quartus sets one at the LE's frame +8). Goal C certified such a design (examples/combout_issue47.v) and only the equivalence check refused it; none of goal C's 2,230 certified validation designs has the configuration. Strict mode now refuses it.
- **Scope of goal C's record (#5, the user's decision):** goal C certifies only inside its measured area X4-X9 / Y8-Y14; its 0-false validation and its rules / class codes are validated there only. The same tables used elsewhere (goal D) are not covered by goal C's record (#40).
- **Goal D coverage** (C10LP_GOALD=1, 2026-12-15 02:30, after benny r3-127: 92,300 builds, 60,593 keys): **36.0% with two
  tests**, **46.0% provisional**, **18.0% unverified**. The **existence gate** is on: a solved class code certifies a
  switch only where that key's switch is shown to exist (routed in a corpus build or honoured when forced;
  out/goald_exists.json, 45,967 keys; about 5,900 switches never shown). 271 short C4-step keys stay held (#46); row
  pooling dropped. **"Two tests" is not completeness:** both data sources solve a code from the cells that distinguish a
  hop from its neighbours; mapping/completeness.py (with a positive control) is the check for cells a code lacks.
- **Goal D error bounds:** held-out builds 1 failing of 2,240,725 uses (r3-110); whole-window check on Quartus's own
  bitstreams, over all 37,393 corpus builds: **0 failing of 508,991 conclusive uses** on the r3-113 table (30,344 keys
  tested, 2026-12-13; the corrected test, #27: an unknown routed hop at either end makes a use inconclusive), every key
  that ever failed rejected (27); 84,008 uses (14%) inconclusive and **1,487 keys inconclusive in every use**
  (certified without this check having judged them; bounded by direct measurement instead); direct
  measurement of random samples: one-data-source tier 0 wrong of 269 (95% bound 1.4%), keys the whole-window check
  can't judge 1 doubtful of 264 (2.1%), the new position classes 0 of 264 (1.4%).
- **Goal D validation (D4):** 930 fresh designs with C10LP_GOALD=1: 812 certified, 801 Quartus-identical,
  **11 false**: rd81076 (#40, fixed); 9 in batch 5 from row-pooled keys (#46, pooling dropped); rd89007 in batch 6
  (#47: a registered LE's combinational output had no output select; fixed in the assembler, strict refusal until Kepler
  agrees). Since: batch 7 (existence gate) 91 / 91 identical, batch 8 (r3-127 merged, gate refreshed) 93 / 93, 0 false.
- **Waiting for you:** the r3-114 merge (the permission check stopped it; it overwrites four tracked worker tables in
  out/ and the merged goal-D table, as after every campaign); whether goal D adds row-pooled keys (step 1b); whether goal D gets a table of directly
  measured codes (#45 part 2).
- **Running now:** the no-region-box experiment (plan step 2, 30 designs
  placed anywhere on the die); benny r3-114 (campaign A to 82,300 builds, aimed at the hole zone the planner had
  skipped).
- **Open issues:** #5 (validation spread: 4,859 of goal C's 17,646 class keys exercised by validated designs, 27.5%; no goal-C certificate outside the measured area yet), #45 (directly measured codes: 36 in the goal-D table), #46 (row pooling dropped, the user's decision;
  271 short C4-step per-row keys held for a guard), #47 (rd89007: an unmodelled output select, a goal-C gap, refused in strict mode now; the 1,718-key hold waits for Kepler).
- **benny r3-114 done** (82,300 builds; 63,229 keys solved; held-out 3 failing of 2,952,123 uses, 29 failing keys,
  which the merge rejects). **Merge pending:** the merge overwrites tracked tables and the permission check stopped
  it; waiting for the user. r3-115 (the row-pooled solve) is queued on benny.
- **Second machine (benny):** a Claude Code worker on a Ryzen 9 7950X through the private queue kalj/c10lp-queue
  (`docs/WORKER.md`), at up to 90%; no resets since the new PSU (2026-12-07).

## Goal D: one mode, the whole chip

Done when all of these hold with frozen tables:

| # | Criterion | Today |
|---|---|---|
| D1 | **One mode:** `make design` has no strict / standard switch; every build uses verified entries only (measured, proven, or solved per position class from the corpus without ambiguity or contradiction); certificate, decode and equivalence proof run on every build; what can't be built from verified entries is refused | two modes |
| D2 | **Whole chip:** placement and routing anywhere on the die (no region box); the verified database offers at least 99% of the standard database's LAB routing switches that are not refuted, chip-wide. Refuted (the user's rule, 2026-12-11): Quartus refused the switch in two or more probes forcing it in different designs, each probe with a comparable forced hop Quartus accepted in the same build; the switch appears in no Quartus corpus build and no fuzz build (probes only after the back-annotation fix 0904d88); listed with its probes in a committed file, its size stated here. Untested switches stay in the denominator. Refuted so far: none (the file doesn't exist yet) | under the acceptance rule (selection / evaluation halves, >= 3 held-out uses at >= 2 positions, two data sources' codes agreeing): verified chip-wide **36.4% with two tests** (35.6% measured / rules, 0.8% solved codes accepted from both data sources: Quartus corpus and fuzz) plus **46.4% provisional** (solved, one data source); 17.6% unverified (2026-12-13, after benny r3-113; #40's edge guard took ~2,500 switches out). Error on the worker's untouched evaluation half: 1 failing use of 2,240,725 (r3-110). |
| D3 | **No penalty:** on the same fresh designs at least today's standard-mode success rate and goal C's strict rates; designs of at least 100 registers build; build time no worse than today | goal C: the measured area, up to ~37 registers; goal D (broader generator): 97% certified in its top regions, 83% spread over 45 regions |
| D4 | **Correctness:** 0 false certificates in at least 500 cross-checked fresh designs placed all over the die; the composition set (C3) extended chip-wide, exact | goal C: 0 false in 1,446 since the rule fix of 2026-12-09 16:45 (later fixes only removed switches no validated design depended on), near the measured area (`docs/VALIDATION.md`). Goal D (C10LP_GOALD=1, 2026-12-13): 230 fresh designs, 187 certified, 186 Quartus-identical, **1 false** (rd81076: a goal-C edge rule, issue #40, fixed); certified in 50+ regions, 253 boxes outside the measured neighbourhood now reachable (goal C: 1); 1,463 solved-code uses confirmed bit for bit |
| D5 | **Silicon:** at least 5 designs placed in different parts of the die pass on the board, never compared to Quartus | 5 / 5 in the area |
| D6 | **Reproducible:** fresh-clone test and regress, as C7 | met for goal C |

**Plan for the rest of goal D (2026-12-13, agreed with the user after comparing with X-Ray / Prjtrellis / IceStorm /
Mistral):**
1. **The tail by enumeration, not by growing random corpora:** count the unsolved class keys, then force a few builds
   through one instance of each (RCF forcing, as X-Ray's targeted fuzzers and Trellis's per-arc fuzzing do) and solve
   from those. Random campaigns now add 1-2 points a night. Track coverage per class key beside D2's per-switch figure.
2. **Measure D3 directly:** route goal-D designs with no region box at all; the failures show which missing switches
   matter (nextpnr-xilinx / Trellis route only documented pips and route fine with some missing).
   **Measured (2026-12-14, out/wholedie_goald.json, 20 of 30 designs before a timeout stopped the run):** 7 certified,
   7 identical; **only 1 refused for unmeasured switches**; 12 failed routing in the few LABs next to the pins that
   the pin-path library reaches (X4-X7, Y5-Y6: pin-fed LUTs and the output LUT may sit only there). So for small
   designs the limit is pin access, not core coverage: step 3 comes before more core coverage for D3.
   **Output pin (2026-12-14):** the library has 213 output paths (mostly X1-X20); 60 have every hop certified under
   goal D (X2-X11 mostly), 79 are one hop short (54 distinct hops: 41 not measured, 8 next to the hole, 5 refused by
   Quartus). Inputs are not the limit: each input pin reaches 247-426 LABs over X1-X40. **r3-116** (measurehop): only
   11 of 49 measurable (its planner can't route nets into R24 / the pin column / from far LE buffers: an output-side
   forcemeasure is needed: `mapping/outforce.py`, r3-118 queued); 4 confirm the model, 7 contradicted it, which led
   to #44 (the model had copied the next hop's cells; never certified).
   Measured codes for these paths need a goal-D-only table (goal C takes fail-closed fixes only).
3. **Far-side reach (D4):** a long-wire (R24 / C16) and pin-path forcing campaign; today goal D certifies only where
   the pin paths reach (X0-X19).
4. **Structural class audit:** find every row / column where codes or wire numbering change and give it its own class
   before validation finds it (edges, spines, the hole, M9K / DSP neighbours: #40 was such a case).
**Step 1 counted (2026-12-13 23:00, out/coverage_keys.json):** the 117,393 unverified switches fall into 56,343 class
keys. The 92,268 never solved are spread thin: 52,338 keys, 46,025 of them with only 1-2 switches, so forcing them key by
key would cost tens of thousands of builds. Our goal-D keys are close to per-instance there; X-Ray / Trellis keys are per
tile type. So step 1 becomes: (a) the cheap part first, 4,005 keys already solved but not accepted or refused by certify
(25,125 switches, 3.5% of the chip; half of them in ~1,000 keys), one forcing build per key to confirm or reject;
(b) for the never-solved, coarser keys (pool positions whose codes agree, as the tile-type projects do) before any
forcing. **Measured on the 59,911 accepted keys:** with the same column class, codes agree across row classes in
98.6% of comparisons, and 437 of the 505 exceptions are LE_BUFFER -> R4 (the LE's R4 driver is row-dependent, as goal
C's r4drv rule); the special rows Y1 / Y2 / Y27 / Y28 agree with the ordinary rows in 6,928 of 6,929 keys (LE -> R4
aside); +spine differs in 4%, +spine+sp in half. **So the key loses its row class** for every kind but LE_BUFFER -> R4
and +spine keys: the specimens of all rows of a column class pool, which should solve much of the 61,000 never-solved
switches in special rows and special classes. Safety stays with the acceptance tests: a pooled key whose rows
disagree shows as conflicting specimens and is not solved; held-out builds and the whole-window check judge the
pooled codes as before; the result is a new solve (benny), compared key by key with today's table before any merge.
**r3-115 (2026-12-14), pooled except LE_BUFFER -> R4: rejected.** Held-out failing keys 888 (per-row keys: 29), 39
failing uses of 2.74 M (per-row: 3 of 2.95 M); all 31 evaluation-half failures and 854 of 888 selection-half failures
were hops into R4 from any source. Other target kinds: 13,110 pooled keys, 0 evaluation-half failures. **r3-117**
pools every kind except hops into R4 and is tested the same way; nothing pooled is merged before that test.
**r3-117: passes** (failing keys 35 vs 29 per-row; 1 failing of 2.89 M evaluation uses vs 3 of 2.95 M). Next: the
coverage it adds, then a decision on switching the key (a key-scheme change for goal D: certify, coverage, holdout and
the merge all use classsolve.key_of). **Coverage (read-only):** per-row + pooled tables together would take
unverified from 17.6% to 11.0% (47,079 switches; part of it r3-114's unmerged corpus); pooled alone loses 35,410
per-row switches, so both tables, per-row first. Waiting for the user's decision.
Clean room stays: Mistral (Cyclone V) took its routing from Quartus's own databases; we measure everything instead.

Milestones and where they stand (2026-12-13):
- **D-R1** chip-wide solver per position class: **working**: the Quartus corpus (39,960 builds) and benny's fuzz
  campaign (62,300 builds, 72,300 next), selection / evaluation halves, whole-window check, own classes for wires
  starting outside LABs, next to the grid's hole and at the spine columns; 59,066 accepted keys.
- **D-R2** direct measurement for what the corpus can't settle: random-sample bounds per tier (above); targeted fuzz
  for unsolved classes continues with each campaign.
- **D-R3** chip-wide placement: the connectivity table builds for the whole die in 11 minutes (`labconn.py --radius 4`);
  the strict placer's cost bug (#11) stays opt-in until the placer is reworked here.
- **D-R4** one mode (standard mode removed, README): not started.
- **D-R5** validation (D3, D4), board (D5), clone test and release: goal-D batches started (230 designs).

## Milestones

| Milestone | State |
|---|---|
| (A) Quartus-free blinky | done 2026-11-25 |
| M1 vertical routing · M2 I/O cells · M3 register controls · M4 combination lock · M5 timing model | done 2026-11-25..28, all on the board |
| M8 M9K ROM in the flow | done 2026-11-30, board 16/16 |
| M9 long wires (R24, C16) in the database | done 2026-11-30 |
| M6 first build exact without the correction loop | done 2026-12-01: 115/120 fresh designs (96%) |
| M7 baseline from models | done 2026-12-01: rules for 96.6% of the core + a defaults table; byte-identical |
| M10 multipliers (DSP) | done 2026-12-01: 8 x 8 multiply on the board 16/16 |
| (B) Verilog → bitstream without Quartus | done 2026-12-01 |
| (C) full reliability without Quartus | done 2026-12-10, released as tag goal-c (criteria C1-C7 below) |
| **(D) one mode, the whole chip** | **current: criteria D1-D6, milestones D-R1..D-R5 (section "Goal D")** |
| M11 more I/O and clocks | later (needs a new test-bench sketch; user 2026-11-26: not now) |

## Details

### Goal C: full reliability without Quartus

A certified file is correct by construction. Every bit it sets comes from one of:
- **the baseline**, generated and byte-identical to Quartus's;
- **a proven rule**: LUT masks, LE modes and controls, the die-wide routing rules, each a complete decode or checked
  against all corpus uses with 0 contradictions;
- **a measured switch**: a mux code measured with the RCF oracle (Quartus forced to use exactly that switch), every
  input of the mux, so shared cells are part of the measurement. Codes are accepted **per position class** (tile
  type, the Trellis / X-Ray standard; user 2026-12-01): measured identical at 3 or more positions of the class, then
  valid at every position of it. Classes: column class (X mod 8), row phase (Y mod 4), with special columns (X12,
  X29 before the clock spine, the M9K / multiplier neighbours) and the die edges as classes of their own.
  Two further kinds of measurement (docs/DECISIONS.md, with how the anchor projects handle each):
  - **per position by correlation** (Project X-Ray's method, `mapping/iomatch.py`): the cells set in every corpus
    build that routes the hop and in none where its target wire is unused, with negatives that route its companion
    hops, two agreeing halves, and every cell within one LAB area; used for the pin paths' long-wire hops (1,131 codes);
  - **corners pooled over the regular classes** (user 2026-12-03): codes measured identical in >= 2 classes apply in
    every regular class **where Quartus routes that turn** (existence differs by class, codes don't: 2026-12-04).

No bit rests on a pattern learnt from random designs and extrapolated to a new position. Strict mode builds
nextpnr's database from measured switches only, so every route it finds is certifiable; a design that needs anything
else is refused. What remains are three stated, tested assumptions: all positions of a class have the same codes
(every new measurement must match its class's code; legality evidence is positive only: a refusal in a probe
doesn't show a switch is absent, 2026-12-02),
separate muxes' settings are independent (SRAM configuration), and
Quartus's forced build is the reference. Strict mode also leaves out LE13 / LE15 as sources inside their LAB (no
local feedback: none in ~33,000 Quartus builds) and offers only pin paths whose every hop is certifiable.

Done when all of these hold with frozen tables:

| # | Criterion | Today |
|---|---|---|
| C1 | **By construction:** strict mode certifies only files whose every set bit is baseline, proven rule or a switch code measured for that position's class (identical at >= 3 positions of the class, no contradicting measurement anywhere); `certify.py --strict` lists the source of every bit | pins, lock and cnt_en strictly certified and bit-identical to Quartus (2026-12-03/04); after the LAB-grid-hole fix (class codes don't apply next to the hole) **pins still certifies, lock and cnt_en no longer route in their regions** (their regions or pin paths run next to the hole); fresh random designs: 18% certify (round 3) |
| C2 | **Coverage:** every switch kind the flow uses (LAB lines, R4, C4, corners, long wires, pin paths, clock, M9K and multiplier ports) measured over a region large enough that at least 90% of small (3-8 registers) and 70% of bigger (10-37 registers) fresh designs place, route and certify in strict mode | **met 2026-12-10**: small designs 95% (947 / 1,000; 286 / 300 on the current tables); bigger designs **98%** (196 / 200 fresh, r3-070), all bit-identical and proven equivalent, with the connectivity-aware placement in the measured area (X4-X9, Y8-Y14) and clock enables built from logic when a pin enable can't reach the LABs (`C10LP_NO_ENA`). Scope (the user, 2026-12-09): logic, registers, clock and I/O; M9K and multipliers after goal C |
| C3 | **Assumptions tested:** composition (designs combining many measured switches at once) exact against Quartus in every case of a test set | **met 2026-12-10; 19 / 19 at the release (r3-073)**: `mapping/c3set.py`, 19 fixed designs (examples, dense LAB lines, wide fan-out, long chains, mixed control sets, crossing routes, counter beside logic): 17 certified, 17 / 17 bit-identical to Quartus and proven equivalent, 0 differing; 2 refused (budget) |
| C4 | **Validation:** 0 false certificates among at least 300 strict-certified fresh designs, each cross-checked by Quartus afterwards (a check on the assumptions, not the proof) | validation rounds (mapping/strictval.py, fresh random designs, each certificate cross-checked by Quartus): **round 1** 18 certificates, 6 false (the LAB grid's hole: fixed); **round 2** 161 certificates, 1 false (rd5591: the r4r4 rule incomplete beside the clock spine: fixed); **round 3 (2026-12-05): 1,900 fresh designs, 356 certified, 356 / 356 bit-identical, 0 false: met** (`out/strictval_r3_all.json`). Later rounds found more false certificates (the C4_X5_Y9_I22 episode, mostly cross-check artifacts; r4r4 keys with Quartus corrections; LEs across a plane boundary; a constant-input LUT), each closed; the full list with causes is `docs/VALIDATION.md` (generated from the committed result files). Since the last rule fix (2026-12-09): 830 certified, all bit-identical, 0 false. Soft grade: 1 false in about 190 |
| C5 | **Independent checks:** every certified file passes the decoder (each set bit explained, no unknown bits) and decompiles to a netlist proven equivalent to Yosys's | pins, lock and cnt_en (2026-12-04): every set bit explained, decompiled netlist proven equivalent; validation round 3: **all 356 certified fresh designs decompiled and proven equivalent** (at first 41 false alarms: a too-shallow proof, fixed 2026-12-05 with deeper induction and a miter fallback; all 41 rechecked). Open for C5: the decoder's unknown-bit report on Quartus corpus builds (not held out: the same corpus fed the tables) |
| C6 | **Silicon:** at least 5 new strict-certified designs, never cross-checked, pass on the board | **met 2026-12-09**: pins (16/16), lock (24/24), cnt_en, cnt_clr, cnt_sclr (counting at 2.865 Hz, enable / async clear / sync clear hold) on the board, strict-certified files never compared to Quartus (checks before loading: certificate, full decode, equivalence proof, periphery as the cross-checked build; `--c6` in the board tests; hashes data/c6_sha256.txt) |
| C7 | **Reproducible:** a fresh clone with Quartus unreachable builds and certifies the examples byte-identically; `make regress` passes | **met 2026-12-10**: `flow/clonetest.sh` (fresh clone, Quartus and corpus unreachable, nextpnr pinned at c54af70 with `nextpnr/route-caps.patch`): 5 / 5 examples certified and byte-identical to their silicon-passed files, strict database identical; deterministic route caps (no wall-clock limit decides a route): byte-identical at load 15; `make regress` 7 / 7. cross-machine: the worker builds the five byte-identical (r3-067) |

### Milestones toward C

| # | Milestone | State |
|---|---|---|
| R1 | **Soft certification:** every hop graded by evidence (die-wide rules, per-key evidence from 12,611 Quartus corpus builds and cross-checked designs, legality per hop kind, a ledger of verified hops); `make design NOCHECK=1` prints the verdict; `make regress` | done 2026-12-01: latest fresh runs small 57/60, bigger 27/40 certified, all exact; about 190 soft certificates, 1 false (rd1824, before the legality check) |
| R2 | **Measurement harness:** a general RCF-oracle enumerator: for a mux at a position, force each input in turn (many non-interfering muxes per build), record cells and legality; checked against today's models where those are clean | done 2026-12-01 (LAB-line selects): 99% of checkable measured codes equal the model's, repeats identical; pitfalls designed out (shared mux cells, stray pairs, the target LE's own cells: codes must hold with both LE slots N0 / N14, contamination between probes); drivers with their own layout (isolated sources): 1,307 codes equal the model's |
| R3 | **Measured classes:** LAB-line selects for every position class (3 positions each), then drivers, corners, continuations; class table and `certify.py --strict` on it | under way (~65%): class tables above, from the peeling decoder (~28,000 corpus builds) and RCF-oracle probes (~45,000 forced fits), plus correlation codes for the pin paths. Targeted probing of the long tail is slow (Quartus refuses about half the forced hops; many are used in fewer than 6 of the corpus builds) |
| R4 | **Strict database:** nextpnr built from measured switches only (plus proven rules); small designs place, route and certify by construction (C2 for small) | started 2026-12-02 (~40%): (as of 2026-12-05; later figures in `docs/VALIDATION.md`); certify rate ~25% (regions chosen per design: a strict D5 output path and the design's pins covered). Pin paths measured by correlation; regions chosen by strict connectivity (regionscore.py); strict database without the M9K / multiplier libraries. Open: the counters with a clear (cnt_clr, cnt_sclr): the clear must enter every register LAB on certain lines, and their other inter-LAB connections hit the long tail |
| R5 | **Decoder and equivalence:** decoder with unknown-bit report; decompile to a netlist and prove it equivalent to Yosys's (C5) | started 2026-12-03 (~60%): decoder (flow/sdecode.py: strict switches + clock / control / LE rule bundles), connectivity check (flow/sconnect.py), decompiler + equivalence (flow/snetlist.py: registers paired by name, induction depth 5, miter fallback): the validation certificates proven equivalent (the early rounds' proof failures were decompiler gaps, since fixed: `docs/VALIDATION.md`, RESEARCH_LOG.md) (a mutation check rejects every reachable LUT-bit flip). Next: the unknown-bit measure on Quartus corpus builds (not held out) (after mithro's prjuray fork) |
| R6 | **Composition and validation:** C3 test set; 300 strict-certified fresh designs cross-checked (C4) | ~40%: validation pipeline (mapping/strictval.py); **C4 met 2026-12-05** (round 3: 356 certificates, 0 false; rounds 1-2 found 7 false, two holes, both closed). Open: C3 test set |
| R7 | **Wider coverage:** the region extended for bigger designs; M9K and multiplier ports, pin paths, clock measured (C2 complete) | |
| R8 | **Silicon and release:** 5 strict-certified designs on the board, clone test, frozen tables (C6, C7) | |

How the other open toolchains do it (sources read 2026-12-01, RESEARCH_LOG.md): IceStorm decompiles each bitstream and
proves it equivalent to the source in Yosys, and trusts its database because every vendor bitstream decompiles to
equivalent Verilog; Trellis and X-Ray decode vendor builds and flag bits no database entry explains ("unknown"), and
their fuzzers enumerate every setting of a mux rather than sampling random designs. R2-R4 are that enumeration.

### Components

| Component | State | Estimate |
|---|---|---|
| Bitstream format, CRCs, LUTs, LE configuration | decoded; byte-exact assembly of whole designs | ~95% |
| Routing inside a LAB | die-wide rules, exact | ~95% |
| R4 (horizontal) | drivers, continuations, taps | ~90% |
| C4 (vertical) | drivers, taps, corner turns R4 ↔ C4, C4 → C4; refusals per position | ~80% |
| Long wires R24 / C16 | database wires, 352 learnt hop keys (held out 4,903 / 4,906 right) | ~75% |
| Clock | global clock over all LAB-clock regions and both spine segments, to registers and the M9K | ~75% |
| Control signals | enable, async / sync clear; enable + sync clear in one LAB not yet | ~75% |
| I/O | D1..D4, D5 as nextpnr cells over a pin path library; all 624 I/O slots classified | ~55% |
| Memory (M9K) | ROM through the whole flow; RAM not yet | ~70% |
| Multipliers (DSP) | 8 x 8 unsigned multiply (the corpus's operand shape) through the flow, on the board; other widths / signed not yet | ~70% |
| nextpnr integration | uarch, database from our models (~4 min parallel build), `make design` | ~95% |
| Timing model | from Quartus timing reports; nextpnr 11-16% above Quartus | ~65% |
| Baseline from models | rules (LAB pattern, M9K / multiplier / spine columns, I/O slots, pin functions) for 96.6% of the core cells; the rest and the periphery in data/defaults_10cl016.json | ~95% (rules: core ~97%, periphery 0%) |

### On the board

All exact against Quartus's build with our placement and routing forced (except one RCF-mode bit), timing positive,
gate PASS, periphery identical before loading.

| Design | Flow | D5 |
|---|---|---|
| blinky, 3 LABs in one row | `make blinky` (our own placer) | 2.8608 Hz |
| blinky, 3 LABs in one row | `make npnr-blinky` | 2.8607 Hz |
| blinky over X6 / X8 / X10 (R4) | ypnr `--labs` | 2.8610 Hz |
| blinky over rows 3 and 7 (C4) | nextpnr, forced row split | 2.8610 Hz |
| blinky, output pin as a nextpnr cell | `make npnr-blinky-io` | 2.8611 Hz |
| D1..D4 → registers → D5 | `make npnr-pins` | 16/16 |
| counter with enable / async clear / sync clear from D1 | `make npnr-cnt-en` / `-clr` / `-sclr` | all right |
| combination lock on D1..D4 | `make npnr-lock` | 24/24 steps |
| 16-word ROM, address from D1..D4 | `make design V=examples/rom.v TOP=rom` | 16/16 (twice) |
| 8 x 8 multiply in an embedded multiplier, operands from D1..D4 | `make design V=examples/mul.v TOP=mul` | 16/16 (twice, two routes) |

### M6 in detail (done)

- Fresh 60-design measurements (none seen before; exact against Quartus's forced build):

  | | first build exact | unroutable | exact after corrections |
  |---|---|---|---|
  | 2026-11-29, before long wires | 50/60 (83%) | 7 | 53/60 |
  | 2026-11-30, with long wires | 53/60 (88%) | 0 | 57/60 |
  | 2026-11-30, relearnt corner / C4 tables (rd700-759) | 48/60 (80%) | 0 | 59/60 |
  | 2026-11-30, A/B old vs relearnt tables (rd800-844) | 40/45 vs 40/45 (89%) | 0 | 40 vs 42 |
  | 2026-12-01, A/B 3 vs 5 uses per key (rd900-944) | 37/45 vs 39/45 | 0 | 43 vs 42 |
  | **2026-12-01, strict tables (rd1000-1059)** | **58/60 (97%)** | 0 | 59/60 |
  | **2026-12-01, strict tables (rd1100-1159)** | **57/60 (95%)** | 0 | 60/60 |

- Reached with long wires in the database (M9) and stricter evidence per key (5 uses at 3+ positions) for
  long-wire hops, corner turns and C4 taps.
- Bigger designs (5-37 LEs): first build 10/20 (rd1200-1219), 17/20 a day later (rd1300-1319, the corrections learnt
  meanwhile carry over); all route and end exact. A corner corpus (X1-7, Y2-6) didn't help (A/B 16 vs 17).
- Also open: freeze the learned corrections so builds are reproducible; designs of 30-60 LEs; the correction loop can
  overwrite a verified correction with a refusal learnt with another route.

### M7 in detail (done)

`basegen.py --write` (`make baseline`) builds the all-zero baseline without Quartus: rules 1-5 give 24,182 of the
25,037 core cells (96.6%); `data/defaults_10cl016.json` adds the other 855, clears 2 and holds the periphery frames'
19,068 set bits, all as positions of unknown meaning (the approach of Project Trellis's base configs and X-Ray's
required features). The output equals Quartus's build byte for byte (SHA-256 checked on every run). Shrinking the table:
the periphery from `periph.py`'s per-pin models, then the I/O tile cells.

### Working rules

Each task gets a time box; when it stops producing results it is parked with a note. Each milestone ends with a board
run, or a byte-exact check where the board can't show it. The test bench stays as it is (D1..D5) until it limits us.

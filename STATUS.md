# Status

Updated 2026-12-11 13:30 (after the external review, PR #1).

## Summary

**Goals** for the 10CL016 (Arduino MKR Vidor 4000):
- **(A) Quartus-free blinky**: reached 2026-11-25.
- **(B) Small Verilog designs → Yosys → nextpnr → our assembler → a working bitstream, without Quartus**: reached
  2026-12-01 (Quartus is now only the optional cross-check).
- **(C) Full reliability without Quartus**: a file the flow certifies is correct by construction, every bit it sets
  measured or proven, never inferred from statistics; anything else is refused. **All criteria met (2026-12-10).**
  C1 by construction; C2 coverage: small designs 100% (300 / 300, r3-072), bigger designs 98-99% (196 / 200, 99 / 100); C3 composition set 19 / 19
  exact; C4 0 false certificates (1,112 certified since the last rule fix, each bit-identical to Quartus's build, 46 of them on a recheck; `docs/VALIDATION.md`); C5 every certified file
  decoded and proven equivalent; C6 5 / 5 strict-certified designs pass on the board without any Quartus comparison;
  C7 fresh clone with Quartus unreachable byte-identical, deterministic routing, same files on both machines, regress
  7 / 7. Scope (the user, 2026-12-09): logic, registers, clock and I/O; memory and multipliers come after goal C.
  Released: tag goal-c (2026-12-11; tables of strict chip database 58337dbd...; clone test 5 / 5, C3 19 / 19 on the release commit).
- **(D) One mode, the whole chip** (defined 2026-12-11 with the user): like IceStorm and Trellis, the toolchain just
  works: one database of verified entries only, placement and routing anywhere on the die, every result certified by
  construction with no rate or size penalty against today's unverified standard mode; standard mode removed.
  Acceptance as Project X-Ray / Prjtrellis practice (the user, 2026-12-11): switch codes solved from the corpus per
  position class, unambiguous and contradicted nowhere. **Current goal; just started.** Section "Goal D" below.
- **Later (E onward, agreed order):** carry chains, all block-memory modes, multipliers, PLLs, global clocks; a timing
  model; general I/O and pin constraints; the other Cyclone IV E / Cyclone 10 LP dies; usability (placer in nextpnr,
  command line, packaging).

- **Works today:** `make design V=FILE TOP=MODULE` turns a Verilog file into a bitstream: LUT logic, registers with
  enable / async / sync clear, inputs D1..D4, output D5, one ROM (`$readmemh`, up to 512 × 4) and an 8 × 8 multiply. Twelve designs run
  on the board, among them a combination lock, a ROM and a multiply.
- **How reliable:** strict certification (`make design ... STRICT=1`): a file is produced only if every bit is
  baseline, a proven rule or a measured switch code, and only if it decodes completely and its decompiled netlist is
  proven equivalent (both use the assembler's codes: self-consistency, not a test of the codes). Validation
  (mapping/strictval.py, one generator, one measured area): since the last rule fix 830 certified fresh designs, every
  one bit-identical to Quartus's build, 0 false; earlier rounds found false certificates, each listed with its cause and
  fix in `docs/VALIDATION.md` (generated from the committed result files). Small designs 100%, bigger 98-99% certified.
  The soft grade (statistical, standard mode) remains for everything else.
- **No Quartus needed:** `make baseline` generates the empty design (rules + a defaults table, byte-identical to
  Quartus's); `make design ... NOCHECK=1` runs with no Quartus at all.
- **Focus (user 2026-12-01): goal C**, full reliability instead of best effort. More features (RAM, multiplier
  shapes, pins) wait until then. Criteria and milestones below.
- **Later, for bigger designs** (user 2026-12-04: after goal C): carry chains in the flow (arithmetic mode is mapped
  and works on silicon, but adders and counters are plain LUTs today), wider placement regions (now a few LABs near
  the pins), then RAM, more multiplier shapes, PLL / more clocks and more I/O. Today's ceiling: a few dozen LEs.
- **Waiting for you:** a board run of the re-routed strict cnt_en (96648aa0...; issue #40's fix removed 706 edge switches and the router took another route: certified, Quartus-identical, timing positive), to re-record the example.
- **Running now:** goal D. The corpus index counted each frame's CRC bytes as configuration (fixed 2026-12-11):
  most "missing cell" failures were checksum bits (120 of the worker's 134 failing keys). After the fix: residual on
  the evaluation half 1 of 1,100 accepted keys here (0.013% per use) and 1 of 36,228 on the worker (1 failing use of
  371,147). Merged (coordinator + the worker's campaign A, 52,300 fuzz builds after r3-108, with keys for wires starting
  outside LABs): 57,727 keys (1,053 by both machines); chip-wide **36.7% verified with two tests, 44.5% more
  provisional**, 18.9% unverified (C10LP_GOALD=1; 2026-12-13). r3-108's evaluation half: 0 failing of 1,873,252 uses. An
  independent campaign B (8,000 builds) agrees on 27,752 of 27,754 shared keys: reported as "replicated", not as a
  second test (the user's decision, 2026-12-12). Whole-window check on Quartus's own builds (mapping/wwcheck.py, 10,000 corpus
  builds): on the r3-100 merge 46 failing uses of 128,387 conclusive (0.036%); every failing key stays rejected (26 so
  far), and on the r3-108 merge 1 failing of 135,027 (0.001%); **22,653 uses (14%) are inconclusive** (an unknown routed hop nearby, mostly next to I/O paths and long
  wires), so that rate holds for known surroundings only. The keys the check could never judge (1,240, inconclusive in
  every use) are **bounded by direct measurement** instead: a random 300 forced through their switch (benny r3-106),
  264 measured, 263 confirmed, 1 with a possible extra cell (now rejected): **error rate below 2.1% (95% upper bound)**
  (issue #27). A random sample of the one-machine tier measured directly (300 keys,
  forced routes with control builds; mapping/tiersample.py, benny r3-098): 267 confirmed, 2 with extra cells that
  belong to the target line's use (set in every corpus build driving it), 0 wrong of 269 measured: **error rate below
  1.4% (95% upper bound)** for the keys the fuzz planner reaches (31 of 300 couldn't be measured). **Goal C note:** one released table, out/measured_iopath.json (long-wire hops of the pin paths), was made by
  the same reader as the corpus index; all 76 strict codes in it were re-checked without CRC bytes (issue #26): 75
  confirmed (sharing-robust corpus re-check, direct measurement with forced routes, or a Quartus-identical build), the
  R24 one corrected from direct measurement; the examples stay byte-identical to the silicon-passed record. How every
  released pin-path code is supported apart from correlation: out/iopath_support.json (issue #8). **Goal-C class codes checked on Quartus's builds
  (issue #7, 2026-12-12):** the class acceptance wrote off supersets, so a code missing a cell couldn't fail it. The
  whole-window check (mapping/wwcheck.py --goalc; 10,000 corpus builds, none used to make these codes) can: of 6,445
  class / driver codes, 2,786 had conclusive uses (19,028): **0 failed**, neither a missing nor an extra cell. (A first
  run reported one driver code contradicted; that was the check reading a cell the empty design already sets as
  unset; the code measured directly at that position, 16 / 16, is right.) 3,659 codes had no conclusive use there:
  for those the three-position acceptance stands as it was. **Validation broadened (2026-12-12):** a
  broader generator (issue #3: multi-level logic, async / sync clears, enables, fan-out, Q the parity of up to 8
  registers; benny r3-103) and an enable-line batch (issue #4: 99 / 99 identical, 76 with the enable slot in use). The
  broader batch first showed 36 "false certificates", all async clears: Quartus had promoted each clear to a global
  network, overriding the routing the cross-check forces; with that promotion off (flow/ycheck.py, issue #38) all 36
  are bit-identical on the same files, as are the examples; a fresh batch under the corrected check (r3-105): 175 /
  175 identical, 64 with async clears (#38 closed). The record so far exercised 5,823 of 199,989 strict switches (out/validated_switches.json, issue #5); outside
  the X4-X9 / Y8-Y14 neighbourhood nothing certifies yet (no certifiable pin path to D5 from there). **Open review
  issues** (GitHub, kalj/c10lp): #5 (validation spread), #40 (edge driver rule: fixed, cnt_en awaits a board run), #11 closed (the user: the
  corrected placer delta stays opt-in, revisited with D-R3); #24 closed (2 fits per build, 13% faster).
- **Second machine:** a Claude Code worker session on a Ryzen 9 7950X, through the private queue kalj/c10lp-queue
  (`docs/WORKER.md`); this weekend at 80% (16 parallel fits). Four
  abrupt resets under load on 2026-12-02/03 (power transients likely; the PSU is an old Corsair RM1000); with ECO mode
  105 W and a new BIOS, none for about two days, then two more on 2026-12-05 (~02:14 and ~06:23, 16 min after the user resumed it), both at light load; resumed, and a new PSU is on order (user, 2026-12-05). **New PSU installed 2026-12-07** (resumed at 75%). It restarts its session itself after a reset and stops after two
  within 2 h.

## Goal D: one mode, the whole chip

Done when all of these hold with frozen tables:

| # | Criterion | Today |
|---|---|---|
| D1 | **One mode:** `make design` has no strict / standard switch; every build uses verified entries only (measured, proven, or solved per position class from the corpus without ambiguity or contradiction); certificate, decode and equivalence proof run on every build; what can't be built from verified entries is refused | two modes |
| D2 | **Whole chip:** placement and routing anywhere on the die (no region box); the verified database offers at least 99% of the standard database's LAB routing switches that are not refuted, chip-wide. Refuted (the user's rule, 2026-12-11): Quartus refused the switch in two or more probes forcing it in different designs, each probe with a comparable forced hop Quartus accepted in the same build; the switch appears in no Quartus corpus build and no fuzz build (probes only after the back-annotation fix 0904d88); listed with its probes in a committed file, its size stated here. Untested switches stay in the denominator. Refuted so far: none (the file doesn't exist yet) | under the reworked acceptance rule (selection / evaluation halves, >= 3 held-out uses at >= 2 positions, two machines' codes agreeing): verified chip-wide **36.7% with two tests** (35.6% measured / rules, 1.1% solved codes both machines accepted) plus **44.5% provisional** (solved, one machine); 18.9% unverified (2026-12-13, after benny r3-108). Error of accepted keys on the worker's untouched evaluation half: 2 of 45,500 keys, 2 failing uses of 734,942 (after the frame-CRC fix of 2026-12-11; before it, 0.113% per use, nearly all checksum bits read as cells). |
| D3 | **No penalty:** on the same fresh designs at least today's standard-mode success rate and goal C's strict rates; designs of at least 100 registers build; build time no worse than today | strict mode limited to the area, up to ~37 registers |
| D4 | **Correctness:** 0 false certificates in at least 500 cross-checked fresh designs placed all over the die; the composition set (C3) extended chip-wide, exact | goal C: 0 in 1,363 since the last rule fix, near the measured area (`docs/VALIDATION.md`). Goal D (C10LP_GOALD=1, 2026-12-13): 230 fresh designs in three batches, 187 certified, 186 Quartus-identical, **1 false** (rd81076: a goal-C edge rule, issue #40, fixed); certified in 50+ regions, 253 boxes outside the measured neighbourhood now reachable (goal C: 1); 1,463 solved-code uses confirmed bit for bit |
| D5 | **Silicon:** at least 5 designs placed in different parts of the die pass on the board, never compared to Quartus | 5 / 5 in the area |
| D6 | **Reproducible:** fresh-clone test and regress, as C7 | met for goal C |

Milestones: **D-R1** a chip-wide corpus solver per position class (Project X-Ray's segmatch over the ~28,000 corpus
builds); **D-R2** direct measurement (RCF oracle) for the switches the corpus never uses; **D-R3** chip-wide
placement (connectivity table and placer for the whole die, faster); **D-R4** one mode (standard mode removed,
README); **D-R5** validation (D3, D4), board (D5), clone test and release.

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

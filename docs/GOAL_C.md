# Goal C: full reliability without Quartus

Released 2026-12-11 (tag goal-c); since then fail-closed fixes only. Scope (the user's decision on #5, 2026-12-14): goal C certifies inside the measured area X4-X9 / Y8-Y14, and its rules and class codes are validated there only. Current state: the pinned status issue; validation record: `docs/VALIDATION.md`. Moved here from STATUS.md 2026-12-15, as it stood then.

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
| C3 | **Assumptions tested:** composition (designs combining many measured switches at once) exact against Quartus in every case of a test set | **met 2026-12-10; 19 / 19 at the release (r3-073)**: `mapping/c3set.py`, 19 fixed designs (examples, dense LAB lines, wide fan-out, long chains, mixed control sets, crossing routes, counter beside logic): 17 certified, 17 / 17 bit-identical to Quartus and proven equivalent, 0 differing; 2 refused (budget). **2026-12-31 (#108):** the two chain designs started a register at 1, which the device doesn't do: identical to Quartus, but not the source's circuit. Changed to start at 0, both certify and are identical |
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

## Flaws found after the release

Goal-C mode is frozen on master since 2026-12-16 (docs/DECISIONS.md): the tag `goal-c` stays as released, and flaws
found later are recorded here rather than patched. Goal C's record and claims apply to its measured area,
X4-X9 / Y8-Y14; the released strict database also certifies switches outside it, which designs routed outside the
area can use.

| Found | Flaw | Inside the measured area? | Where it is handled |
|---|---|---|---|
| 2026-12-16 | 394 certified switches that Quartus refuses in forced routes and never routes (likely absent at that position; 375 along the LAB grid's hole). The only validation designs that ever used one are the known false certificates rd81076 and the #46 pooled ones | no | #54: certify refuses them (out/d1_excluded.json) |
| 2026-12-16 (corrected 2026-12-17) | 1 certified switch whose code lacks a cell far from it: LE_BUFFER_X30_Y11_I1 -> R4_X26_Y11_I20 (its code lies outside its mux's group block; r3-148). The three others first listed here (C4_X19_Y24_I10 -> LI_X20_Y26_I37 and two more) were the forced path's previous hop, not the switch (#60, 2026-12-17). | outside | #60: held in goal D; the static mux rule now refuses its shape |
| 2026-12-17 | The input-path switch behind rd106027, R24_X5_Y22_I0 -> C4_X28_Y23_I9, is a goal-C "measured here (correlation)" entry: its code lacks the group cell (1560, 1511) that its mux's other inputs carry. A goal-C strict design routing it would be a false certificate. 6 of the 279 hops held in goal D as #60 candidates lie on pin paths ending inside X4-X9 / Y8-Y14 (C16_X3_Y1_I0 -> R4_X4_Y11_I0, LE_BUFFER_X11_Y13_I30 -> R4_X7_Y13_I31, LE_BUFFER_X8_Y13_I31 -> R4_X5_Y12_I20, LE_BUFFER_X8_Y14_I31 -> R4_X5_Y14_I28, R4_X11_Y8_I26 -> R4_X7_Y8_I24, R4_X4_Y11_I0 -> LI_X7_Y11_I30): candidates, not confirmed faults. | the switch: outside (X5-X28 / Y22-23); the 6: their pin paths end inside | #60: held in goal D |
| 2026-12-19 | #63 (Kepler's request): goal D retires 157 older measurements that disagree with an accepted goal-D class code re-measured right at its key (`out/superseded_goald.json`). **11 of the 125 per-position entries lie inside X4-X9 / Y8-Y14** (10 in `measured_sel.json`, 1 in `measured_drv_here.json`), and the 32 class keys (`measured_class.json` 20, `measured_drv_class.json` 12) are position classes that include positions inside it. Fail-closed in goal C: these entries disagreed with the switch model, so goal C refused the switches they cover. The goal-D re-measurement was one switch per goal-D key, not necessarily at these positions, so it doesn't establish that the goal-C entries are wrong inside the area; recorded, not changed (goal C frozen). |

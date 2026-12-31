# Release gate for the edge entry (#74): sweep and dual with seeded controls (Tycho 31 Dec)

Rule: docs/DECISIONS.md, 2026-12-30, "Release gate for entries". Until the coordinator and Kepler decide on the amended
dual, the one (e) below stays (e).

## What every result here holds for

| Result | List | Commit (codes) | Corpus / designs |
|---|---|---|---|
| Sweep, dual as written, classes, controls (`gate74.json`, `class_*.json`, `groups.md`) | 29,470: entry74_keys.json "heldout" (29,461, sorted-name sha256 d5b317beecbe1382) + 9 opened, unheld | research/74-edge3 0aa0f1a (codes = switchmodel.Model().bits, GOALD=1 ENTRY74=1) | c10lp/out/fuzz_corpus, all 161,911 builds (.rbf + .route.json), baseline lo_quartus_0000 |
| Amended dual, class changes, K drop (`amended.json`) | same 29,470 | 0aa0f1a | same 161,911 builds |
| Class (a), use counts | same | 0aa0f1a list; designs built at 04ac351 (ev1-ev3) and 0aa0f1a (ev4) | ev1-ev4 strictval records: 27 files, 2,931 certified identical designs |
| (e) completeness (`logs/e1*.log`) | IO_DATAIN_X3_Y0_N1_I0 -> C4_X3_Y1_N0_I20 | its code (177,12,7) at 0aa0f1a; mux inputs from 0aa0f1a's strict table | same 161,911 builds |
| Earlier: companion scan and rate test (`../../ev2/`, 72fe61b / abbc9bb) | the same 29,461 + the 14 opened (the 9 here among them) | 04ac351. Both code files are unchanged from there to 0aa0f1a | corpus at the time, 161,911 builds |

## Checks
`gate.py`: one pass over the corpus, 53 s on 16 workers, about 2.5 GB. `gate_v1.py` is the first version.
- **Sweep:** in every build whose route record uses the switch, is every code bit set?
- **Dual as written:** per code bit, k/K over builds where no routed hop ends at the destination. k = bit set beyond the baseline. Baseline-set bits are excepted.
- **Amended dual** (Tycho, for Kepler): "undriven" = no routed hop ends at the destination **and no routed path starts there**. gate_v1's variant (no hop ends at or starts from it) gives the same numbers for all 29,512 codes.

## Classes

| Class | Meaning | Rule as written | Amended dual |
|---|---|---|---|
| (e) | a code bit clear in some use, or dual > 1% (checked first) | **1** | 0 |
| (a) | used in a certified identical design of ev1-ev4 | 7,324 | 7,325 |
| (b) | not (a), passes, >= 10 corpus uses | 22,145 | 22,145 |
| (c) | passes, 3-9 uses | 0 | 0 |
| (d) | < 3 uses or no undriven case | 0 | 0 |

- **One switch changes class (e -> a), none the other way.**
- **K drop:** 3 switches lose builds from K, all X3_Y0 pad inputs:
  - IO_DATAIN_X3_Y0_N1_I0 -> C4_X3_Y1_I20: K 109,530 -> 88,183, k 21,347 -> 0.
  - IO_DATAIN_X3_Y0_N2_I0 -> C4_X4_Y1_I11: 140,762 -> 138,223, k 83 -> 0.
  - IO_DATAIN_X3_Y0_N2_I1 -> C4_X4_Y1_I35: 125,968 -> 123,946, k 717 -> 0.
  - In each, the builds that leave K are exactly the ones where the bit was set. The other 29,467 switches: no change.
- 0 switches with a code bit clear in any corpus use. Every switch has >= 10 uses and an undriven case. Per wire kind and row (rule as written): `groups.md`.

## Controls (`seeded.json`): all failed, under both duals
- **Sweep: 30 of 30 failed.** Seeds: the 30 busiest switches (X3_Y0 pads left out), first code bit moved to the first frame f+1, f+2, ... not in the code.
  - In a 2,000-build trial the plain f+1 rule made one seed a subset of its own code, and it passed there. The rule was changed for all 30 before the full run; 1 seed changed.
- **Dual: 12 of 12 failed as written, 12 of 12 amended** (k/K 0.49-1.0). Seeds: the next 12 busiest switches, code replaced by 2 random non-baseline bits set in >= 50% of a 2,000-build sample.

## The (e): IO_DATAIN_X3_Y0_N1_I0 -> C4_X3_Y1_N0_I20
- One of the 9 opened switches, code (177,12,7).
- 52,381 corpus uses, the bit set in all of them.
- **Used in 428 certified identical ev1-ev4 designs.**
- Dual as written: k/K 21,347 / 109,530 = 19.5%. Amended: 0 / 88,183.

**Completeness** (`logs/`):
- `e1check`: the bit is set in all 52,381 builds with the hop recorded, set in all 21,347 builds where a routed path starts at C4_X3_Y1_N0_I20 with no hop into it, and clear in all 88,183 untouched builds.
- `e1nets`: in all 21,347 path-start builds, the net is **D~input**.
  - The fuzz flows pin D to PIN_T3 (lib/xdev.py VIDOR_PINS).
  - In every recorded hop into the wire, over all 52,381 builds and all paths, the node before it is IO_DATAIN_X3_Y0_N1_I0. So PIN_T3 is pad X3_Y0 N1.
  - In 4 of the 21,347 the record also lists IO_DATAIN_X3_Y0_N1 elsewhere.
- The wire's mux has one input in 0aa0f1a's strict table, IO_DATAIN_X3_Y0_N1_I0. No other route record ever shows another driver of the wire.
- `e1jobs`: all 73,728 builds using the wire are ordinary fuzz builds with the fixed pins. None of the 800 builds whose name carries a pin assignment is among them.
- So the path-start builds route the pad net D from X3_Y0 N1, and the record leaves out the pad hop. This is the X3_Y0 back-annotation gap ycheck.py notes.
- `e1complete`, every bit of the file: **only (177,12,7)** is set in every build with the hop and in no untouched build, even relaxed to >= 99% / <= 1%. It is set in 21,347 of 21,347 path-start builds. No bit is missing from the code.

## The 9 opened, unheld switches

| Switch | Class (written / amended) | ev1-ev4 designs | Corpus uses |
|---|---|---|---|
| C4_X5_Y0_I35 -> LI_X6_Y0_I20 | a / a | 316 | 23 |
| C4_X6_Y0_I34 -> LI_X6_Y0_I9 | a / a | 21 | 42 |
| C4_X6_Y0_I36 -> LI_X6_Y0_I0 | a / a | 67 | 38 |
| C4_X6_Y0_I40 -> LI_X6_Y0_I1 | b / b | 0 | 166 |
| IO_DATAIN_X1_Y0_N0_I1 -> C4_X1_Y1_I37 | a / a | 270 | 17,328 |
| IO_DATAIN_X3_Y0_N1_I0 -> C4_X3_Y1_I20 | **e** / a | 428 | 52,381 |
| IO_DATAIN_X3_Y0_N2_I0 -> C4_X4_Y1_I11 | a / a | 561 | 6,031 |
| IO_DATAIN_X3_Y0_N2_I1 -> C4_X4_Y1_I35 | a / a | 390 | 16,413 |
| R24_X27_Y5_I0 -> C4_X35_Y1_I52 | a / a | 14 | 898 |

7 of the 9 are (a) under the rule as written, 8 under the amended dual.

No decoded builds or netlists: only switch names, table code bits and counts.

## Notes added after Kepler's review (#74, comment 8248647532)
**Completeness check of the class-(b) one-cell codes (condition 3):** `complete/`. 9,515 switches (Kepler's 6,722 + 2,793 C4->LI): 0 hits, 0 too few, 249 near misses on 164 switches. Controls 30/30.

**2,931 vs 2,697 certified identical designs:**

| Run | Commit | Result files (`*-run/res_*.json`) | Certified identical |
|---|---|---|---|
| ev1 | cf46e53 (research/106-outputs, entry regenerated there) | res_b1_low (137), res_b1_mid (77), res_fc_rebuild (0), res_t_low (10), res_t_mid (10) | 234 |
| ev2 | 04ac351 | res_b1_low 250, res_b1_mid 245, res_b2_low 250, res_b2_mid 245, res_b3_top 149, res_rd_rd 1, res_t_low 10, res_t_mid 10 | 1,160 |
| ev3 | 04ac351 | res_p_r1 20, res_p_r21 20, res_p_top 20, res_m_r21 200, res_m2_r21 200, res_m_top 199 | 659 |
| ev4 | 0aa0f1a | res_p_A..D 20 each, res_m_A 200, res_m_B 198, res_m_C 200, res_m_D 200 | 878 |

- 2,931 = ev1 + ev2 + ev3 + ev4 (27 files), the count class (a) uses here.
- 2,697 = ev2 + ev3 + ev4: the runs since the restart, at 04ac351 / 0aa0f1a.
- ev1 ran an older build of the entry: 25,669 switches, sorted-name sha 38de7bda41db3111, files entry74_codes 1e221df2d4f77d06 / keys e0e47c13f5b92751.
  - 271 class-(a) switches rest on ev1 designs alone.
  - All 271 have the same code in ev1's entry as at 0aa0f1a (checked against c10lp-ev1/out/entry74_keys.json).
  - Without ev1, class (a) would be 7,053 (rule as written) and those 271 would be (b).

**How 0aa0f1a's code files were checked against 04ac351's:**
- `git diff --quiet 04ac351 0aa0f1a -- out/entry74_keys.json out/entry74_codes.json` exits 0 (no difference).
- The git blobs are identical: keys 3bfa8fc9dea4, codes a05032226528 at both commits.
- The sorted-name sha256 of "heldout" is d5b317beecbe1382 at both.

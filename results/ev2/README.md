# ev2: validation of the edge entry as committed (research/74-edge3 04ac351; 29,461 switches, sorted-name sha256 d5b317beecbe1382)

## Step 1: checks of exactly this list, before any design
**Companion scan** (`step1_companions.json.gz`; method `../companion/`), 161,911 corpus builds:

| Hop verdict | Count |
|---|---|
| own by variation | 26,581 |
| own | 2,880 |
| companion's | **0** |
| undecided | **0** |

The rd270156 control comes out as before: (923,85,7) companion's, (930,125,7) own.

**Rate test** (`step1_ratetest_judge.log`; Kepler's ratetest, released codes from master 0519121 as the other drivers): all 29,461 used ≥ 10 times and exactly as coded. Every cell is "0 or 1" under the wire's other drivers: **0 mixed**, 0 without another driver.

**The 14 switches the entry opens** (`entrybase.check("entry74")` = 29,475; `step1_opened14_*`):

| Switches | Uses | Companion scan | Rate test | Mux rule |
|---|---|---|---|---|
| R24_X27_Y5_I0 → C4_X35_Y1_I52 | 898 | own | 0/1 under 11 drivers | ok (8 inputs) |
| C4_X6_Y0_I36 → LI_X6_Y0_I0 | 38 | own | 0/1 under 7 drivers | ok (2 inputs) |
| C4_X5_Y0_I35 → LI_X6_Y0_I20, C4_X6_Y0_I34 → LI_X6_Y0_I9, C4_X6_Y0_I40 → LI_X6_Y0_I1 | 23 / 42 / 166 | own | 0/1 under 5–9 drivers | fewer than 2 known codes into the line |
| IO_DATAIN_X3_Y0_N2_I0 → C4_X4_Y1_I11, IO_DATAIN_X3_Y0_N2_I1 → C4_X4_Y1_I35 | 6,031 / 16,413 | own by variation | 0 under 2 / 1 drivers | no known codes |
| IO_DATAIN_X1_Y0_I1 → C4_X1_Y1_I37, IO_DATAIN_X3_Y0_N1_I0 → C4_X3_Y1_I20 | 17,328 / 52,381 | own by variation | no other driver | no known codes |
| **Not checked (< 10 uses):** C4_X6_Y0_I34 → LI_X6_Y0_I7 / I8, LE_BUFFER_X11_Y12_I30 → R4_X7_Y12_I28, LE_BUFFER_X11_Y4_I30 / X11_Y8_I30 → R4_X7_Y4 / Y8_I28 | 1 / 7 / 2 / 0 / 0 | | | |

## The run
`run.sh`.
- Flags: C10LP_GOALD=1 C10LP_ENTRY74=1, prefer = the 29,461 minus switches already routed (the 14 are not in it).
- Order: rd270156 with its old settings, timing 10+10, b1 250+250, tables rebuilt, b2 250+250, b3 150 at the top rows.
- Seeds from 280000.

## Result (ev2 finished 31 Dec 06:52)

| Batch | Designs | Certified | Bit-identical | False certificates |
|---|---|---|---|---|
| rd270156 (old settings) | 1 | 1 | 1 | 0 |
| timing 10+10 | 20 | 20 | 20 | 0 |
| b1 rows 0–5 / 13–23 | 250 / 250 | 250 / 245 | 250 / 245 | 0 |
| b2 rows 0–5 / 13–23 | 250 / 250 | 250 / 245 | 250 / 245 | 0 |
| b3 top rows (SV_GRID_Y=25,25) | 150 | 149 | 149 | 0 |
| **Total** | **1,171** | **1,160** | **1,160** | **0** |

Every certified design was proven equivalent and is bit-identical to Quartus's build (all branches honoured; only the RCF-mode bit differs).

**Not certified:** 11 designs, none refused for a switch.
- 10 in rows 13–23 failed on placement: no output LE start in the X ≥ 25 boxes (see `../coverage/outle/`), then "placement" in 1,13,8,16.
- 1 in b3 was not certified (see its record in `res_b3_top.json.gz`).
- In rd280399 the independent decode refused one region (a zero_own cell set by a routed switch); it was certified and identical in the next region.

**Entry coverage:**
- 4,888 of the 29,461 entry switches were used in certified, bit-identical designs; 24,573 have no use yet.
- `coverage.json` has the counts per hop type and first C4's row; `unused_entry_switches.json.gz` lists the names.

**Opened switches** (the 14 that are not in the entry but that it opens):
- Used in certified, identical designs: IO_DATAIN_X3_Y0_N1_I0 299, N2_I0 300, N2_I1 250, X1_Y0_I1 183; C4_X5_Y0_I35 -> LI_I20 181; C4_X6_Y0_I36 -> LI_I0 52; R24_X27_Y5_I0 -> C4_X35_Y1_I52 9.
- **Held** (fewer than 10 corpus uses), used anyway because nothing enforces the hold, so they don't count as evidence: C4_X6_Y0_I34 -> LI_X6_Y0_I7 in rd280596, and -> LI_X6_Y0_I8 in rd280894 and rd281038. All three are certified and identical.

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

# ev3: edge-entry validation aimed at its least-used groups (research/74-edge3 04ac351)

**Build:** C10LP_GOALD=1 C10LP_ENTRY74=1 at 04ac351, which has no holds; fresh worktree and own nextpnr copy.
- Prefer list (`prefer.json`): the 4,726 entry switches of the four groups below that ev2 didn't use.
- Tables fingerprint 8da32a4856b3ca0b; walk cross-check PASS. Seeds 300000-300899.
- Driver: `run.sh`, plus `m2.sh` for the extra stream.

**Streams:**
- r21: SV_GRID=8,4 SV_GRID_Y=21,21 SV_GRID_X=9,24 (boxes 9,21 and 17,21).
- r1: SV_GRID=8,5 SV_GRID_Y=1,1 SV_GRID_X=1,16.
- top: SV_GRID=8,4 SV_GRID_Y=25,25.

**What happened to r1:** the pilot showed 0 uses of the entry's LE_BUFFER->C4 row 1 switches, so Tycho's rule stopped it. The driver's pilot gate wrongly counted released switches (5) and started it anyway. I stopped it by hand about 1 minute in, and a second r21 stream of 200 ran in its place (`m2.sh`).

## Result (31 Dec 07:49)

| Batch | Stream | Designs | Certified | Bit-identical | False |
|---|---|---|---|---|---|
| pilot | r21 / r1 / top | 20 / 20 / 20 | 20 / 20 / 20 | 20 / 20 / 20 | 0 |
| main | r21 (300100) | 200 | 200 | 200 | 0 |
| main | r21 (300700, m2) | 200 | 200 | 200 | 0 |
| main | top (300500) | 200 | 199 | 199 | 0 |
| **total** | | **660** | **659** | **659** | **0** |

The one design not certified, rd300587, failed in all three boxes it tried: 33,25,40,28 (no output start) and 1,25 / 9,25 (no legal placement).

**Distinct entry switches used, per group** (certified identical designs):

| Group | Switches | ev2 | after ev3 | ev3 uses |
|---|---|---|---|---|
| C4->LI row 20 | 2,045 | 18 | 234 (+216) | 1,709 |
| LE_BUFFER->C4 row 1 | 58 | 0 | 0 | 0 |
| R4->C4 row 20 | 1,649 | 109 | 243 (+134) | 1,927 |
| R4->C4 row 28 | 1,198 | 97 | 135 (+38) | 94 |

All entry switches used in ev1-ev3: 5,946 of 29,461.

**Held switches** (the build has no holds; listed, not counted; all these designs certified and identical):
- C4_X6_Y0_I34 -> LI_X6_Y0_I7: 18 designs.
- C4_X6_Y0_I34 -> LI_X6_Y0_I8: 13 designs.
- The full list is in `driver.log`, under report m.
- The LE_BUFFER -> R4_X7 held switches were not used.

Results: `res_*.json.gz`, the strictval records (no netlists, no bitstreams).

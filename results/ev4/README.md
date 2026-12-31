# ev4: edge-entry (#74) validation in the 580 LABs that ev1 and ev2 never covered

**Build:** research/74-edge3 0aa0f1a: 13d06ce's five holds, master fb7da67's output-LE fix, and SV_BOXES.
- C10LP_GOALD=1 C10LP_ENTRY74=1; fresh worktree and own nextpnr copy.
- Tables fingerprint without the prefer list: ccce3645dc284b3d (= Tycho's). With it: 1c546ed757c7cf59, chipdb 04ebce06eb519cfd. Walk cross-check PASS.
- Prefer list (`prefer.json.gz`): 8,165 entry switches not used by a certified identical ev1-ev3 design, with an end in an ev4 box.
- Drivers: `tables.sh`, `run.sh`, then `run2.sh`.

**Streams** (explicit boxes, `streams.json`):
- A rows 5-8 X1-40.
- B rows 9-12 X1-40.
- C X25-40 rows 13-20 + 33,25,40,28.
- D 1,20,8,23; 1,21,8,24; 25,21,32,24; 33,21,40,24.
- 9,21 and 17,21 were left out: ev3's certified designs already cover all their LABs.
- The pilot was 20 per stream, then 200 per stream for every stream whose pilot used entry switches new for ev1-ev3 (all four). Seeds 310000-310899.

**Pilot 1 (07:56): not run (setup).** Every design was refused: the decoder cache had been built without the prefer list, and the builds ran with it. It failed closed, with 0 certified and 0 false. Its records aren't counted.
- `run2.sh` rebuilds the cache with the prefer list and gates on one file decoding completely. Same seeds.

## Result (31 Dec 08:59)

| Batch | A | B | C | D | Total |
|---|---|---|---|---|---|
| pilot 2: certified / identical | 20 / 20 | 20 / 20 | 20 / 20 | 20 / 20 | 80 / 80 |
| main: certified / identical | 200 / 200 | 198 / 198 | 200 / 200 | 200 / 200 | 798 / 798 |
| false certificates | 0 | 0 | 0 | 0 | **0** |
| new entry switches (pilot + main) | 16 + 94 | 12 + 64 | 110 + 421 | 294 + 858 | |

All 878 certified designs were proven equivalent and bit-identical to Quartus's build of the same placement and routing. The 2 not certified, rd310330 and rd310395, both had "no legal placement" in 1,9 / 9,9 / 17,9.

**Coverage:**
- **All 524 target LABs** are now inside a box with a certified identical design, including the five boxes that never placed before the output-LE fix (stream C: 220 of 220).
- With ev3's 56 LABs (X9-24 rows 21-24), all 580 LABs that ev1 and ev2 missed are covered.
- **Entry switches used:** 5,946 after ev1-ev3, **7,317 after ev4 (+1,371)** of 29,461, held excluded.
- Largest group gains (before -> after, of total):
  - C4->LI row 20: 237 -> 640 / 2,045
  - R4->C4 row 20: 244 -> 402 / 1,649
  - C4->R4 row 20: 234 -> 326 / 1,105
  - C4->R4 row 15: 221 -> 308 / 751
  - C4->C4 row 23: 123 -> 191 / 407
  - R4->C4 row 1: 391 -> 458 / 1,478
  - R4->C4 row 15: 216 -> 277 / 1,649
  - C4->C4 row 24: 51 -> 110 / 348
  - 30 more groups in `driver.log` (report m) and `report_m.json`.
- **Held switches used:** none, since this build has the holds.
- **#109** "required cell not as written" refusals: 0.

`res_*.json.gz` are the strictval records (switch names; no netlists, no bitstreams).

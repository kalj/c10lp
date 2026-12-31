# P2 step 3 and 4: the 184 row-Y20 switches, EVIDENCE RUN with C10LP_RIM_RULE=0 (31 Dec)

**C10LP_RIM_RULE=0 throughout.**
- Every design's record carries it in its settings.
- certify prints "an evidence run (C10LP_RIM_RULE=0): not loadable without a same-run Quartus comparison".
- None of these results counts in any certified total, and position_confirmed.json is untouched. Releasing the switches is Karl's decision.

## Setup

- **Branch:** research/84-row20 (1f924fb) = master 4d98fc3e with the 184 keys removed from out/reject_manual.json. The removed entries are in out/reject_manual.84-row20-released.json.
- **Merged table:** out/measured_classsolve_accepted.json = master's file plus the 184 entries from a repro merge (mapping/mergesolved.py with the same inputs).
- **Merge caveat:** MASTER'S MERGE CANNOT BE REPRODUCED from the recorded inputs.
  - The repro merge on master gives 81,549 keys against the real 81,425: 133 extra and 9 missing; no key has a different entry.
  - The --reject list of the real merge is not recorded.
  - On the branch the repro gives exactly +184. Tycho is opening an issue.
- **Strict db and decoder cache:** both rebuilt with C10LP_RIM_RULE=0 in a nextpnr copy of their own.
  - chipdb 61577264e2e907f0; .fp tables 1d1728712a32a288, rim 0.
- **Batches:** strictval with SV_GEN=5, seeds 550000-550019 (ev_y20c) and 550020-550099 (ev_y20d). The 6 boxes over row Y20:
  - 1,18,10,20 and 3,18,12,20 (only row Y20 has LABs there, above the hole);
  - 1,20,4,22; 4,20,7,22; 7,20,10,22; 9,20,12,22.
- **Stop rule:** the first design not identical to Quartus's build stops the run. None came.

## Result (step 3)

- **Designs:** 100. Certified 83, **identical 83**, refused 17. False certificates 0.
- **The 184:** **96 of the 184** were used in at least one identical design, 349 uses in all. 88 were not used.
- **Other rim-deferred switches:** switches the rim rule would defer that are NOT among the 184, judged by Strict.status with the rim rule on for every routed switch. **0** were used.
  - So every rim deferral these designs met was one of the 184.

| identical designs per switch | 0 | 1 | 2 | 3 | 4 | 5+ |
|---|---|---|---|---|---|---|
| switches of the 184 | 88 | 25 | 28 | 11 | 8 | 24 |

The full table (switch -> identical designs) and the switches used per design are in `results.json`.

**Refused designs (17)**, with the cause in each region tried (the list per design is in `results.json`):

| cause | regions |
|---|---|
| placement | 24 |
| timeout | 19 |
| routing: congestion | 14 |
| routing: no path | 4 |
| other: FAILED: nextpnr place / route, assemble | 2 |
| refused by the independent check | 2 |

- "Refused by the independent check" occurred twice, both for rd550031. It is the source check: "proof attempted and failed; no difference in 100000 cycles of simulation".
  - The branch has master 4d98fc3e's prover, from before research/100-bench's fix for registers that start at 1 (#113, #114).
- No refusal names a rim deferral.

## Step 4: UART (registers that start at 1), boxes b4 and b10

- **Setup:** research/100-bench a665c92's flow, with research/84-row20's merged table.
  - a665c92's own merged table is byte-identical to master 4d98fc3e's, so this is a665c92 plus the 184.
  - Tables fb2be72f99154967 (C10LP_GOALD=1 C10LP_STRICT=1 C10LP_RIM_RULE=0). Strict db and decoder cache rim-off.
- **b4 (2,20,9,22):**
  - At the default slow-route floor (60 MHz) it routes completely, but only at 46 MHz, so it is refused. It no longer stops at net n126.
  - With C10LP_SLOW_OK=40 (evidence only), it is certified; the decompiled netlist and the source are both proven equivalent.
  - Quartus: fit rc 0, 684/684 branches honoured, core bits differing 1 (the RCF-mode bit) -> **identical**.
  - **Quartus timing: FAIL at 48 MHz.**
  - It used **17 of the 184**: the LE buffers X2-X7 Y20 -> C4 X1-X6 Y21, and one -> R4_X2_Y20. It used 0 other rim-deferred switches.
  - With 25 placement seeds instead of 20, seed 20 stays the fastest (46 MHz); identical again, timing FAIL again.
- **b10 (3,12,12,22):** refused in round 2 at net n80.
  - Its pin-fed members at X3-X5 Y13 have no other LAB to go to.
  - This is the same blocker as without the 184, and not near row Y20.

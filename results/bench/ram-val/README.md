# ram-val: RAM validation batch 1 (#106)

Worker, 1 Jan 2027, 04:23-05:54. `mapping/romval.py 600 820000 --jobs 14` in worktree c10lp-ram106 (research/106-ram 5104f5e)
with the RAM tables loaded (m9kramentry.py: results ram-in x13/x25 entries + out candidates, switches
c10lp-bl5/out/strict_switches_goald.json: 1,814 switches, 1,334 "alone"; md5s as Tycho's; strict-db bbasm 06c565de8d3492d3),
NEXTPNR_DIR = nextpnr-rv106 (copy of nextpnr-f1), C10LP_GOALD=1, C10LP_RAM106=1, RV_RAM=1. Driver `rv1.sh` (watchdog:
any "certified, DIFFERENT" stops the batch). Record `ramval_b1.json` (cell lists removed from the one "not compared" entry),
summary `summary_b1.json` and switch counts `switch_uses_b1.json` by `rvreport.py`.

**romval: 600 designs, 537 certified, 536 identical, 1 not compared, 0 false certificates.**

| position | designs | certified | identical | not compared | refused |
|---|---|---|---|---|---|
| X13_Y9 | 100 | 100 | 99 | 1 | 0 |
| X13_Y10 | 100 | 100 | 100 | 0 | 0 |
| X13_Y11 | 100 | 37 | 37 | 0 | 63 |
| X25_Y9 | 100 | 100 | 100 | 0 | 0 |
| X25_Y10 | 100 | 100 | 100 | 0 | 0 |
| X25_Y11 | 100 | 100 | 100 | 0 | 0 |
| total | 600 | 537 | 536 | 1 | 63 |

- Every identical design had every RCF branch honoured by Quartus, and its contents controls held.
- Refusals are all at X13_Y11, as expected (thin entry there): 54 nextpnr "Routing design failed" and 9 nextpnr 900 s safety timeouts.
  No certificate is involved. The X13_Y11 top-up corpus (3,020 sdpold builds, seeds 5000-8019) is running.
- Not compared: rv820440 (X13_Y9), certified, 120 of 121 branches honoured. Quartus did not take the WE branch
  R4_X9_Y9 I3 -> LOCAL_INTERCONNECT_X13_Y9 I18 -> M4K_LEFT_CONTROL_INPUT_X13_Y9 I11 and routed WE its own way, so the core bits differ
  (9 cells, the RCF-mode bit included). By the stop rule (differs with every branch honoured) this is not a false certificate.
  Both switches on it are released: R4_X9_Y9 I3 -> LI_X13_Y9 I18 is an "alone" switch (18 held-out uses) and appears in 1
  identical design of this batch; LI_X13_Y9 I18 -> WE (26 held-out uses) appears in 13.

## Released switches in identical designs

Of the 1,814 released switches, **499 appear in at least one identical design** (438 in >= 3):

| | released | in >= 1 identical design | in >= 3 |
|---|---|---|---|
| alone (no released input into the wire) | 1,334 | 423 | 372 |
| not alone | 480 | 76 | 66 |

Switch names and counts: `switch_uses_b1.json` (from each identical design's RCF, consecutive labels).

# ram-narrow-val: random validation of narrow RAMs, 1 to 8 bits wide (#106)

Worker, 1 Jan 2027, 06:44-07:32. Worktree c10lp-rnv106 at research/106-ram **9bb6d08** (fresh; inputs per copy.txt), RAM tables loaded
as for batch 1 (`setup.sh`: mapping/m9kramentry.py with results ram-in x13/x25 entry + out candidates, --switches
c10lp-bl5/out/strict_switches_goald.json; md5 entry106ram_codes 9b8c134b, m9kram_strict e5b8d092, as batch 1), strict db chipdb
06c565de8d3492d3, tables 6ee0dc248b5b141c (.fp equal), nextpnr-rnv106 = a copy of nextpnr-f1. C10LP_GOALD=1 C10LP_RAM106=1 RV_RAM=1
RV_NARROW=1, `romval.py ... --jobs 14` (`rnv.sh`; the stop rule: a certified design with every branch honoured and any difference).
Records stripped of nothing but long refusal texts: `ramnarrow_sanity.json`, `ramnarrow_b1.json`; summary and switch counts by `rvreport2.py`.

**Sanity (seeds 830000-830011):** 12 designs, 12 certified, 12 identical, 36 of 36 contents controls reported; as Tycho's. Widths 1, 2, 5, 6, 7, 8.

**Run (seeds 840000-840299): 300 designs, 295 certified, 295 identical, 0 not compared, 0 false certificates.**
All 295 identical designs had every RCF branch honoured and their three contents controls reported.

| position | designs | certified | identical | refused |
|---|---|---|---|---|
| X13_Y9 | 50 | 49 | 49 | 1 |
| X13_Y10 | 50 | 50 | 50 | 0 |
| X13_Y11 | 50 | 46 | 46 | 4 |
| X25_Y9 | 50 | 50 | 50 | 0 |
| X25_Y10 | 50 | 50 | 50 | 0 |
| X25_Y11 | 50 | 50 | 50 | 0 |
| total | 300 | 295 | 295 | 5 |

| width | designs | certified | identical | refused |
|---|---|---|---|---|
| 1 | 23 | 22 | 22 | 1 |
| 2 | 49 | 49 | 49 | 0 |
| 3 | 35 | 35 | 35 | 0 |
| 4 | 38 | 38 | 38 | 0 |
| 5 | 42 | 41 | 41 | 1 |
| 6 | 34 | 34 | 34 | 0 |
| 7 | 45 | 43 | 43 | 2 |
| 8 | 34 | 33 | 33 | 1 |

**Refusals by cause:** all 5 are nextpnr's 900 s safety timeout (X13_Y11 widths 1, 5, 7, 8; X13_Y9 width 7). No "Routing design
failed" this time (batch 1, 9x512: 54 at X13_Y11).

## Released RAM switches

456 of the 1,814 released switches appear in an identical design of this run (373 in >= 3). **22 of them got their first identical
design here** (none in batch 1's `ram-val/switch_uses_b1.json`), 19 of those "alone". By destination: 8 into LOCAL_INTERCONNECT at
X13_Y11, 4 at X25_Y11, 2 each at X13_Y9, X25_Y9, X25_Y10, 1 at X13_Y10; 2 into the write enable (M4K_LEFT_CONTROL_INPUT at X25_Y10
and X25_Y11); 1 into an R4 (X26_Y9). Batch 1 and this run together: 521 switches with an identical design.

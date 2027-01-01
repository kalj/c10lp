# #84: the 88 row-Y20 switches that P2 never used (31 Dec - 1 Jan, benny)

**Task (Tycho, #84 order 4):** designs that force the 88 LE_BUFFER X1-10 Y20 -> C4 / R4 switches no P2 design used.
- Evidence run, rim rule off (C10LP_RIM_RULE=0), same stop rule as P2.
- Not loadable without a same-run Quartus comparison; not in any certified total.

**Build:** worktree c10lp-r84p, research/84-row20 1f924fb + r84's merged table (master's + the 184), own nextpnr copy.
- Strict db and decoder cache built with the run's C10LP_RIM_RULE and C10LP_PREFER. Tables c7f0c24c5cdc2b87 (prefer = the 88) and 34399519f061a3cb (prefer = the 56).
- C10LP_PREFER prices the listed switches at a quarter.

**Batches:**

| batch | designs | boxes | prefer | certified | identical | false |
|---|---|---|---|---|---|---|
| p88_a | 12 (stopped) | one tall box 1,12,10,20 first | the 88 | 11 | 11 | 0 |
| p88_b | 20 | 1,17,4,20; 4,17,7,20; 7,17,10,20; 1,20,4,22; 4,20,7,22; 7,20,10,22 | the 88 | 16 | 16 | 0 |
| p88_c | 120 | 12 short boxes on row 20, weighted to X1-3 / X9-11, some down to row 16 | the 88 | 92 | 92 | 0 |
| p88_d | 160 | 11 boxes on X1-3 / X8-11 | the 56 not yet used | 114 | 114 | 0 |

- p88_a is void: every design landed low in its tall box and used none of the 88. Its records are not included.
- All certified designs of b-d were proven equivalent and are bit-identical to Quartus's build of the same placement and routing.

**Result (batches b-d, `results.json`):**
- **35 of the 88 used** in at least one identical design (222 identical designs; 78 refused), **7 of them in a single identical design** (marked).
- **53 unused, deferred** (Tycho 1 Jan: they stay held, rule "holds are temporary, defer").
  - Batch d, 114 identical designs at a quarter price with only the 56 preferred, added 3. Designs rarely need these switches.
- Records: `res_p88_b/c/d.json.gz`, every design including the refused ones (switch names, no netlists, no bitstreams).
- Nothing is merged or lifted in any table here. Whether the 35 go on master is Karl's decision.

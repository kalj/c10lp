# cov-a: round one's undecided PIPs first (Karl, DECISIONS 1 Jan 17:00)

Run on benny in worktree c10lp-cova (research/56-cut 39efecf4, C10LP_ENTRY56=1: the table with #56's entry, 610,731 PIPs), run dir cova-run. Written 2 Jan ~04:50; steps 1 and 2 ran on 1 Jan and weren't reported then.

## Step 1: far-span probes of the 501 undecided PIPs (1 Jan 20:25-21:45)
tiersample --farspan 4 --builds 10 --controls 4 --workers 8 --pack 5, seeds 10811-10813, routed file 012fc823, 3 chunks (163 / 162 / 162 keys), 1,365 builds, 20-23 min per chunk.
- Measured 484; contradicted 2; extra 0; 17 had no plan (fewer than 2 controls possible).
- **Refused** (code cell not set or a far cell set in every honoured build):
  - LE_BUFFER_X31_Y5_N0_I1->R4_X31_Y6_N0_I12
  - LE_BUFFER_X15_Y25_N0_I1->R4_X15_Y26_N0_I12
- Not settled elsewhere since: none of the 501 is certified on master (1895d23) or with #56's entry; none is in the 978 re-probe or tonight's runs, apart from 1 pilot PIP (R4_X5_Y6_N0_I6->R4_X8_Y6_N0_I5, answered in the pilot).

## Step 2: corpus check on their 473 muxes (1 Jan 20:39-20:52)
mapping/corpuscheck.py --entry --target R4 (three-way control rule), full index (161,911 builds), C10LP_FUZZ, long-hops index ae2143e5, 5,474 candidate inputs in 3 chunks, 8-13 min each, peak 15 GB.

| verdict | c1 | c2 | c3 | total |
|---|---|---|---|---|
| ok | 2,050 | 1,374 | 849 | 4,273 |
| (of these, unowned cells seen next to the hop) | 603 | 426 | 333 | 1,362 |
| undecided | 159 | 160 | 184 | 503 |
| not checkable (< 4 builds with the hop) | 288 | 170 | 239 | 697 |
| missing | 0 | 0 | 1 | 1 |

- "undecided": a cell set in every build with the hop, not in the code, and set in some but not all control builds. It neither speaks for nor against the code (too little to attribute the cell), so it goes to a probe.
- "missing" 1: LE_BUFFER_X36_Y6_N0_I24->R4_X36_Y6_N0_I14, an entry candidate, not certified on master or with #56's entry (so not a false certificate). 4 corpus builds route it; in all 4, cells set that its code and the routed PIPs don't explain and no control has. Refused.
- The step-2 output keeps only counts; a re-run with per-PIP verdicts (--verdicts, same inputs) started 2 Jan 04:47 for step 3.

## Step 3: open
Entry of what step 2 lets in (the rule #56 used), then far-span probes of it.

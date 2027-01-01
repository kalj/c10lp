# probebits pilot: feature bits of gap PIPs measured by probes (2 Jan 2027, Tycho's criteria of 1 Jan)

370 PIPs, key-blind: 300 gap PIPs (no feature bits in our model), 50 certified PIPs hidden among them, and 20 PIPs whose model bits r3-288 found wrong. The key was written before the runs (pbpilot-run/key/KEY.json, local) and opened only after both runs' judge outputs and the A/B comparison were written and hashed.

Two independent runs, A and B (seeds 113801/113802), in the master 1895d23 worktree with #56's routed file. Each run: 1,332 Quartus builds, 12 builds and 6 controls per PIP, first hop on each side randomized. The judge (pj.py) gives a PIP an answer only with at least 10 honoured builds and 5 controls in that run. Its answer is the bits set in every honoured build, in no control, and inside the near box around both wires.

## Criteria
1. Hidden certified: 50 of 50 exact, 0 plus more, 0 missing. **Passed.**
2. Runs agree: 363 PIPs answered in both runs, and all 363 are identical (100%). **Passed.**
3. Groups (25 class keys × 4 positions): 24 identical. In 1 group the rows and the pair shape agree at all 4 positions, but C4_X34_Y24_N0_I19->R4_X31_Y26_N0_I27 is 10 frames away from the other three (both runs agree on it). **Passed, and explained (2 Jan):** X34 is a block column, not a LAB column (the LAB columns step from X33 to X35 over 60 frames), so this u sits in a block column and the other three in LAB columns. The model shows the same -10 frame shift for all 11 certified C4->R4 classes that occur both in X34 and in X26/X10. No exception is left. Class keys must carry the column type, and a class's bits are not carried to positions that haven't been measured.
4. Swap control (honoured and controls relabelled): found nothing in 0 of 370 PIPs in A and 0 of 370 in B. **Passed.**
5. Yield and machine time: 363 of 370 PIPs answered in both runs. The two runs together took 53 min wall in parallel, using about half of benny, which is about 8.6 s wall per PIP per run.
6. r3-288's 20 wrong PIPs: none returns the model's bits. 19 return 1 of the model's 2 bits, so the model has one bit too many there. LE_BUFFER_X30_Y22_N0_I24->R4_X26_Y22_N0_I28 returns 2 bits, neither of them the model's. **Passed.**

## Fewer builds (no new builds; run A, 5 random subsets per answered PIP, pj.py's search unchanged)
- 8 honoured / 4 controls: 366 of 367 PIPs give the full-run answer in 5 of 5 subsets (1,834 of 1,835 subsets). The one changed subset is a hidden certified PIP (R4_X7_Y3_N0_I7->LOCAL_INTERCONNECT_X8_Y3_N0_I33, 4 of 5). Of r3-288's 20 wrong: 0 changed.
- 6 / 4: also 1,834 of 1,835, with the one change in a gap PIP (R4_X27_Y12_N0_I10->C4_X29_Y8_N0_I19, 4 of 5). Hidden certified and r3-288's wrong: 0 changed.
- 4 / 2: 324 of 367 in 5 of 5 (1,783 of 1,835). 8 of the 50 hidden and 2 of the 20 wrong change in at least one subset.
- Every changed subset answer is "plus more", none "missing": 8/4 1 (hidden), 6/4 1 (gap), 4/2 52 (39 gap, 8 hidden, 5 wrong). By construction fewer builds can only add bits (AND over fewer honoured builds, OR over fewer controls); a bit could only go missing through the rule that it must be unexplained in at least one honoured build, and that did not happen.
- Plan: 8 honoured / 4 controls as the cheap probe for each position.

## Time (extrapolated, not measured)
One run at 12 + 6 with --pack 5 is 3.6 builds per PIP. Measured: 2,664 builds in about 41 min at 45-60% CPU. At full machine use, about 3-4 s per PIP per run, including planning (about 10 min per run of 370, single thread). Every build carried 5 tasks: the --pack setting was the limit.

## Gap PIPs
- Answered: 293 of 300.
  - C4->R4: 118 of 120
  - R4->C4: 117 of 120
  - R4->LOCAL_INTERCONNECT: 29 of 30
  - R4->R4: 29 of 30
- Bits found: 1 bit for 151 PIPs, 2 bits for 142.
- Coverage: 1 PIP has fewer than 2 drivers of u seen; 55 have fewer than 3 next PIPs of v.

## Files
- summary.json: the counts above.
- pips.json: per PIP its role, kind, location class, honoured builds and controls per run, answer, the number of bits found, drivers of u, next PIPs of v, and whether A equals B.

Bit positions stay on benny. The raw builds are kept on benny until the result is accepted.

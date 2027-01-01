# probebits pilot: feature bits of gap PIPs measured by probes (2 Jan 2027, Tycho's criteria of 1 Jan)

370 PIPs, key-blind: 300 gap PIPs (no feature bits in our model), 50 certified PIPs hidden among them, and 20 PIPs whose model bits r3-288 found wrong. The key was written before the runs (pbpilot-run/key/KEY.json, local) and opened only after both runs' judge outputs and the A/B comparison were written and hashed.

Two independent runs, A and B (seeds 113801/113802), in the master 1895d23 worktree with #56's routed file. Each run: 1,332 Quartus builds, 12 builds and 6 controls per PIP, first hop on each side randomized. The judge (pj.py) gives a PIP an answer only with at least 10 honoured builds and 5 controls in that run. Its answer is the bits set in every honoured build, in no control, and inside the near box around both wires.

## Criteria
1. Hidden certified: 50 of 50 exact, 0 plus more, 0 missing. **Passed.**
2. Runs agree: 363 PIPs answered in both runs, and all 363 are identical (100%). **Passed.**
3. Groups (25 class keys × 4 positions): 24 identical. In 1 group the rows and the pair shape agree at all 4 positions, but C4_X34_Y24_N0_I19->R4_X31_Y26_N0_I27 is 10 frames away from the other three (both runs agree on it; unexplained). **Passed (≤ 1 allowed).**
4. Swap control (honoured and controls relabelled): found nothing in 0 of 370 PIPs in A and 0 of 370 in B. **Passed.**
5. Yield and machine time: 363 of 370 PIPs answered in both runs. The two runs together took 53 min wall in parallel, using about half of benny, which is about 8.6 s wall per PIP per run.
6. r3-288's 20 wrong PIPs: none returns the model's bits. 19 return 1 of the model's 2 bits, so the model has one bit too many there. LE_BUFFER_X30_Y22_N0_I24->R4_X26_Y22_N0_I28 returns 2 bits, neither of them the model's. **Passed.**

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

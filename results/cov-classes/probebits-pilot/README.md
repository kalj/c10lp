# probebits pilot: feature bits of gap PIPs measured by probes (2 Jan 2027, Tycho's criteria of 1 Jan)

370 PIPs, key-blind: 300 gap PIPs (no feature bits in our model), 50 certified PIPs hidden among them, and 20 PIPs whose model bits r3-288 found wrong. The key was written before the runs (pbpilot-run/key/KEY.json, local) and opened only after both runs' judge outputs and the A/B comparison were written and hashed.

Two independent runs, A and B (seeds 113801/113802), in the master 1895d23 worktree with #56's routed file. Each run: 1,332 Quartus builds, 12 builds and 6 controls per PIP, first hop on each side randomized. The judge (pj.py) gives a PIP an answer only with at least 10 honoured builds and 5 controls in that run. Its answer is the bits set in every honoured build, in no control, and inside the near box around both wires.

## Criteria
1. Hidden certified: 50 of 50 exact, 0 plus more, 0 missing. **Passed.**
2. Runs agree: 363 PIPs answered in both runs, and all 363 are identical (100%). **Passed.**
3. Groups (25 class keys × 4 positions): 24 identical. In 1 group the rows and the pair shape agree at all 4 positions, but C4_X34_Y24_N0_I19->R4_X31_Y26_N0_I27 is 10 frames away from the other three (both runs agree on it). **Passed, and explained (2 Jan):** X34 is a block column, not a LAB column (the LAB columns step from X33 to X35 over 60 frames), so this u sits in a block column and the other three in LAB columns. The model shows the same -10 frame shift for all 11 certified C4->R4 classes that occur both in X34 and in X26/X10. No exception is left. Class keys must carry the column type, and a class's bits are not carried to positions that haven't been measured.
4. Swap control (honoured and controls relabelled): found nothing in 0 of 370 PIPs in A and 0 of 370 in B. **Passed.**
5. Yield and machine time: 363 of 370 PIPs answered in both runs. The two runs together took 53 min wall in parallel, using about half of benny, which is about 8.6 s wall per PIP per run.
6. r3-288's 20 wrong PIPs: none returns the model's bits. 19 return 1 of the model's 2 bits, and the other model bit is not set in all honoured builds (case c), so the model has one bit too many there. LE_BUFFER_X30_Y22_N0_I24->R4_X26_Y22_N0_I28 returns 2 bits, neither of them the model's. **Passed.**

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

## Review (Kepler, #84), from the existing builds, 2 Jan (review.json)
1. **Far reading** (bits outside the near box, set in every honoured build and no usable control, unexplained by routed PIPs): no PIP has a far bit in both runs. In one run only: 10 gap, 5 hidden certified, 2 r3-288 wrong. Per PIP counts for A, B and both are in review.json.
2. **Splits by driver of u and by continuation of v** (for a LOCAL_INTERCONNECT the continuation is the LE input it feeds): 308 of the 363 answered PIPs have at least 2 drivers and 3 continuations. Over all splits, 0 are "missing" and 0 are "different"; every split that differs from the full answer is "plus more" (A: 4,355 plus more, 817 same; B: 4,366 and 819). The splits are small, because 12 honoured builds spread over many drivers and continuations: no PIP has 2 drivers and 3 continuations with at least 4 builds each. Of the 13 splits with 6 or more builds, 12 are the same and 1 is plus more.
3. **Per destination wire:** 360 wires; 3 of them have 2 answered PIPs, and their answers are distinct and not subsets of each other. Against the 2,098 certified PIPs into the same wires: no answer equals a certified code. 240 pairs are subsets: mostly a 1-bit answer inside a 2-bit certified code (gap 149, hidden 23, wrong 34), the rest the other way (gap 20, hidden 13, wrong 1). The hidden certified PIPs show the same relation to the other certified codes, so it is the muxes' own encoding (a shared bit), not a probe effect. A decoder must match whole codes, the largest first.
4. **Bits clear in every honoured build and set in every control** (near box): none, in either run.
5. **Corpus sweep** (161,911 corpus builds, independent of the pilot): all 293 answered gap PIPs are used in the corpus, 21,563 uses in all (per PIP 1 to 1,867, median 17; 50 PIPs in fewer than 4 builds). The answer is set in every build that uses the PIP: 293 agree, 0 disagree. No answer bit is background (set in at least 95% of sampled builds without the wire), so none reads as unknown.
6. **r3-288's 20 wrong:** for every model bit the probe did not return (21 bits over the 20 PIPs), the bit is not set in all honoured builds, in both runs. That is case (c), so "the model has one bit too many" holds for all 20.

Criterion 6 above reads: none returns the model's bits; for the 19 with 1 bit returned, the other model bit is not set in all honoured builds (case c), and for LE_BUFFER_X30_Y22_N0_I24->R4_X26_Y22_N0_I28 neither model bit is.

## Missing-bit direction on the corpus (2 Jan, Tycho)
For each answered gap PIP and each hidden certified PIP we looked for near-box bits that are set in every corpus build routing the PIP, are not in the answer, and are not explained by the build's other routed PIPs in at least one of those builds ("extra bit"). Counts by number of corpus builds:
- gap, 10 or more builds: 166 with none, 23 with an extra bit.
- gap, 4-9 builds: 41 with none, 13 with an extra bit.
- gap, 1-3 builds: 6 with none, 44 with an extra bit.
- hidden certified (all 10 or more builds; their codes are known right): 41 with none, 9 with an extra bit. So an extra bit on its own does not show a missing one: the corpus designs carry companions that the model has no bits for.
- The group in question, 1-bit gap answers inside a certified sibling's code (104 PIPs): 10 or more builds 58 none / 5 extra; 4-9 builds 13 / 4; 1-3 builds 3 / 19. The 1-bit hidden PIPs of that kind: 14 none / 1 extra.
- Plant control: one bit removed from each 2-bit answer (142 gap, 35 hidden) was found again in 177 of 177.
- The real evidence that nothing is missing: the 166 gap PIPs with 10 or more corpus builds and no extra bit, 58 of them in the sibling group.
- **The extra bits settled from the pilot's kept builds** (2 Jan, both runs): an extra bit that is off in at least one honoured build with the PIP's answer bits set is a companion's (group 1). One set in every honoured build of both runs was dropped by the judge for a reason, listed (group 2).
  - Gap, 80 PIPs with an extra bit: 66 settled, all their extra bits companions'. 14 have group-2 bits (130 bits): 9 with 10+ corpus builds, 1 with 4-9, 4 with 1-3. Every one of those 130 bits is set in every control of both runs, so it goes with the source wire whether or not the PIP is used; it is not the PIP's.
  - Hidden certified, 9 PIPs: 5 settled as companions'. 4 have group-2 bits (48 bits), all set in every control of both runs, the same harmless pattern.
  - Plant: one true bit of each 2-bit answer (142 gap, 35 hidden) treated as extra lands in group 2 every time (177 of 177), and it is set in no control in either run. A missing bit would look like that; no extra bit does.
  - Group 1 over all: 8,976 gap and 8 hidden extra bits.

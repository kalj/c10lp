# us602: #56's 602 PIPs whose far reading was "u's" on three or four controls (1 Jan 2027)

Research track (#56 entry, worktree c10lp-own56). Counts, PIP names and driver names only; no bit lists (they stay on benny).

## Part 1: records, no builds
- The 602 PIPs have 1,048 far bits (446 PIPs with 2, 156 with 1).
  - Each is set in 0 of about 1,200 chunk builds that use neither u nor v.
  - 954 are in no PIP's feature bits.
- Every driver x->u seen with those 954 bits has no feature bits in our model: 797 drivers, no coded or certified one.
- Each driver–bit pair is all-or-nothing: 1,290 pairs set in every build of that driver, 1,001 in none.
  - The pairs set in no build are with 856 code-less, 26 coded-but-uncertified and 119 certified drivers.
- The 292 bits seen with more than one driver were tested per driver: none is set with every driver of u.
  - 15 had at least 3 drivers; all 15 are off with some driver and off with every certified driver seen.

## Part 2: probes
- 10 builds, 8 controls, farspan 4, the #56 routed file, seeds 110201-3; 3 streams, 2,179 builds.
- The #60 control read as expected in all three ("code cell not set / far cell … the code lacks it").

| Probe result | PIPs |
|---|---|
| confirmed, u's reading on >= 4 controls | 584 |
| confirmed, far bits refuted | 13 |
| far side undecided, driver's bits shown | 4 |
| far side undecided, stays undecided (leaves the #56 entry) | 1 |
| contradicted / possible extra bit | 0 / 0 |

- "Driver's bits, shown": every far bit is set in every build whose driver of u is the honoured builds' driver, and off in at least one build where another driver fed u.
  - These are R4_X15_Y14_N0_I22->C4_X15_Y10_N0_I15, R4_X25_Y28_N0_I28->C4_X27_Y24_N0_I20, R4_X10_Y13_N0_I24->C4_X11_Y9_N0_I17 and R4_X31_Y14_N0_I26->C4_X32_Y15_N0_I7.
- R4_X35_Y28_N0_I9->C4_X36_Y24_N0_I18 stays undecided.
  - Its driver LE_BUFFER_X35_Y28_N0_I13 had 2 of the 3 far bits off in 1 of its 4 u-only builds; the other 9 builds of that driver have them set.
  - It was the only exception to the all-or-nothing pattern seen. It is explained (records only: all 15 #56 chunks, 18,928 builds, and us602 s2):
    - Only far bit 1 goes with u's driver. It is set in every build where an LE_BUFFER drives u (I11 and I13, 23 builds, any target of u). It is off with the C4 drivers and R4_X32_Y28_N0_I22, and on with R4_X32_Y28_N0_I5.
    - Far bits 2 and 3 are a pair that doesn't go with u at all. They are set in 772 of 772 #56 builds that route R24_X26_Y24_N0_I0->C4_X34_Y25_N0_I7, and in 0 of the other 18,128. Of all routed PIPs, that one matches best; the next scores 0.85.
    - In us602 s2 that PIP happened to be routed in all 10 honoured builds, so the pair looked like part of the u's reading. In the odd build it wasn't routed.
    - So one "u's" reading can mix two things: a driver's bit and the bits of another PIP with no feature bits that is often routed alongside.
    - None of u's drivers named here is certified on master, and R24_X26_Y24_N0_I0->C4_X34_Y25_N0_I7 is neither certified nor has feature bits in our model. Nothing released is affected.

## Driver test (the 584 with a u's reading)
Per build of the stream: the driver of u, and whether the far bits are set. Bits that another routed PIP's feature bits explain in that build are not counted.

| Verdict | PIPs |
|---|---|
| clean: off with another driver | 253 |
| clean: u has no certified driver | 193 |
| clean: the far bits are in a certified driver's feature bits | 3 |
| open: only one driver seen, and u has certified drivers | 135 |
| set with a certified driver | 0 |

- All 584 have >= 4 usable controls going to >= 2 targets.
- A far bit is set in no build that uses neither u nor v.
- The 3 "in a certified driver's feature bits" are R4_X19_Y20_N0_I5->C4_X21_Y16_N0_I16 (R24_X12_Y20_N0_I0), R4_X14_Y7_N0_I5->C4_X16_Y3_N0_I16 (R4_X11_Y7_N0_I3) and R4_X19_Y8_N0_I5->C4_X21_Y4_N0_I16 (R24_X12_Y8_N0_I0).
  - Each far bit belongs to that certified driver's own feature bits, a mux bit shared with the code-less LE_BUFFER drivers.
  - So the certified feature bits hold the bit.
- 120 of the 584 had a build in which another driver set only some of the far bits. This fits two-bit mux selections that share one bit.
  - Their verdict is from the bits being off.
- The 135 "open" need a probe that forces u through a certified driver.

## Candidate (not probed)
- R24_X26_Y24_N0_I0->C4_X34_Y25_N0_I7: 2 bits set in 772 of 772 #56 builds that route it and in 0 of 18,128 others. It has no feature bits in our model and is not on master. A candidate for feature bits; not probed now (Tycho, 1 Jan).

Files: summary.json (counts), pips.json (per PIP: probe verdict, far class, controls, targets, drivers with category and whether the far bits are set in all, none, some (partial), or explained).

## odd8 and the earlier runs (2 Jan, odd8_driver.json)
- Count check: 619 entry PIPs have a u's reading in some run = 601 of us602's 602 (R4_X35_Y28_N0_I9->C4_X36_Y24_N0_I18 left the final entry; open135 lies inside us602) + 18 outside us602 and open135. Of the 18, 12 were refuted in another run; 6 not, and these 6 get a forced-driver probe (six-run, 8 honoured builds and 4 controls each).

## The six (2 Jan, six.json)
All 6 stay in #56's entry, and each record replaces the old u's reading. None is open, none goes to the guard, and no certified driver is withdrawn.
- R4_X35_Y28_N0_I6 and C4_X13_Y7_N0_I0: far bits off in 8 of 8 honoured builds and 4 of 4 controls with u's certified drivers (the drivers' feature bits are set in every build).
- C4_X40_Y23_N0_I15: the far bits are off in two builds with the PIP, one per certified driver, so neither the PIP nor either driver needs them. The likely owner is C16_X40_Y9_N0_I0->R24_X17_Y24_N0_I0: its net is routed in 9 of the 9 builds with the bits set and in 0 of the 3 without, and the whole net moves together.
- R4_X2_Y11_N0_I6, R4_X3_Y4_N0_I9, R4_X15_Y2_N0_I9 (one driver with feature bits each, certified): the driver's bits are set in every build. The far bits are set exactly in the builds that route another PIP (R4_X0_Y11_N0_I99->LOCAL_INTERCONNECT_X1_Y11_N0_I33, coded C4_X2_Y1_N0_I6->LOCAL_INTERCONNECT_X2_Y4_N0_I1, C4_X14_Y0_N0_I19->LOCAL_INTERCONNECT_X14_Y2_N0_I10) and are off in the 9, 12 and 7 builds without it. Verdict: driver fine; the far bits are another PIP's, shown.
- The earlier runs' records could not show this: tiersample's "far set" leaves out bits that the build's own routes explain, so the driver's feature bits never appeared there.

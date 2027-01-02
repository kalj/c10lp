# The round's v3 cases on the tile version, each looked at (2 Jan 15:44-15:55; look21.py, local output)

v3 (cconf3.py 01da54bf) on covt, 15,765 PIPs checked: agree 14,791, undecidable (companion) 769, no box 184, unexplained bit 20, predicted bit off 1. Tycho's rule, written before the output was read: tile anchoring is confirmed only if v3 shows 0 predicted bits off and 0 unexplained bits that survive a look (every case listed, none dropped). All 21:

## Predicted bit off (1): survives, probe queued
- C4_X3_Y7_N0_I12->R4_X4_Y10_N0_I15. Class C4|12|-1|-3|R4|15|x4y2, gap group (a) (gap -35, the same as all 3 measured positions: C4_X35_Y3->R4_X36_Y6, C4_X3_Y23->R4_X4_Y26, C4_X27_Y23->R4_X28_Y26, all answered in both runs, no flag). Not in or next to the hole; C4 column X3 (the interior's first column), no block column next to it.
- 2 predicted bits. In all 76 corpus builds routing it, one predicted bit is off and the other is on (off 76, on 0 for that bit).
- The builds do route it: the route records are Quartus's own routing (route.json paths; e.g. LE_BUFFER_X3_Y11_N0_I2 -> C4_X3_Y7_N0_I12 -> R4_X4_Y10_N0_I15 -> R4_X8_Y10_N0_I15 -> ...), not forced, with 4 different drivers and several continuations, and the other predicted bit is set in all 76.
- So the class prediction has a bit too many at this position, as far as the corpus shows. It stays a surviving case until a probe at its own position answers.

## Unexplained bit (20)
17 explained: the extra box bit follows another PIP routed in the same build, in every corpus build (at least 3) that routes that PIP:
- C4_X15_Y23_N0_I11->R4_X16_Y25_N0_I12 (2 cells): R4_X14_Y25_N0_I31->LOCAL_INTERCONNECT_X16_Y25_N0_I28, 228 of 228 (no model bits)
- C4_X19_Y24_N0_I9->R4_X16_Y25_N0_I24 (2 cells, group b): C4_X19_Y25_N0_I11->R4_X16_Y25_N0_I28, 132 of 132 (no model bits)
- C4_X22_Y4_N0_I8->R4_X23_Y4_N0_I3: R4_X20_Y4_N0_I21->LOCAL_INTERCONNECT_X23_Y4_N0_I19, 25 of 25 (model bits, not certified on 1895d23)
- C4_X27_Y12_N0_I16->R4_X28_Y15_N0_I8: LE_BUFFER_X28_Y15_N0_I20->R4_X24_Y15_N0_I33, 152 of 152 (model bits, not certified)
- C4_X30_Y11_N0_I0->R4_X31_Y11_N0_I9: C4_X30_Y11_N0_I0->R4_X27_Y11_N0_I26, 16 of 16 (same C4, other R4; no model bits)
- C4_X30_Y21_N0_I8->R4_X31_Y21_N0_I7: C4_X30_Y21_N0_I8->R4_X27_Y21_N0_I23, 27 of 27 (same C4)
- C4_X30_Y9_N0_I9->R4_X31_Y10_N0_I11: C4_X30_Y9_N0_I9->R4_X27_Y10_N0_I28, 31 of 31 (same C4)
- C4_X31_Y11_N0_I6->R4_X32_Y12_N0_I1: C4_X31_Y11_N0_I6->LOCAL_INTERCONNECT_X32_Y12_N0_I20, 163 of 163 (same C4)
- C4_X31_Y19_N0_I16->R4_X32_Y22_N0_I12: C4_X31_Y19_N0_I16->R4_X28_Y22_N0_I28, 30 of 30 (same C4)
- C4_X31_Y23_N0_I1->R4_X32_Y24_N0_I0: C4_X31_Y23_N0_I1->R4_X28_Y24_N0_I19, 26 of 26 (same C4)
- C4_X31_Y23_N0_I16->R4_X32_Y26_N0_I12 (2 builds, 1 cell each): C4_X31_Y23_N0_I16->LOCAL_INTERCONNECT_X32_Y26_N0_I35, 109 of 109; R4_X31_Y26_N0_I27->LOCAL_INTERCONNECT_X32_Y26_N0_I35, 839 of 839
- C4_X35_Y13_N0_I11->R4_X32_Y13_N0_I24 (group b): R4_X36_Y13_N0_I33->R4_X32_Y13_N0_I28, 866 of 866 (model bits, not certified)
- C4_X35_Y23_N0_I6->R4_X36_Y24_N0_I1: C4_X35_Y23_N0_I5->R4_X32_Y24_N0_I23, 353 of 353
- C4_X35_Y24_N0_I8->R4_X36_Y26_N0_I9: C4_X35_Y25_N0_I9->R4_X32_Y26_N0_I33, 1,797 of 1,797
- C4_X35_Y8_N0_I6->R4_X36_Y9_N0_I15: C4_X35_Y8_N0_I6->R4_X32_Y9_N0_I32, 13 of 13 (same C4)
- C4_X35_Y9_N0_I20->R4_X36_Y12_N0_I16: R4_X36_Y12_N0_I16->C4_X35_Y8_N0_I14, 13 of 13 (same R4, onward)
- C4_X3_Y7_N0_I23->R4_X4_Y9_N0_I11 (2 builds, 1 cell each): C4_X3_Y7_N0_I23->R4_X0_Y9_N0_I132, 9 of 9; R4_X4_Y9_N0_I11->LOCAL_INTERCONNECT_X4_Y9_N0_I36, 12 of 12

3 survive (no routed PIP of the build has the cell in every build routing it, with at least 3 builds):
- C4_X19_Y2_N0_I17->R4_X20_Y5_N0_I4 (group a; one of the class's measured positions; row Y2, the interior's first row): 1 corpus build, 2 unexplained cells; best candidates 197 of 431 and 187 of 272.
- C4_X31_Y2_N0_I14->R4_X32_Y5_N0_I14 (group a; a measured position; row Y2): 1 corpus build, 1 cell; the only candidate with it is in 1 build.
- C4_X35_Y15_N0_I11->R4_X32_Y17_N0_I32 (group b): 4 corpus builds; one cell is set in 3 of them, best candidate 7 of 9 (the other cell is explained, 59 of 59).

So 4 cases survive the look: 1 predicted bit off and 3 unexplained bits. Under the rule, tile anchoring isn't confirmed while they stand.

## Probe of the 4 at their own positions (case4-run; fixed before any build, 2 Jan 15:51)
- hops.json b56d168204c41687 (the 4 PIPs), pcodes.json 81ab22a2cf6071c3 (placeholders), key/PRED.json 3012e7d51796e39d (the frozen tile prediction for them; local, bits), run.sh 74cfa88b398c577b, pjB8.py a2776f3bee967a9d.
- A --nets 20 --pack 5 seed 115401, B --nets 30 --pack 4 seed 115402, --builds 10 --controls 4, --farspan 4 (far reading on), 12 workers, one after the other. Starts when gapx's run A has ended, before gapx's run B (gapx's driver is paused with SIGSTOP between its runs; its run A continues).
- Then the answers are hashed and compared with the prediction: equal / missing a bit / has more / other / unanswered, and any far bit.

## Raw reading, no builds (2 Jan ~16:05; raw.py, Tycho's check)
The index stores, per build, the cells set in the build and not in the reference design lo_quartus_0000.rbf (classsolve._one: build & ~reference). A bit set in the reference is therefore never in the index, and v3 reads it as not set.
- C4_X3_Y7_N0_I12->R4_X4_Y10_N0_I15, read raw from the RBFs:

| | in the reference | 76 builds routing it | 76 builds not routing it (fixed draw, seed 20270102) |
|---|---|---|---|
| predicted bit 1 (the control) | not set | raw set 76, index set 76 | raw set 0, index 0 |
| predicted bit 2 (v3's "off" bit) | set | raw set 76, index 0 | raw set 5, index 0 |

  The "off" bit is set in every build that routes the PIP: the prediction is right and the index hid the bit. It is set in the reference and in 5 of 76 builds that don't route the PIP, so it is a bit that most designs clear; the builds can't show it through the index. v3's verdict should have been "undecidable", not "predicted bit off".
- Of the 15,768 PIPs in the check's prediction, only this one has a predicted bit set in the reference (15,767 have none). So no other verdict changes.
- The probe judge (pjB8 / pj.py search) reads the RBFs raw (set in every H build, in no control), with no reference subtraction, so the bit can be seen there when the controls clear it, as 71 of the 76 non-routing builds do.

## The 3 unexplained bits
- The index only holds cells set in the build and not in the reference, so each extra cell is set in the build, raw.
- C4_X19_Y2_N0_I17->R4_X20_Y5_N0_I4 and C4_X31_Y2_N0_I14->R4_X32_Y5_N0_I14 are measured positions of their own classes, answered in two runs with no far bit. So the probe at these very positions found the PIP's bits without the extra cells, and the far reading (bits in every H build, in no control) found nothing extra. The extra cells in their one corpus build each go with something else in that build.
- Row Y2 as a whole (C4 in row Y2): agree 683, undecidable 38, no box 6, unexplained bit 2 (these two). Other row-Y2 members of their classes: 2 agree each. No sign of a row-wide cause.
- C4_X35_Y15_N0_I11->R4_X32_Y17_N0_I32: class members 13 agree, 3 undecidable; its measured positions (X11_Y3, X35_Y23, X35_Y3) answered in two runs with no far bit.
- The probe of the 4 goes ahead as hashed.

## Filter at the head c6b59158 (a build with "on": [] is skipped too; reusegate.py sha256 16e69b829feaa685)
QUALIFIES 6,173 (3282fc0: 5,372; fa7c103: 2,448); qualified and not covered 0. Too few independent builds 459. Covered, refused by builds_enough: 1,269 (a build without a single driver 1,040, one driver only 257, no continuation 68). Two-runs rule: 239. Lost only to the measured-position rule: 4,791 PIPs in 386 classes, all 386 with another position that passes.

## Probe result (built 16:14:56-16:22, judged and hashed 16:22:02)
A 14 builds, B 14 builds. Answers hashed before the comparison (answers_hashed.txt: A_c 019775a7, B_c 76c85e97). Counts: A_counts.json, B_counts.json (bits stay local).

| PIP | run A | run B |
|---|---|---|
| C4_X3_Y7_N0_I12->R4_X4_Y10_N0_I15 (case 1) | answer, 10 H / 4 C, equal, far 0 | answer, 9 H / 4 C, equal, far 0 |
| C4_X19_Y2_N0_I17->R4_X20_Y5_N0_I4 | answer, 10 / 4, equal, far 0 | answer, 10 / 4, equal, far 0 |
| C4_X31_Y2_N0_I14->R4_X32_Y5_N0_I14 | answer, 10 / 4, equal, far 0 | answer, 10 / 4, equal, far 0 |
| C4_X35_Y15_N0_I11->R4_X32_Y17_N0_I32 | no answer (3 controls, under 4); near set equal, far 0 | answer, 10 / 4, equal, far 0 |

- Every answer equals the frozen tile prediction, no far bit in either run (far reading on, --farspan 4); subsets of 8 H / 4 C: same 5 of 5 for each answer. xref: nothing to cross-check (no flags).
- Case 1: the reference-set bit is found in both runs (the controls clear it), so both predicted bits belong to the PIP, as the raw reading said.
- The 3 unexplained bits: at their own positions the PIPs have exactly the predicted bits and nothing more, far reading included. The extra cells in their corpus builds belong to something else in those builds.
- tiersample's own summary line ("wrong or doubtful 4", "far cell ... the code lacks it 4") compares with the placeholder pcodes.json ([[0, 0, 7]] for each PIP), not with the prediction: it carries no information here.
- With these, all 21 v3 cases of the round are explained: 17 by other routed PIPs, 1 by the reference (hidden bit), 3 by the probe.

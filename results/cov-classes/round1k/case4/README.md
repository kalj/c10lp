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

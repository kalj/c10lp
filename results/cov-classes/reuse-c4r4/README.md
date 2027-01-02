# C4->R4 reuse test (2 Jan 2027): do bits measured at some positions of a class hold at its other positions?

Same design as reuse-r4r4 (see its README), for kind C4->R4; run before it (Tycho, ~03:05). Written and hashed before any run (sha256, first 8): sel.py c8b79fa8, SEL.json e0b4fe46, hops.json e9c7a620, predict.py 50d45552, judge pjB8.py a2776f3b. A measurement, not a certificate.

## Selection (sel.py, seed 20270107)
- Missing C4->R4 PIPs: in #56's routed file, not certified, no model feature bits, not used in the pilot, hidden2, the speed batches, the R4->R4 reuse selection or #56's entry. Inside: both wires at X 3-36, Y 2-27. Grouped by class key (classsolve.key_of).
- 7,252 keys have ≥ 6 inside missing PIPs; 6,074 have no certified member. "Touches": as for R4->R4 (columns [min(xu, xv) − 1, max(xu, xv) + 1] hold X13/18/25/34, or an end in or next to the hole X1-10, Y14-20).
  - Clean keys: 957. Block keys (every member touches, at least one at a block column): 3,267. The rest touch the hole or only some members touch.
  - Drawn in proportion to the pool with at least 30 each: 30 clean + 100 block.
- Per key 2 learning + 3 test positions (greedy farthest points over v's position). 650 PIPs.
- Recorded per key: the two wires' rows (yu, yv) at all 5 positions; for block keys, same v column or not and the block columns touched. All 100 block keys have the same v column at their 5 positions (X18 29, X13 27, X25 26, X34 10, X13+X18 8).

## Runs, prediction and criteria
As reuse-r4r4: two runs at 8 + 4 (A --nets 20 --pack 5 seed 114401, B --nets 30 --pack 4 seed 114402), 12 workers each, stop at 16 GB RSS per run or 3 h. Prediction from the learning positions only (all available learning answers equal relative to v's anchor; else no prediction, counted), no shift correction, written and hashed before any test answer is read.
1. Main number: test PIPs equal to the prediction / answered test PIPs with a prediction; differences split missing / has more / other; by clean / block (and block column), and by rows.
2. The two runs agree for ≥ 99% of the PIPs answered in both.
3. Every difference explained from the builds or listed as unexplained.
Counts and PIP names only; no bits.

## Results (2 Jan 2027, 04:26-04:30)
Run A: 1,560 builds in 3,482 s, peak RSS 8.6 GB. Run B: 1,950 builds in 4,236 s, peak 9.1 GB. Answers hashed 04:26:13 (logs/answers_hashed.txt); prediction from the learning positions hashed after (PRED.json sha256 eaf17fe9…), then compared (compare.py 8ec8becd).
- Predictions: 124 of 130 keys (27 of 30 clean, 97 of 100 block). 6 keys had no prediction because a learning position was unanswered in both runs. 0 keys' learning positions disagreed.
  - 372 test PIPs with a prediction: 237 with 2 bits, 135 with 1.
- **Main number (criterion 1): 358 of 358 answered test PIPs equal the prediction.** 0 missing a bit, 0 with more, 0 other.
  - 265 of them were answered in both runs, all equal.
  - 14 test PIPs were not answered in either run, and 1 was flagged in one run.
  - Split:
    - clean 78 / 78
    - block 280 / 280 (X13 72, X13+X18 20, X18 81, X25 77, X34 30; all 100 block keys have one v column)
    - C4 wire not in a block column 301 / 301 (223 in both runs)
    - C4 wire in a block column (X13/18/25/34) 57 / 57 (42 in both)
- Run agreement (criterion 2): 470 of 470 PIPs answered in both runs give the same bits (all 650 PIPs, learning and test).
- Differences to explain (criterion 3): none.
- Bound: the 358 test PIPs come from 124 keys, and PIPs of one key aren't independent (a wrong class makes all its PIPs wrong). Per key: 0 of 124 keys with an error, below about 2.4% of keys at 95% (rule of three). Per PIP, 0 of 358 would give below about 0.84% only if the PIPs were independent.

## Corpus check of the predictions (steps 2-3, 2 Jan ~04:35)
cconf.py (f50a8ebb), corpus index (161,911 builds; routes and set bits). Per test PIP with a prediction, in each corpus build routing it: (a) every predicted bit set; (b) no set bit in v's mux box (frame × row box of the certified PIPs' bits into v) unexplained by routed PIPs and the prediction.
- 372 test PIPs with a prediction, all with ≥ 1 corpus build.
  - agree 319 (of these, the probe found 309 equal and left 10 unanswered). By corpus builds: 6+ 270, 3-5 32, 2 17.
  - predicted bit off 0; unexplained bit 0.
  - undecidable (every build shares one other PIP into or out of v) 18, not counted as confirmed; 13 of them have 1 corpus build.
  - no mux box (no certified PIP into v) 35.
  - C4 wire not in a block column: agree 289, undecidable 18, no box 5. In X13/18/25/34: agree 30, no box 30.
- Controls:
  - Shuffled predictions (another key's of the same size at this position): predicted bit off 337, no box 35, agree 0.
  - Plant (2-bit predictions with one true bit removed): (b) reports it in 185, misses 30, no box 21, undecidable 1. All 30 misses have the removed bit outside v's mux box and never explained, so (b) is blind outside the box its certified siblings span.

## Variant 2 of check (b) (developed here, 2 Jan ~05:00; frozen before use on unseen data)
cconf2.py sha256 1c59c868 (uses cconf.py f50a8ebb). Box = v's mux box widened by 1 frame and 1 row on every side. The margin comes from this data: every measured learning bit lies inside v's mux box or at most 1 frame / 1 row outside. For a v with no certified PIP into it, v2 uses the class's learning bits moved to this position, +1, reported apart (weak plants there). A first try (one shared envelope at v's anchor, 402 frames wide) rejected 236 of 337 right predictions and was dropped before the freeze.

Developed-here numbers, 337 test PIPs with a mux box:
| | v1 | v2 |
|---|---|---|
| right prediction: agree | 319 | 319 |
| right prediction: undecidable (companion) | 18 | 16 |
| right prediction: unexplained bit (false rejection) | 0 | 2 |
| plant, lower-row bit removed: caught | 171 of 216 | 216 of 216 |
| plant, higher-row bit removed: caught | 166 of 216 | 216 of 216 |
| wrong third bit added: (a) fails | – | 306 of 306 |

No-mux-box PIPs (35): v2 class box agree 33, undecidable 2; plants caught 21 / 21 each; wrong third bit 28 / 28. Undecidable and no-mux-box PIPs stay "not confirmed" in both variants. The numbers that count come from the frozen v2 on the R4->R4 reuse test and the round's audit.

## Per-PIP records (records.json, 2 Jan ~06:10)
One record per PIP: pip, key (class key: wire kinds and geometry, no bits), group (clean / block), role (learning / test), outcome (test: compare.json's verdict; learning: answered in both runs / one run / not answered / flagged), v2 and v2_box (frozen v2's verdict and box kind, test PIPs only), corpus_builds (test PIPs only). No bits and no frame positions.

## Code reading of frozen v2 (Tycho / Kepler #84, 2 Jan ~06:00)
- (a) Can an uncertified routed PIP's bits explain a bit near the mux? **Yes, in frozen v2**: the explanation set is the switch model's bits of every routed PIP in the build (cconf.py fb = Model.bits), with no certified filter. It must not, so this is v3: only PIPs certified on master 1895d23 may explain. Count of affected PIPs with the certified-only rule: **0 of 372** here (352 agree, 18 undecidable, 2 unexplained, all unchanged) and 0 of 372 in the R4->R4 test. v3 is judged on the round's audit PIPs.
- (b) A bit also set in the reference design: the corpus index stores a build's cells as build AND NOT reference (classsolve._one, lo_quartus_0000.rbf), so such a bit is never "set": it is not seen. For (a) that is safe: a predicted bit set in the reference would read as off and fail (none of the 372 predictions has one). For (b) it is a blind spot: a missing bit that the reference also sets can't be seen. The v2 box holds reference-set cells for 1 of 372 test PIPs here and 0 of 372 in the R4->R4 test.

# R4->R4 reuse test (2 Jan 2027): do bits measured at some positions of a class hold at its other positions?

Written and hashed before any run (sha256, first 8: sel.py 15b91edd, SEL.json 00bdf0a3, hops.json 5c3f94a9). Master 1895d23 worktree, #56's routed file. A measurement, not a certificate: nothing here is released.

## Selection (sel.py, seed 20270106)
- Missing R4->R4 PIPs: in #56's routed file, not certified, no model feature bits, not used in the pilot, hidden2, the speed batches or #56's entry.
- Inside: both wires at X 3-36, Y 2-27. Grouped by class key (classsolve.key_of).
- 2,846 keys have ≥ 6 inside missing PIPs; 2,604 of those have no certified member at any position.
- "Touches or crosses a block column or the hole" (my definition): the column interval [min(xu, xv) − 1, max(xu, xv) + 1] holds X13, X18, X25 or X34, or an end lies in or next to the hole (X1-10, Y14-20).
  - Clean keys (no member touches): 325; 100 drawn.
  - Block keys (every member touches, at least one at a block column): 1,872; 30 drawn, reported apart.
- Per key: 2 learning and 3 test positions, as far apart as the key allows (greedy farthest points over v's position, Manhattan). 130 × 5 = 650 PIPs.

## Runs
Two runs at 8 honoured + 4 controls (A --nets 20 --pack 5, B --nets 30 --pack 4), 12 workers each, side by side. Per run: stop at 16 GB (ulimit -v) or 3 h. Judge pjB8.py (hidden2's pjB.py, a2776f3b with the 8 / 4 threshold), CRC bytes left out, cross-run refutation (xref.py), the fixed dropped-by-some-controls listing.

## Prediction (before the test answers are opened)
From the learning positions' answers only: each learning answer relative to v's anchor. If the two agree, that relative set moved to each test position's anchor is the prediction. If they disagree, or one has no answer, the key gets no prediction (counted). The predictions are written and hashed before the test positions' answers are read.

## Criteria
1. Main number: test PIPs whose measured bits equal the prediction / all answered test PIPs with a prediction. Each difference split into missing a bit / has more / other. No pass threshold.
2. The two runs agree for ≥ 99% of the PIPs answered in both.
3. Every difference is explained from the builds or listed as unexplained.

Counts and PIP names only; no bits.

## Changed before the runs (2 Jan ~03:00, Tycho)
- Redrawn with the same seed: 50 clean keys + 80 block keys (was 100 + 30; the first selection is kept locally as key_v1). New hashes: sel.py 8b414176, SEL.json 71e6df7f, hops.json e836237b, predict.py 581f92c9 (unchanged).
- Per block key, recorded at selection: whether its 5 positions all have the same v column, and which block columns it touches. Of the 80: same v column 76 (X34 26, X25 19, X18 14, X13 13, X13+X18 4); different v columns 4 (all X18+X34). Results are reported split by these.
- Pool outside both groups: 407 keys touch the hole or only some members touch a block column; not drawn.
- Predictions stay relative to v's anchor with no shift correction. No second, shift-corrected prediction: I have no measured per-column shift for R4->R4 (the X34 shift was measured on C4->R4).

## Results (2 Jan 2027, 05:32-05:45)
Run A: 1,560 builds in 3,278 s, peak RSS 7.3 GB. Run B: 1,950 builds in 3,898 s, peak 7.9 GB. Answers hashed 05:32:56; prediction from the learning positions hashed after (PRED.json sha256 dd0d5dbc…, predict.py 581f92c9), then compared (compare.py 8ec8becd).
- Predictions: 124 of 130 keys (47 of 50 clean, 77 of 80 block). 6 keys had a learning position unanswered in both runs, 0 keys' learning positions disagreed. 372 test PIPs with a prediction (276 with 1 bit, 96 with 2).
- **Main number (criterion 1): 365 of 365 answered test PIPs equal the prediction.** 0 missing a bit, 0 with more, 0 other; 286 of them answered in both runs, all equal. 7 test PIPs not answered in either run.
  - Split: clean 138 / 138; block 227 / 227 (X13 38, X13+X18 12, X18 38, X18+X34 with a different v column 12, X25 52, X34 75).
  - No end in a block column 294 / 294; an end in a block column 71 / 71.
- Run agreement (criterion 2): 498 of 498 PIPs answered in both runs give the same bits (all 650). 1 PIP flagged in run B (R4_X35_Y7_N0_I21->R4_X31_Y7_N0_I20, a learning PIP), answered in run A.
- Differences to explain (criterion 3): none.
- Bound: 0 of 124 keys wrong, below about 2.4% of keys at 95% (rule of three). Per PIP, 0 of 365 gives below about 0.82% only if the PIPs were independent. With the C4->R4 test: 0 of 248 keys, below about 1.2%.

## Corpus check of the predictions (unseen data for variant 2)
cconf.py f50a8ebb (v1) and the frozen cconf2.py 1c59c868 (v2), not changed since the freeze; report v2report.py over the frozen output.
- v1, 372 test PIPs: agree 279 (6+ builds 243, 3-5 30, 2 6); predicted bit off 0; unexplained bit 0; undecidable (companion) 21; no mux box 72.
- v2, one line per outcome, by corpus builds:
  - mux box + 1: agree 279 (2 builds 6, 3+ 273; probe equal 273, not answered 6); undecidable 21 (1 build 15, 2 builds 3, 3+ 3); unexplained bit 0; predicted bit off 0.
  - class box + 1 (no certified PIP into v): agree 71 (3+ builds), undecidable 1. Not confirmed (reported apart).
- **Decisive line: v2 agree with ≥ 2 corpus builds and wrong by the probe: 0.** (The probe found no wrong prediction at all in this test, so the line can't fail here; v2 also rejected none of the 365 right ones.)
- Plants on the same PIPs (96 two-bit predictions):
  - lower-row bit removed: v1 caught 63, no box 33; v2 caught 63 of 63, plus 33 of 33 with the class box.
  - higher-row bit removed: v1 caught 56, missed 5, undecidable 2, no box 33; v2 caught 63 of 63, plus 33 of 33.
  - wrong third bit added: (a) fails in 284 of 284 (mux box) and 66 of 66 (class box).
  - shuffled predictions (v1): predicted bit off 300, no box 72, agree 0.

## Per-PIP records (records.json, 2 Jan ~06:10)
One record per PIP: pip, key (class key: wire kinds and geometry, no bits), group (clean / block), role (learning / test), outcome (test: compare.json's verdict; learning: answered in both runs / one run / not answered / flagged), v2 and v2_box (frozen v2's verdict and box kind, test PIPs only), corpus_builds (test PIPs only). No bits and no frame positions.

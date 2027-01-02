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

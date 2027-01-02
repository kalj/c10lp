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

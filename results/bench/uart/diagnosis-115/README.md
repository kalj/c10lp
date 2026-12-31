# #115: the place-only diagnosis failure, fixed on research/115-diagnosis (bb3cfa2, from master 34e4f8d)

**The fix** (nextpnr/npnr_io.py): npnr_io runs a place-only diagnosis with the last seed after a round where some seed names a failing net. When that run can't legalise a pin-fed LE, the LE's LAB set is now widened by the current region, as for any placement failure, and the next round starts.
- The round limit stays the stop.
- A cell that is already widened, or isn't pin-fed, still ends the run as before.

**Runs:** the UART benchmark (`../uart_bench.v`, with the "= 0" change), C10LP_R1_MAXARCS=600, nextpnr-bench (pinned + placer-region.patch). Same boxes as `../builds.json`.

| Box | Before (master) | With the fix |
|---|---|---|
| b3 | stops in round 1: the place-only run failed | round 1: le2 widened; round 2: net n190 fails and no pin-fed end has another LAB (stop) |
| b6 | stops in round 2: the place-only run failed | round 2: le0 widened; round 3: net n299 fails, its driver le177 at X12Y17/LE13 (stop) |
| b10 | stops in round 0: the place-only run failed | rounds 0-1: le3, le0 widened; round 2: net n129 fails (stop) |
| b1 (control) | certified, identical, round 2 | same rounds; certified, identical (RCF bit only), 230 s |
| b5 (control) | certified, identical, round 1 | same; certified, identical, 231 s |
| b8 (control) | certified, identical, round 2 | same; certified, identical, 230 s |

- The three far boxes now get past the diagnosis step and end on a real routing failure.
- b6's failing net is a carry sum at LE13, which the pass-element step (research/100-bench) addresses.
- The controls are unchanged.

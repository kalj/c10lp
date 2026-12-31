# #96 benchmark 1: a UART loopback (Tycho, 31 Dec)

**Design** (`uart_bench.v` = `uart_loop.v` + the two UART modules)
- **Source:** uart_tx / uart_rx from alexforencich/verilog-uart, commit 1b867e53af738e4a8bc7c839ca2f1c07f40382dc, MIT (Copyright (c) 2014-2017 Alex Forencich; the licence text is kept in each module).
- **Protocol:** 8N1, fixed divider: prescale 52 = 48 MHz / (115200 x 8).
- **Wrapper `uart_loop(K, A, B, C, D -> Q)`:**
  - The transmitter sends 0, 1, 2, ... back to back into the receiver over the line `txd ^ B` (B = 1 injects errors).
  - A checker compares each received byte with the expected one (it resynchronises on the received byte) and keeps a sticky error flag.
  - A = reset; a 16-cycle power-on reset also runs after configuration. C clears the error flag.
  - Q = registered `D ? rx_count[3] : seen & !err`.
- No ROM / RAM. Not loaded on a board.

**Source change.** `reg txd_reg = 1;` (uart_tx) and `reg rxd_reg = 1;` (uart_rx) are changed to `= 0`, with a comment.
- **Why:** since #108 (31 Dec) the netlist step refuses a register that starts at 1, because the device starts every register at 0. The first build stopped there: "rx.rxd_reg_dffeas_q: a register that starts at 1 (power_up high)".
- **Why it is safe:** both modules' resets set the two registers to 1, and the wrapper holds the reset for the first 15 cycles.
- **Re-simulated:** the same result as before the change (below). Tycho opens an issue for supporting registers that start at 1.

**Simulation** (yosys `sim`, 60,000 cycles per case; `sim/`)
- A=B=C=D=0: 14 bytes received in order, one per 4,161 cycles (10 bits x 416); err stays 0; Q rises after the first byte.
- D=1: Q toggles after 8 bytes.
- B=1: err is set on the first byte; Q stays 0.
- A=1: nothing is sent.

**Flow settings**
- Worktree c10lp-bench at master 4bb6da5d04181a67543baa07df4bfb003a2cba1f (the edge release). C10LP_GOALD=1 only; the edge entry is on by default; M9K entry off.
- C10LP_R1_MAXARCS=600: Tycho's change from the default 5,000, so that a stuck router1 run stops before the 900 s safety timeout.
- nextpnr: the pinned build plus research/106-small's nextpnr/placer-region.patch, binary 69bf46d56e9b8f38.
- Databases rebuilt on 4bb6da5, equal to Tycho's:
  - 602,597 strict switches
  - strict-db 2cbc5faddac4ae7f
  - tables 83382be1bcaea1b1 (with C10LP_STRICT=1: 46f71d46524943ba)
- `design.py out/uart_loop.v uart_loop --strict` with the full check: ycheck = Quartus with our placement and routing, then gate.

## Builds (`builds.json`, `boxes.json`, `run.sh`)

**Netlist:** 220 LEs (220 LUT4s, of which 102 registered), 4 inputs, 1 output. 8 carry chains: lengths 19, 19, 8, 8, 4, 4, 4, 4, so the longest is 19 LEs (the 19-bit prescale counters).

**Placement boxes instead of seeds:** the flow has no seed offset (nextpnr seeds 1..N per round), so Tycho chose 10 placement boxes (C10LP_REGIONS, one box each, everything else default). The sizes are 4 x about 24 LABs, 3 x about 40 and 3 x about 80. Fill = 220 LEs / (16 x LABs).

| Build | Box | Where | LABs | Fill | Result | Failing net and its driver | Time |
|---|---|---|---|---|---|---|---|
| b0 | design.py default regions | interior near X4-X8 Y5-Y8 | 20-81 | - | not certified, routing | n299: a carry-chain sum (le177, LE13) | 20 s |
| b1 | 5,6,10,9 | interior | 24 | 0.57 | **certified, identical** (21 LABs used) | - | 231 s |
| b2 | 26,1,33,3 | bottom edge row | 24 | 0.57 | not certified, routing: congestion, no net named | (router1 gave up after 600 arc routes) | 26 s |
| b3 | 35,25,40,28 | top edge row, right corner | 24 | 0.57 | not certified, placement | no legal place for the pin-fed LEs (inputs A-C) | 4 s |
| b4 | 2,20,9,22 | above the hole | 24 | 0.57 | not certified, routing | n243 (le196); the row above the hole, see below | 131 s |
| b5 | 26,11,33,15 | interior | 40 | 0.34 | **certified, identical** (23 LABs used) | - | 231 s |
| b6 | 10,14,17,19 | right of the hole, across M9K X13 | 42 | 0.33 | not certified, placement | no legal place for the pin-fed LEs | 6 s |
| b7 | 1,24,8,28 | top edge row, left corner | 40 | 0.34 | not certified, routing | n293: a carry-chain sum (le179, LE15) | 10 s |
| b8 | 19,8,29,15 | interior, across M9K X25 | 80 | 0.17 | **certified, identical** (25 LABs used) | - | 231 s |
| b9 | 1,1,10,8 | bottom edge row, left corner | 80 | 0.17 | not certified, routing | n260 (registered pt0, X2Y3) | 340 s |
| b10 | 3,12,12,22 | around the hole | 75 | 0.18 | not certified, placement | no legal place for the pin-fed LEs | 10 s |

**Certified:** 3 of 11 (b1, b5, b8), all interior boxes. All 3 are identical to Quartus's build except the RCF-mode bit, with every branch honoured, timing PASS and gate PASS. **0 certified designs differ.**
- Decompiled netlist: EQUIVALENT.
- Source check (#113, 74a4c38): "synthesis against the source undecided: no proof in time (60 s a step); no difference in 100000 cycles of simulation".

**Failures (8):**
- 4 routing failures on a named net.
- 1 routing failure from congestion.
- 3 placement failures: in boxes far from the input pins, the LEs fed by A, B and C found no legal place.

## Why the carry sums don't route (`debug/`)

**Method:** every failing round was re-run under a wrapper that adds `--debug` to the same binary (`debug/nextpnr-debug-wrapper.sh`). The reruns reproduce the original rounds exactly. `debug/noroute_all.json` lists every arc router1 found no route for at all, with its source wire (the LE output) and sink.

**Hypothesis (Tycho):** the failing sums are the ones a long chain puts in LE13 or LE15. Strict placement keeps ordinary logic out of those two positions (#100), but a chain of more than 13 LEs has to pass through them.

**Test 1: where the unroutable arcs start.** The UART runs I re-ran with debug output (b0, b2, b4, b7, b9; 81 unroutable arcs):

| Run | Unroutable arcs | From LE13 / LE15 | Other sources |
|---|---|---|---|
| b0 (default regions) | 23 | 16 | 7: X2Y3 LE14 (5) and LE6 (2), near the bottom-left corner |
| b7 (top-left corner) | 11 | 11 | 0 |
| b4 (above the hole) | 42 | 10 | 32: ordinary LEs (LE0 / LE4 / LE7) in row Y20, the first row above the hole |
| b9 (bottom-left corner) | 5 | 0 | 5: X1-X3 Y1-Y4 |
| b2 | 0 | 0 | congestion, no arc unroutable |

All 3 named failing nets of the first build (n293, n188, n299) are LE13 / LE15 chain sums.

**Test 2: controls** (`controls/`, default regions):

| Design | LEs | Result | Unroutable arcs, by source |
|---|---|---|---|
| add8_comb: 8-bit adder, sums unregistered into LUTs | 29 | certified, identical, first round, 18 s | none |
| add8_reg: the same with registered sums | 29 | certified, identical, first round, 20 s | none |
| add20_comb: 20-bit adder, sums unregistered into LUTs | 73 | certified, identical, but only in round 9 (78 s) | 160, all from LE13 (85) / LE15 (75) |
| add20_reg: the same, registered in the chain LEs | 73 | certified, identical, only in round 8 (97 s) | 95, all from LE13 (38) / LE15 (57) |

- The 8-bit chains avoid LE13 and LE15 and route at once.
- The 20-bit chains fail on exactly the LE13 / LE15 sums until the flow finds a LAB whose exits work (several rounds of moving cells out of LABs, then router2 in a smaller box).
- A registered sum has the same trouble, as Tycho predicted: the register uses the same output buffers.

**Hypothesis:** confirmed for the chain failures.

**A second cause (not carries):**
- b4: 32 unroutable arcs from ordinary LEs in row Y20, directly above the hole.
- b9 and the default run: 12 arcs in the bottom-left corner (X1-X3, Y1-Y4).
- Both look like LABs with few certified exits in general. Not analysed further.

**Test 3: why the random validation designs never showed it.**
- The committed strictval records (295 files at 4bb6da5): 40,808 certified designs, of which 192 (0.5%) have a chain of 14 LEs or more. All 192 are identical to Quartus's build.
- Their generator (designcheck.design4) only makes registered counters, accumulators and comparators (`r <= r + x`). A sum is never read unregistered by another LUT, and per block only 1-3 random bits leave the LE (to Q's parity).
- Regenerated from their seeds, the 192 designs observe 821 bits; 27 of them (in 24 designs) are at chain index 13 or 15.
  - Caveat: bit index = LE position only if the chain starts at LE0.
- So the pattern is rare there, and an unregistered sum into another LUT never occurs.
- Tycho owns any change to the generator.

**Corpus: the exits Quartus uses from LE13 / LE15** (`debug/exits.json`; all 161,911 builds; one LE has two output buffers, I = 2n and 2n + 1; "certified" = in the strict table released at 4bb6da5):

| LE | Exit to | Distinct switches Quartus used | Certified | Uses (build x switch) |
|---|---|---|---|---|
| LE13 | R4 | 2,303 | 947 | 47,276 |
| LE13 | C4 | 2,097 | 907 | 36,246 |
| LE13 | local line | 1,069 | 377 | 53,090 |
| LE15 | R4 | 2,328 | 503 | 38,524 |
| LE15 | C4 | 1,525 | 605 | 13,028 |
| LE15 | local line | 1,277 | 303 | 33,210 |
| for comparison: LE6 | R4 | 5,331 | 3,403 | 1,309,394 |
| LE6 | C4 | 5,464 | 4,267 | 1,041,216 |
| LE6 | local line | 2,100 | 2,065 | 144,402 |

- **Certified share:** 32-41% of the exits Quartus used from LE13 / LE15 are certified, against 64-98% for LE6.
- **Evidence:** the corpus has 18-29 times fewer uses from these positions than from LE6 (17-25 builds per distinct switch, against about 190 for LE6). So the 6,957 seen-but-uncertified exits (LE13 3,238, LE15 3,719) have thin evidence.
- Per buffer index: `debug/exits.json`.

**Not done:** Quartus's own unconstrained build of this design, to see which switches its LE13 / LE15 sums use. Our flow's Quartus runs keep our placement, and an unconstrained build with route back-annotation would need a new project setup. The corpus counts above answer the question in aggregate.

No bitstreams, no decoded bits: only switch / wire names, LE positions and counts.

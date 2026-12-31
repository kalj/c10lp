# #96: the pass-only carry bit, tested in the source (Tycho, 31 Dec)

**Question:** does a carry chain route when it puts no sum at LE13 or LE15? The test does this with elements that only pass the carry, and leaves the flow unchanged.

Setup:
- Worktree c10lp-bench at master 4bb6da5, the same databases as `../uart/`.
- C10LP_GOALD=1, C10LP_R1_MAXARCS=600, default regions unless named.
- Every nextpnr run went through the `--debug` wrapper (`../uart/debug/`), so unroutable arcs are counted for every seed of every round.

**Result: it works.**
- With pass elements at chain index 13 and 15, the 20-bit adders route in round 0 instead of rounds 9 and 8. They are certified and identical to Quartus's build, and the source check is proven.
- The 40-bit adders and the UART (default regions) are certified and identical where the plain versions fail.
- No run of a pass-element design has an unroutable arc.
- **Quartus keeps the pass elements:** at our placement its build has the same bits (only the RCF-mode bit differs, as always). No certified design differs.

## The pass element (`designs/gen.py`)

**Form:** a C10LP_ALU cell (one LE in arithmetic mode, `yosys/c10lp_alu_sim.v`) with MASK = 16'hF0F0.
- Carry-out = M[a + 2b + 4cin] = cin for every a, b.
- Its sum (M[8 + ...] = cin) is read by nothing.
- A and B are tied to 1'b0 in the source; the netlist step folds them into the mask, so the LE has no data inputs.

**What the flow needed:**
- The S port must be connected to a named wire. With `.S()` left open, `ynet.read` stops with KeyError 'S'.
- `(* keep *)` is on the instance; Yosys kept the elements with it.
- The netlist step sees ONE chain each time:
  - cp20: 22 elements, pass cells at 13 and 15.
  - cp40: 44 elements, at 13, 15, 29, 31.
  - UART: two chains of 21, at 13 and 15.
- The other mask form (inputs A = 0, B = 1) was not needed.

**Placement:** in every certified build the pass cells sit at LE13 and LE15 of the chain's LABs. They have mask F0F0, no data input and no reader of the sum, and every sum of the chain sits elsewhere.
- Caution for the flow's version: short chains do not always start at LE0. The UART at b0 has a 4-chain at LE8-LE11 of X6_Y8. Inserting pass bits at chain index 13/15 is only right when a chain starts at LE0, so the flow should use the placed offset or start long chains at LE0.

## Proofs (`proofs/`)

| Check | Method | Result |
|---|---|---|
| cp20 chain sums = x + y | chk20.v, SAT, cell model c10lp_alu_sim.v | proven |
| cp40 chain sums = x + y | chk40.v | proven |
| UART decrement chain = a - 1 (19 bits) | chk_dec.v | proven |
| negative controls: pass mask 16'h0000 (carry-out stuck at 0) | same three | all FAIL, as they must |
| cp20_comb / cp20_reg = add20_comb / add20_reg (whole designs) | miter, bounded 25 cycles + temporal induction | proven |
| cp40b_comb / cp40b_reg = ref40b_comb / ref40b_reg | miter, temporal induction | proven |
| negative control cp20 with mask 0000 vs add20_comb | miter, bounded 25 cycles | FAIL (counterexample), as it must |
| UART with the decrement chains vs the original | yosys sim 60,000 cycles, t_good / t_bad / t_rst (`uart/sim_*.txt`) | Q, rx_count, err identical to `../uart/sim/` |

**A mistake on the way:** my first miter runs read flattened Verilog without `proc`. That drops every register, so a wrong design (mask 0000) also "proved" equal. The negative control caught it, and every proof above was rerun with `proc`.

## Builds (`results.json`, `builds/*.summary.txt`)

| Design | LEs (registered) | Plain version | Pass-element version | Quartus |
|---|---|---|---|---|
| 20-bit adder, sums into LUTs | 73 / 75 (51) | add20_comb: round 9, 160 unroutable arcs, all from LE13 / LE15 | cp20_comb: **round 0** (seed 4), 0 arcs, 49 s; source check **proven** | identical |
| 20-bit adder, registered sums | 73 / 75 (71) | add20_reg: round 8, 95 arcs, all LE13 / LE15 | cp20_reg: **round 0** (seed 3), 0 arcs, 58 s; source check **proven** | identical |
| 40-bit adder, sums into LUTs (v2 wrapper) | 147 / 152 (101) | ref40b_comb: **fails** after 4 rounds, 56 arcs, all LE13 / LE15 | cp40b_comb: **round 0** (router2), 0 arcs, 279 s | identical |
| 40-bit adder, registered sums (v2) | 147 / 151 (141) | ref40b_reg: **fails**, 47 arcs, all LE13 / LE15 | cp40b_reg: **round 0** (router2), 0 arcs, 339 s | identical |
| UART, default regions (b0) | 220 / 232 (102) | uart_loop (../uart b0): fails, 23 arcs, 16 from LE13 / LE15 | uart_cp_b0: **round 1** (router2), 0 arcs, 317 s | identical |
| UART, box b7 (1,24,8,28) | 220 / 232 (102) | fails on n293 (LE15), 11 arcs, all LE13 / LE15 | uart_cp_b7: **fails**, but 0 arcs: see below | - |

**Source check:** "undecided: no proof in time (60 s a step); no difference in 100000 cycles of simulation" for cp40b and the UART, as for the original UART.

**40-bit v1** (`designs/cp40_*`, `ref40_*`): each operand is one 40-deep shift register, and each of the 20 parity registers reads a pin.
- Both versions spent 10 rounds widening the LAB sets of those 20 pin-fed LEs.
- After that the pass-element versions routed (round 10, 0 arcs) and the plain ones failed (39 and 30 arcs, all LE13 / LE15).
- But both pass-element builds were **refused**: the decompile proof did not close.
  - The name-paired proof leaves 5 points unproven (Q and parity bits), and so does cp20's, which the flow then proves with its output miter.
  - That miter stops at 40 steps, and v1's 40-deep shift registers need more. Yosys: "Reached maximum number of time steps", no counterexample. The base case of the paired proof holds.
- These refusals are the test wrapper's depth, not the pass bits. v2 splits each operand into two 20-deep shift chains and reads no pin in the parity; with that, both certify.

**UART b7:** no arc is unroutable now (before: 11, all from LE13 / LE15).
- All 20 router1 seeds stop at the 600-arc cap (congestion).
- All 4 router2 seeds route completely (0 overused wires) but fail nextpnr's own timing check at the 100 MHz target that npnr_io sets (54-92 MHz).
- No net is named and b7 is the only region, so the run ends.
- Not a carry problem. A lower `--freq` or a second region would decide it; I didn't change the flow.

**Router1 and the arc cap:** at 40 bits and in the UART, router1 hit the 600-arc cap (Tycho's setting) on every seed, without an unroutable arc; router2 then routed. At 20 bits router1 routed directly.

**LE counts:** the UART grows from 220 to 232 LEs: 4 pass cells, and 8 more from Yosys no longer folding the decrement into other logic (not analysed).

## Second causes (`second-causes/`)

### (a) The bottom-left corner and row Y20 above the hole

Exits Quartus used from the LE output buffers there, against interior LABs (all 161,911 corpus builds; certified = in the strict table at 4bb6da5):

| Area (LABs) | Kind | Distinct switches used | Certified | Share | Uses per LAB |
|---|---|---|---|---|---|
| corner X1-X3 Y1-Y4 (12) | R4 | 802 | 273 | 34% | 29,303 |
| | C4 | 741 | 448 | 60% | 16,066 |
| | local line | 319 | 276 | 87% | 3,327 |
| row Y20 X1-X12 (12) | R4 | 1,179 | 486 | 41% | 61,227 |
| | C4 | 1,093 | 472 | 43% | 29,696 |
| | local line | 599 | 334 | 56% | 17,686 |
| interior X4-X12 Y5-Y12 (72) | R4 | 6,706 | 3,912 | 58% | 12,662 |
| | C4 | 5,957 | 5,278 | 89% | 11,457 |
| | local line | 2,787 | 2,394 | 86% | 1,413 |

- **Unlike LE13 / LE15, evidence is not the problem here.** These LABs have 1.4-12 times more uses per LAB than the interior, yet a much smaller share of their exits is certified. So the tables leave them uncertified for some other reason, not a lack of data.
- **The 12 LEs named in the unroutable arcs there:** certified exits are few, against thousands of uses.
  - R4: 19% of the switches used are certified (0-1 per LE for 10 of 12; at most 4).
  - C4: 25% (1 per LE for 10 of 12).
  - Local lines: 42%.
  - Examples: X3Y20/LE4 has R4 6 used / 0 certified (4,425 uses); X2Y3/LE6 has R4 4 / 0 (1,280).
- Per-LE counts are in `area_exits.json` ("named source LEs").

### (b) b3, b6, b10: placement failures

**Where the pins are:** A at X1Y0, B and C at X3Y0 (IBUFs, bottom-left), Q at X6Y0.

**Can the pins reach the boxes? Yes.** In every box the netlist step found certified LABs inside the box for each pin-fed LE:

| Box | LABs in the box for le0 / le2 / le3 |
|---|---|
| b3 | 4 / 4 / 2 |
| b6 | 4 / 4 / 4 |
| b10 | 4 / 4 / 4 |

These are the same sizes as in the boxes that certified.

**Distance doesn't explain it either.** Nearest box LAB from pin B, in LAB steps:

| Box | Distance | Result |
|---|---|---|
| b10 | 12 | failed |
| b6 | 21 | failed |
| b3 | 57 | failed |
| b1 | 8 | certified |
| b8 | 24 | certified |
| b5 | 34 | certified |

**What fails** (reruns with the debug wrapper; the rounds are the same as in `../uart`):

| Box | nextpnr runs | Placement failed | Route failed |
|---|---|---|---|
| b3 | 49 | 45 | 4 |
| b6 | 73 | 71 | 2 |
| b10 | 25 | 16 | 9 |

- Placement fails on le0, le2 and le3. The flow's own comment calls this "tight pin-fed LAB sets under the LAB control rule".
- In each box a few seeds placed and failed routing, naming a net. The flow then runs a place-only diagnosis with seed 20, that run could not legalise a pin-fed LE, and npnr_io stopped ("the place-only run failed").
- So these builds end in the diagnosis step, not because the pins can't reach the box.

No bitstreams, no decoded bits: designs, counts, switch kinds and LE positions only.

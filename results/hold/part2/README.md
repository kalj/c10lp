# Hold part 2: how fast can each allowed write-enable route be? (Tycho / Kepler, 1 Jan 2027 ~15:35)

No bits, no RCFs. All timing is fast-corner (Fast 1200mV 0C) quartus_sta. ic = interconnect delay, register q -> porta_we_reg.

## 1a: registered write enables that are not one-R4 (registered_by_shape.txt)
- 500 registered branches in finished builds.
- **None of them is a direct LE -> LI -> control route.** All 303 direct WE routes in the builds are driven by a LUT or pin.
- Shapes: LE-C4-R4-LI 246, LE-C4-LI 153, LE-R4-C4-LI 66, LE-R4-R4-LI 28, others 7.
- Smallest ic among the 500: 0.321 (LE-C4-R4-LI at X13_Y10). The next smallest are about 0.42.

## 1b: every WE line at the six sites (line_tests.json, we_lines_result.txt)
- Lines are out/m9kram_strict.json at cf1989b, pins -> WE, without line 18 at X13: 53 lines.
- Candidates: every (source LE output, wire) pair into the line seen in any finished build. That gives 741 routes over 51 lines: 705 LE -> R4/C4 -> line, 36 direct LE -> line.
- Each route was forced by the direct test (hold-run method), from a register on K moved to the route's LE. Only the WE branch was fixed; the register's other fan-outs were left to Quartus. Then:
  - **kept:** honoured exactly, no 170086
  - **dropped:** 170086 on the WE
  - **illegal:** 170085/170090/170093, i.e. the hop doesn't connect
- Results: 628 kept, 43 dropped, 70 illegal. Every kept route was alone on its wires in Quartus's final routing.
- **All 36 direct LE -> line -> control routes from a register were dropped (170086)**, at every site and line.
- The other 7 dropped routes are one-R4 routes at X13, from X8/X9 into an R4 at X9 running to the block:
  - X13_Y10 line 22 (R4 X9Y10 I8, 2 routes)
  - X13_Y11 line 22 (R4 X9Y11 I9, 4 routes)
  - X13_Y11 line 25 (R4 X9Y11 I11, 1 route)
  - This is the same pattern as line 18.
- **Smallest kept ic per line: 0.258 to 0.322.** The smallest are:
  - X13_Y10:22: 0.258
  - X13_Y11:26: 0.260
  - X13_Y11:20: 0.267
  - X13_Y11:25: 0.273
  - All X25 lines: 0.285-0.301
- **Not measured (3 lines):**
  - X13_Y9 lines 29 and 76: no line -> control hop in any build.
  - X25_Y9 line 25: its only candidate is direct, and it was dropped.
- 0.284 ns X25 routes in the builds (rv820379, rv820289): alone on their wires, fan-out 1.

## 1c: register -> LUT -> write enable (we_reg_lut.txt)
- 957 designs with a LUT- or pin-driven WE: 610 register -> LUT -> WE hold paths.
- Smallest fast-corner slack: +0.407 ns (rv843272, ic 0.335 over two hops).
- 170086 never appears on a LUT-driven WE. Its only 2 occurrences in 99,569 fit reports are register-direct.

## Reading
- For a register on the block's clock driving the write enable:
  - No direct LE -> line route is allowed by Quartus.
  - One-R4 routes from X8/X9 into R4 X9 at X13 are dropped on lines 18, 22 and 25.
  - Everything kept has ic >= 0.258 ns.
- Dropped versus kept stays consistent with a margin of about 0.25 ns ic.

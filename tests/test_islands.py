#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#95 (2026-12-28): island LABs, derived from the strict table (nextpnr/islands.py).
  1. a synthetic graph: a LAB reached from the interior source block is not an island; a LAB whose lines are driven
     only from inside itself is; a LAB with one reached line of two is not (partly reachable stays usable);
  2. control: adding one certified PIP into the island's line makes it reachable (the set shrinks with coverage);
  3. the real table: no island inside the source block (46 today, 2026-12-28; the count may only fall with coverage)."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "nextpnr"))
os.environ.setdefault("C10LP_GOALD", "1")
import islands as I  # noqa: E402

ok = True
pips = {
    "LE_BUFFER_X15_Y15_N0_I0->R4_X15_Y15_N0_I1",               # source block
    "R4_X15_Y15_N0_I1->LOCAL_INTERCONNECT_X17_Y15_N0_I3",       # reached LAB
    "LE_BUFFER_X5_Y1_N0_I0->R4_X5_Y1_N0_I2",                    # island: its own LE only
    "R4_X5_Y1_N0_I2->LOCAL_INTERCONNECT_X5_Y1_N0_I4",
    "R4_X15_Y15_N0_I1->LOCAL_INTERCONNECT_X30_Y5_N0_I1",        # partly reachable: one of two lines
    "LE_BUFFER_X30_Y5_N0_I0->LOCAL_INTERCONNECT_X30_Y5_N0_I2",
}
isl = I.compute(pips)
if isl != {(5, 1)}:
    print("FAIL: synthetic islands", isl); ok = False
if I.compute(pips | {"R4_X15_Y15_N0_I1->LOCAL_INTERCONNECT_X5_Y1_N0_I4"}) != set():
    print("FAIL: a certified PIP into the island did not remove it"); ok = False

if I.reached(pips, (range(15, 16), range(15, 16))) != {(17, 15): 1, (5, 1): 0, (30, 5): 1}:
    print("FAIL: lines reached", I.reached(pips, (range(15, 16), range(15, 16)))); ok = False

if os.path.exists(I.table()):
    sets = [I.few(n) for n in (1, 15, 26)]                      # #115: LABs to leave empty
    if not sets[0] <= sets[1] <= sets[2] or not 0 < len(sets[2]) < 60 or any(15 < x < 50 and 3 < y < 26 for x, y in sets[2]):
        print("FAIL: LABs with few ways in", sorted(sets[2])); ok = False
    real = I.islands()
    if any(x in I.SOURCE[0] and y in I.SOURCE[1] for x, y in real):
        print("FAIL: an island inside the source block"); ok = False

print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

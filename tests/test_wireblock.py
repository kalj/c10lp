#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""mapping/wireblock.py: a good code passes, each planted fault is refused, and a broken reference stops it."""
import os
import sys

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("lib", "mapping")]
import wireblock as W  # noqa: E402

V, V2, V3 = "R4_X10_Y9_N0_I3", "R4_X10_Y9_N0_I4", "R4_X10_Y9_N0_I5"
REL = {("a", V): [(100, 50, 5), (101, 50, 5)], ("b", V): [(100, 51, 5), (103, 50, 5)],
       ("a", V2): [(104, 50, 5), (105, 51, 5)], ("b", V2): [(107, 50, 5), (105, 50, 5)]}
B, bad = W.Blocks(REL), 0


def check(what, ok):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", what)


check("a good code passes", B.check("n", V, [(102, 50, 5), (102, 51, 5)]) == (True, W.OWN))
check("a released switch passes against the others", B.check("a", V, REL["a", V]) == (True, W.OWN))
check("without a released input it says so", B.check("n", V3, [(108, 50, 5), (109, 50, 5)]) == (True, W.ALONE))
for what, v, c in (("one stray cell", V, [(102, 50, 5), (102, 90, 5)]), ("outside the block", V, [(110, 50, 5), (111, 50, 5)]),
                   ("another input's code", V, REL["a", V]), ("another wire's block", V3, [(104, 50, 5), (104, 51, 5)]), ("no code", V, [])):
    check(f"refused: {what}", not B.check("n", v, c)[0])
for what, extra in (("released inputs that don't fit one block", {("c", V): [(100, 90, 5), (101, 90, 5)]}),
                    ("two wires with one cell", {("a", V3): [(103, 50, 5), (104, 50, 5)], ("b", V3): [(104, 51, 5), (105, 50, 5)]})):
    try:
        W.Blocks({**REL, **extra})
        check(f"stops: {what}", False)
    except ValueError:
        check(f"stops: {what}", True)
sys.exit(bad > 0)

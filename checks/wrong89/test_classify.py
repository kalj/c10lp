#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Controls for classify.py (#89): synthetic table, records and branch list."""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import classify as K  # noqa: E402

fails = 0


def check(what, ok, got=""):
    global fails
    print(("ok: " if ok else "FAIL: ") + what + ("" if ok else f"  {got}"))
    fails += not ok


own = collections.defaultdict(list)
bits = {"a->b": [(1, 1, 1)], "b->c": [(2, 2, 2)], "x->y": [(3, 3, 3)], "b->d": [(2, 2, 2), (4, 4, 4)]}
cert = {"a->b": True, "b->c": False, "x->y": True, "b->d": False}
for p, bs in bits.items():
    for b in bs:
        own[b].append((p, cert[p]))
lut = {(9, 9, 1)}
line = ("core bits differing 7 | ours 1: [(47, 197, 4), (1, 1, 1), (2, 2, 2), (3, 3, 3), (9, 9, 1), (8, 8, 0)] "
        "| Quartus 1: [(1, 1, 1), (4, 4")
t, cs = K.cells_of(line)
check("a cut line: stated total, and only whole cells are read", t == 7 and len(cs) == 7 and cs[-1] == ("quartus", (1, 1, 1)), cs)
check("a line of another kind is no record", K.cells_of("timing: PASS") is None)
rec = [{"d1": {"standard": {"steps": ["timing: PASS", line]}}, "d2": {"standard": {"steps": ["x"]}}, "commit": "abc"}]
r = K.run(own, lut, rec)
f = r["families"]
check("without a branch list: mode bit 1, certified 3 (two sides), uncertified 1, LUT 1, other 1",
      (f["mode bit"], f["routing, certified owner"], f["routing, uncertified owners"], f["LUT mask"], f["other"]) == (1, 3, 1, 1, 1), dict(f))
check("designs: 2 read, 1 with wrong bits, 7 stated, 7 listed",
      (r["designs"], r["designs with wrong bits"], r["stated wrong bits"], r["cells listed"]) == (2, 1, 7, 7), r)
rer = K.rerouted_cells([{"design": "d1", "path": ["a", "b", "c"]}, {"design": "d9", "path": ["x", "y"]}], bits)
r = K.run(own, lut, rec, rer)
f = r["families"]
check("with it: our cells on d1's branch are rerouted; Quartus's (1,1,1) and x->y's cell are not",
      f["rerouted"] == 2 and f["routing, certified owner"] == 2 and f["routing, uncertified owners"] == 0, dict(f))
r2 = K.run(own, lut, rec, K.rerouted_cells([{"design": "d1", "path": ["q", "y"]}], bits))
check("a branch hop missing from the table excuses its destination's cells (q->y unknown, x->y's cell rerouted)",
      r2["families"]["rerouted"] == 1 and dict(r2["certified owners"]) == {"a->b": 1}, dict(r2["families"]))
check("... and another design's branch does not excuse a cell", r["certified owners"] == {"x->y": 1}, r["certified owners"])
check("a cell owned by uncertified PIPs only is not called certified", K.family((4, 4, 4), own, lut) == "routing, uncertified owners")
print("PASS" if not fails else f"{fails} FAILED")
sys.exit(bool(fails))

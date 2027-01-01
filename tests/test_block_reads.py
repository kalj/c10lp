#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""flow/ynet.py pack(): what only a memory block reads counts as read (#106): a carry chain's sum keeps its sum half, a LUT that also feeds a
register isn't hidden inside that register's LE, and a carry-out into a block stops."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "flow"))
import ynet  # noqa: E402

bad = 0


def check(what, ok):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", what)


lut = lambda out, a, **ar: dict(mask=0x66BB, inputs={"DATAA": a}, out=out, **({"arith": ar} if ar else {}))  # noqa: E731
luts = {"c0": lut("s0", "a0", cin=None, cout="k0", start=True), "c1": lut("s1", "a1", cin="k0", cout="k1", start=False), "l": lut("n", "a2")}
regs = {"r": dict(d="n", clk="K", q="rq")}
unused = lambda d: sorted(x["src"] for x in d.values() if (x.get("arith") or {}).get("sum_unused"))  # noqa: E731
packed = lambda d: next(x for x in d.values() if x["src"] == "l")["registered"]  # noqa: E731
d, _ = ynet.pack(luts, regs, carry=True, ports={})
check("without a block: both sums unread, the LUT in the register's LE", unused(d) == ["c0", "c1"] and packed(d))
d, _ = ynet.pack(luts, regs, carry=True, ports={}, blocks={"s1", "n"})
check("read by a block: that sum is kept, the LUT has an LE of its own", unused(d) == ["c0"] and not packed(d))
try:
    ynet.pack(luts, regs, carry=True, ports={}, blocks={"k1"})
    check("a carry-out into a block stops", False)
except SystemExit:
    check("a carry-out into a block stops", True)
sys.exit(bad > 0)

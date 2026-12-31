#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A register fed by a constant (rst <= 1, a reset synchronizer) gets a LUT of all ones or zeros that reads nothing: a LUT input tied to a
constant isn't measured and refuses the design.  Built 2026-12-31: two such designs certified and identical to Quartus's build."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow")]
import ynet  # noqa: E402

regs = {n: dict(d=d, q=f"q{n}", clk="K") for n, d in (("one", "1'b1"), ("zero", "1'b0"), ("pin", "nA"))}
design, _ = ynet.pack({}, regs)
got = {d["src"]: (d["mask"], d["inputs"]) for d in design.values()}
want = {"one": (0xFFFF, {}), "zero": (0x0000, {}), "pin": (0xAAAA, {"DATAA": "nA"})}
print(got)
print("PASS" if got == want else "FAIL")
sys.exit(0 if got == want else 1)

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Kepler on #88 (2026-12-27): the equivalence proof (flow/snetlist.py prove(), staged by depth: 2, 10, then the
miter) must stay unproven for a wrong netlist at every stage.  On the cnt_en example's decompiled netlist:
  - control: the netlist as decompiled is proven;
  - a combinational mutation: one LUT mask bit flipped;
  - a sequential mutation: one register's clock enable dropped (depth is about state, so this is the case the staging
    could weaken).
Each mutation must come out NOT proven by prove() as a whole (all stages tried)."""
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
os.chdir(HERE)
import snetlist  # noqa: E402

src = os.path.join(HERE, "out", "decoded_cnt_en.v")
if not (os.path.exists(src) and os.path.exists(os.path.join(HERE, "out", "cnt_en.json"))):
    print("SKIP: out/decoded_cnt_en.v / out/cnt_en.json not built (make examples, goal D, STRICT=1)")
    sys.exit(0)
s = open(src).read()
# flip a mask bit the LUT can actually read: an input tied to a constant (a carry LE's, e.g. {1'b1, q, 1'b1, co})
# makes half its indices unreachable, and flipping one of those is a truly equivalent change (2026-12-29: with carry
# chains on by default, bit 0 of cnt_en's first mask was unreachable and the "mutation" was rightly proven)
# ("readable" = consistent with the constant inputs; a bit can still be unobservable if two inputs carry the same
# signal: if this control ever passes a mutation as equivalent again, check that first. Kepler's nit, #74)
m = re.search(r"wire \[15:0\] (m_\w+) = 16'h([0-9a-f]{4});", s)
if not m:
    sys.exit("FAIL: no LUT mask found in the decompiled netlist (format changed?): the control can't run")
ix = re.search(re.escape(m[1]) + r"\[\{([^}]*)\}\]", s)
if not ix:
    sys.exit(f"FAIL: no index expression for {m[1]} (format changed?): the control can't run")
idx = ix[1].split(",")                                                     # MSB first: bit 3 .. bit 0
fixed = {3 - i: int(t.strip()[-1]) for i, t in enumerate(idx) if re.fullmatch(r"\s*1'b[01]\s*", t)}
bit = min((k for k in range(16) if all((k >> b) & 1 == v for b, v in fixed.items())), default=None)
if bit is None:
    sys.exit(f"FAIL: no readable bit in {m[1]} (inputs {idx}): the control can't run")
lut = s.replace(m[0], m[0].replace(m[2], f"{int(m[2], 16) ^ (1 << bit):04x}"), 1)
e = re.search(r"always @\(posedge K\) if \(([^)]+)\) (q_\w+) <=", s)
ena = s.replace(e[0], f"always @(posedge K) if (1'b1) {e[2]} <=", 1)
ok_all = True
with tempfile.TemporaryDirectory() as d:
    for name, text, want in (("control (as decompiled)", s, True), ("LUT mask bit flipped", lut, False),
                             (f"enable of {e[2]} dropped", ena, False)):
        p = os.path.join(d, "decoded.v")
        open(p, "w").write(text)
        ok, how, _ = snetlist.prove("cnt_en", p)
        good = ok == want
        ok_all &= good
        print(f"{name}: {'proven (' + how[-8:] + ')' if ok else 'not proven'} -> {'ok' if good else 'WRONG'}")
print("proof controls: " + ("PASS" if ok_all else "FAIL"))
sys.exit(0 if ok_all else 1)

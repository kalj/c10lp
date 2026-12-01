#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Board test of the multiplier design (examples/mul.v, M10: an embedded multiplier through our flow): D1..D4 = A..D are
registered, the operands x = {a, b, c, d, a^b, b^c, c^d, a^d}, y = {a&b, b&c, c&d, a&d, a|b, b|c, c|d, a^c} registered,
D5 = parity of product bits 0..3, registered twice (a few clocks of the 48 MHz iCLK, far below the bench's settling).

  multest.py [--gate-only]     (--gate-only: the offline checks, no board)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import hwtest  # noqa: E402

OUT = os.path.join(HERE, "out")
TOP = "mul"


def want(a, b, c, d):
    x = [a, b, c, d, a ^ b, b ^ c, c ^ d, a ^ d]
    y = [a & b, b & c, c & d, a & d, a | b, b | c, c | d, a ^ c]
    xv = sum(bit << (7 - i) for i, bit in enumerate(x))
    yv = sum(bit << (7 - i) for i, bit in enumerate(y))
    p = xv * yv
    return bin(p & 0xF).count("1") & 1


def main() -> int:
    import explain as E
    import gate
    import rcfforce as F
    import tpatch
    import xdev
    import ycheck
    tpl, _extra = ycheck.fresh_template(TOP)
    if not os.path.isdir(os.path.join(HERE, "templates", tpl)):
        raise SystemExit(f"STOP: no template {tpl}: run flow/ycheck.py out/{TOP}.json {TOP} --timing --fresh first")
    ref = F.Project(tpatch.job(tpl, [m for _, m in xdev.tpl_luts(tpl)]), E.ROOT).base_rbf
    fname = f"ypnr_{TOP}.rbf"
    ours = open(os.path.join(OUT, fname), "rb").read()
    cells = sorted(E.core_diff(ref, ours))
    errs = gate.check(ref, ours, [], extra_cells=cells)
    if errs:
        raise SystemExit(f"STOP: gate refuses {fname}: {errs}")
    print(f"{fname}: {len(cells)} core cells differ from Quartus's build of the same netlist, gate PASS")
    print("periphery bytes differing from Quartus's build:", sum(1 for i in range(32 + 255, 32 + 37 * 255) if ours[i] != ref[i]))
    if "--gate-only" in sys.argv:
        return 0
    bench = hwtest.Bench("/dev/ttyACM0")
    bench.cmd("I")

    def load(p):
        bench.cmd("I")
        rc, _ = hwtest.run(["openFPGALoader", "-c", "usb-blaster", p], False)
        if rc:
            raise SystemExit(f"STOP: load failed (exit {rc}) for {p}")

    def control():
        load(os.path.join(OUT, "lo_quartus_0000.rbf"))
        bench.cmd("A")
        if any(bench.read(ds)[0] == "h" for ds in hwtest.COMBOS4):
            raise SystemExit("STOP: all-zero control did not hold D5 low")
        bench.cmd("I")
        print("  control: D5 low, ok", flush=True)

    control()
    load(os.path.join(OUT, fname))
    bench.cmd("A")                     # drive D1..D4 (the bench keeps them tri-stated until "A")
    rows, bad = [], 0
    for ds in hwtest.COMBOS4:
        got = []
        for _ in range(3):
            d5, seen = bench.read(ds)
            if seen != "".join(map(str, ds)):
                bench.cmd("I")
                raise SystemExit(f"STOP: D1..D4 read back {seen}, driven {ds}")
            got.append(int(d5 == "h"))
        w = want(*ds)
        bad += any(g != w for g in got)
        rows.append(dict(inputs=list(ds), want=w, got=got))
        print(f"  A..D {''.join(map(str, ds))}: D5 {got} want {w}{'' if all(g == w for g in got) else '  MISMATCH'}")
    bench.cmd("I")
    ok = bad == 0
    print(f"  truth table: {16 - bad}/16 combinations right -> {'PASS' if ok else 'FAIL'}")
    control()
    lp = os.path.join(OUT, time.strftime("multest_%Y%m%d_%H%M%S.json"))
    json.dump(dict(rows=rows, pass_=ok), open(lp, "w"), indent=1)
    print(f"Log: {lp}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""F1 (#98) board test of a carry-chain accumulator: s <= s + {D, C, B, A} every 48 MHz cycle, D5 = the top bit, so D5
toggles at 48e6 * N / 2**W Hz for N = {D4, D3, D2, D1}.  Default design acc27 (27 bits, a chain over three LABs:
0.358 Hz x N).  N = 0 must give no edges; every other N its frequency within 2 %.  The low bits' carries are generated
(a and b both from the design), the high bits' passed along the chain, across two LAB boundaries.

Before loading: gate.py against Quartus's normal build of the same netlist and placement (ycheck --fresh's template)
with exactly the differing core cells declared (flow/ycheck.py has shown the file equal to Quartus's build with our
routing forced except the RCF-mode bit; timing positive at all corners).  Control: the all-zero design before and after.

  acctest.py [TOP] [--width W]        (default acc27, W 27)
"""
from __future__ import annotations

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import hwtest  # noqa: E402

OUT = os.path.join(HERE, "out")
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
TOP = ARGS[0] if ARGS else "acc27"
W = int(sys.argv[sys.argv.index("--width") + 1]) if "--width" in sys.argv else 27
NS = (0, 1, 2, 5, 10, 15)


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
    errs = gate.check(ref, ours, [], extra_cells=cells, header_ref=gate.xcheck_ref(ours, TOP))   # #70
    if errs:
        raise SystemExit(f"STOP: gate refuses {fname}: {errs}")
    print(f"{fname}: {len(cells)} core cells differ from Quartus's build of the same netlist, gate PASS", flush=True)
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

    def watch(ds, secs):
        bench.cmd("S " + "".join(map(str, ds)))
        ts, vs = [], []
        end = time.time() + secs
        while time.time() < end:
            r = bench.cmd("R")
            if r.split("=")[2] != "".join(map(str, ds)):
                bench.cmd("I")
                raise SystemExit(f"STOP: D1..D4 read back {r}")
            ts.append(time.time())
            vs.append(r[3] == "1")
        edges = [ts[i] for i in range(1, len(vs)) if vs[i] != vs[i - 1]]
        hz = 0.0
        if len(edges) >= 3:
            n = len(edges)
            mx, my = (n - 1) / 2, sum(edges) / n
            hz = 1 / (2 * sum((i - mx) * (e - my) for i, e in enumerate(edges)) / sum((i - mx) ** 2 for i in range(n)))
        return hz, len(edges)

    control()
    load(os.path.join(OUT, fname))
    bench.cmd("A")
    res, ok = {}, True
    for n in NS:
        ds = (n & 1, n >> 1 & 1, n >> 2 & 1, n >> 3 & 1)              # D1..D4 = A..D
        want = 48e6 * n / 2 ** W
        secs = 6 if n == 0 else max(8.0, 6 / want)
        hz, ne = watch(ds, secs)
        good = ne == 0 if n == 0 else abs(hz - want) / want < 0.02
        ok &= good
        res[n] = dict(hz=hz, edges=ne, want=want, ok=good)
        print(f"  N = {n:2d}: {hz:.4f} Hz ({ne} edges), predicted {want:.4f} Hz -> {'ok' if good else 'WRONG'}", flush=True)
    bench.cmd("I")
    control()
    print(f"{TOP}: {'PASS' if ok else 'FAIL'}")
    lp = os.path.join(OUT, time.strftime(f"{TOP}test_%Y%m%d_%H%M%S.json"))
    json.dump(dict(top=TOP, width=W, results=res, pass_=ok), open(lp, "w"), indent=1)
    print(f"Log: {lp}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

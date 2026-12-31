#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Board test of the enable counter (examples/cnt_en.v, make npnr-cnt-en): D5 = bit 23 of a counter on the 48 MHz
iCLK that counts while D1 (A) is high.  Predicted: D1 = 1 -> D5 toggles at 48e6 / 2**24 = 2.861 Hz; D1 = 0 -> D5
holds its value.  --clr: the async-clear counter (examples/cnt_clr.v, make npnr-cnt-clr) instead: D1 = 0 clears it, so
D5 must read low throughout.  --sclr: the sync-clear counter (examples/cnt_sclr.v): the clear is active high, so
D1 = 1 holds D5 low and D1 = 0 counts.

Before loading: gate.py against Quartus's normal build of the same netlist and placement (ycheck --fresh's template)
with exactly the differing core cells declared (flow/ycheck.py has shown the file equal to Quartus's build with our
routing forced except the RCF-mode bit).  Control: the all-zero design before and after (D5 must read low).

  cntentest.py [--clr | --sclr] [--gate-only]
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
TOP = "cnt_clr" if "--clr" in sys.argv else "cnt_sclr" if "--sclr" in sys.argv else "cnt_en"
WANT = 48e6 / 2 ** 24


def main() -> int:
    import explain as E
    import gate
    import rcfforce as F
    import tpatch
    import xdev
    import ycheck
    fname = f"ypnr_{TOP}.rbf"
    if "--c6" in sys.argv:
        # goal C, C6: a strict-certified file never compared to Quartus (lib/hwtest.c6_check)
        errs = hwtest.c6_check(TOP)
        if errs:
            raise SystemExit(f"STOP: C6 checks refuse {fname}: {errs}")
        print(f"{fname}: C6 checks PASS (strict certificate, fully decoded, proven equivalent, periphery as the "
              f"cross-checked build); no comparison with Quartus")
    else:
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
        print(f"{fname}: {len(cells)} core cells differ from Quartus's build of the same netlist, gate PASS")
    if "--gate-only" in sys.argv:                        # the offline checks, no board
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
    run, stop = ((0, 0, 0, 0), (1, 0, 0, 0)) if TOP == "cnt_sclr" else ((1, 0, 0, 0), (0, 0, 0, 0))
    on_hz, on_e = watch(run, 10)
    off_hz, off_e = watch(stop, 5)
    low = all(bench.read(stop)[0] == "l" for _ in range(20)) if TOP in ("cnt_clr", "cnt_sclr") else True
    on2_hz, on2_e = watch(run, 5)
    bench.cmd("I")
    ok = abs(on_hz - WANT) / WANT < 0.02 and off_e == 0 and on2_e >= 3 and low
    print(f"  running: {on_hz:.4f} Hz ({on_e} edges); stopped: {off_e} edges; running again: {on2_e} edges; held low: {low}; predicted "
          f"{WANT:.4f} Hz / 0 edges -> {'PASS' if ok else 'FAIL'}")
    control()
    lp = os.path.join(OUT, time.strftime(f"{TOP}test_%Y%m%d_%H%M%S.json"))
    json.dump(dict(on_hz=on_hz, on_edges=on_e, off_edges=off_e, on2_edges=on2_e, pass_=ok), open(lp, "w"))
    print(f"Log: {lp}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

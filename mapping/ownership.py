#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#69 Part B prototype (2026-12-21): die-wide cell ownership.  For a sample of corpus builds, every set cell is assigned
to the first owner that explains it: the baseline (set in >= 95% of the sampled builds: template periphery), LUT
contents, routing codes (the switch model's cells for every hop the build routes), the LE configuration band
(switchmodel.LE_BAND: frames -12..+9 of each LE, its rows).  What is left is unowned: the classes still to model
(LUT-input selects, LAB control muxes, I/O, clocks), and any cell a code lacks.  A prototype: owners are coarse
(the LE band is a box, not the LE's actual configuration cells).

  ownership.py [--builds N] [--seed S]   -> the share of set cells per owner and where the unowned ones sit
"""
from __future__ import annotations

import collections
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]


def main() -> int:
    import basegen as B
    import classsolve as CS
    import corpuscheck as C
    import lutpos
    import switchmodel as S
    a = sys.argv[1:]
    nb = int(a[a.index("--builds") + 1]) if "--builds" in a else 80
    rnd = random.Random(int(a[a.index("--seed") + 1]) if "--seed" in a else 3)
    ix = CS.load_index()
    R = CS.ROW
    m = S.Model()
    lut = set(C.lut_cells().tolist())
    leband = set()
    for (x, y), _f, _l in B.labs():
        for n in range(0, 32, 2):
            try:
                fb, lo, pl = lutpos.le_base(lutpos._predict_phys(x, y, n))
            except Exception:                            # noqa: BLE001
                continue
            rb = lo + lutpos.PLANE_START[pl]
            for f in range(fb - 12, fb + 10):
                for r in range(rb - 2, rb + 4):
                    leband.add(f * R + r)
    smp = rnd.sample(range(len(ix["cells"])), min(len(ix["cells"]), max(200, nb)))
    cnt = collections.Counter(c for b in smp for c in set(ix["cells"][b].tolist()))
    base = {c for c, k in cnt.items() if k >= 0.95 * len(smp)}
    tot, fr_un, mc = collections.Counter(), collections.Counter(), {}
    # Kepler on #71 (2026-12-22): an uncertified hop's model cells are unverified (r3-253 found two long hops whose model
    # cells cover other muxes' cells), so letting them own cells makes 'unowned' a lower bound.  Split routing into
    # certified hops' model cells and the rest: unowned without the rest is the upper bound.
    import certify as CF
    st, cert = CF.Strict(m), {}
    for b in smp[:nb]:
        cells = set(ix["cells"][b].tolist())
        tot["set"] += len(cells)
        routing, unrouting = set(), set()
        for h in ix["hops"][b]:
            if h not in mc:
                try:
                    mc[h] = {f * R + i + lutpos.PLANE_START[p] for f, i, p in (m.bits(h[0], h[1]) or ())}
                except Exception:                        # noqa: BLE001
                    mc[h] = set()
                try:
                    cert[h] = not st.status(h[0], h[1]).startswith("not")
                except Exception:                        # noqa: BLE001
                    cert[h] = False
            (routing if cert[h] else unrouting).update(mc[h])
        for name, own in (("baseline", base), ("LUT", lut), ("routing (certified hops' model cells)", routing),
                          ("LE band", leband), ("routing (uncertified hops' model cells only)", unrouting)):
            k = cells & own
            tot[name] += len(k)
            cells -= k
        tot["unowned"] += len(cells)                 # after every owner: the lower bound
        for c in cells:
            fr_un[c // R // 35] += 1
    print({k: f"{v} ({100 * v / tot['set']:.1f}%)" for k, v in tot.items()})
    up = tot["unowned"] + tot["routing (uncertified hops' model cells only)"]
    print(f"unowned per build: {tot['unowned'] / nb:.1f} (lower bound, uncertified model cells counted as owners); "
          f"{up / nb:.1f} (upper bound, certified hops' cells only); by 35-frame column band: {fr_un.most_common(10)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

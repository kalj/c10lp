#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#60: the static mux check.  The three real 'code lacks a far cell' cases (rd98511, rd106027, LE_BUFFER_X30_Y11_I1 ->
R4_X26_Y11_I20) share one shape: the target wire's other inputs all use 2-cell codes inside one small block (one group
cell + one member cell, frames within 3, rows within 1), and the faulty input's code is 1 cell or lies outside that
block (rd98511: (273, 677) against siblings at (280-283, 954-955)).  Per target v with >= 3 inputs: the mux block is
the frame / row span of the cells most siblings use; an input is flagged when its code has fewer cells than the
siblings' usual count or has a cell outside the block.  No builds needed: a screen; flagged certified switches are held
and measured.

  muxcheck.py   -> out/muxcheck.json (flagged switches with their status) and a summary
"""
from __future__ import annotations

import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    import classsolve as CS
    import lutpos as LP
    import rcffuzz
    import switchmodel as S
    m = S.Model()
    P = rcffuzz.Planner()
    ins = collections.defaultdict(set)
    for a, outs in P.g.items():
        for b, _c in outs:
            ins[b].add(a)
    for hs in CS.load_index()["hops"]:
        for a, b in hs:
            ins[b].add(a)
    # the long-wire hops Quartus has routed (#60 point 18: without them an R24 / C16 input, rd106027's, was never compared
    # with its siblings)
    pl = os.path.join(OUT, "longhops_seen.json")
    if os.path.exists(pl):
        for h in json.load(open(pl)):
            a, b = h.split("->")
            ins[b].add(a)
    st = None
    if os.environ.get("C10LP_GOALD") and os.path.exists(os.path.join(OUT, "mux_outliers.json")):
        import certify
        st = certify.Strict(m)
    flagged, nmux = {}, 0
    for v, us in ins.items():
        if len(us) < 3 or v.startswith(("LOCAL_INTERCONNECT", "LE_", "IO")):
            continue
        code = {}
        for u in us:
            try:
                code[u] = {(f, i + LP.PLANE_START[p]) for f, i, p in (m.bits(u, v) or [])}
            except Exception:                            # noqa: BLE001
                continue
        code = {u: c for u, c in code.items() if c}
        if len(code) < 3:
            continue
        nmux += 1
        size = collections.Counter(len(c) for c in code.values()).most_common(1)[0][0]
        cnt = collections.Counter(c for cs in code.values() for c in cs)
        core = [c for c, k in cnt.items() if k >= 2]
        if not core:
            continue
        f0, f1 = min(c[0] for c in core), max(c[0] for c in core)
        r0, r1 = min(c[1] for c in core), max(c[1] for c in core)
        for u, cs in code.items():
            out = [c for c in cs if not (f0 - 1 <= c[0] <= f1 + 1 and r0 - 1 <= c[1] <= r1 + 1)]
            # #60 point 18: all three real far-cell failures share no cell with any sibling input (their siblings share
            # group cells); recorded for every input, flagged or not
            others = set().union(*[c for w, c in code.items() if w != u])
            lonely = size >= 2 and not (cs & others)
            if len(cs) < size or out or lonely:
                h = f"{u}->{v}"
                flagged[h] = {"cells": sorted(cs), "outside block": sorted(out), "siblings' size": size,
                              "block": [f0, f1, r0, r1], "status": st.status(u, v) if st else None, "lonely": lonely}
    cert = {h for h, e in flagged.items() if e["status"] and not e["status"].startswith("not")}
    # the certification rule (Karl, 2026-12-17): a code with a cell more than 3 rows outside its mux block is refused
    # in goal D (flow/certify.py), whatever its source; the smaller offsets need a better block estimate first
    gross = {}
    for h, e in flagged.items():
        f0, f1, r0, r1 = e["block"]
        dr = max([max(r0 - c[1], c[1] - r1, 0) for c in e["outside block"]] or [0])
        df = max([max(f0 - c[0], c[0] - f1, 0) for c in e["outside block"]] or [0])
        e["rows outside"], e["frames outside"] = dr, df
        # #60 point 18: also a code sharing no cell with any sibling and > 3 frames outside the block (X30_Y11's shape;
        # the 'short' shape of rd106027 isn't separable statically: 2,907 certified, 340 used in identical designs)
        # (#60 point 21, Kepler: the rows criterion doesn't describe long-wire muxes, whose second cell sits 13 or 24 rows
        # away by design: on R24 / C16 targets it refused 36 switches proven end to end; exempt, 0 then)
        if (dr > 3 and not h.split("->")[1].startswith(("R24", "C16"))) or (e.get("lonely") and df > 3):
            gross[h] = {"cells": e["cells"], "block": e["block"], "rows outside": dr, "frames outside": df,
                        "lonely": bool(e.get("lonely"))}
    json.dump({"_rule": "#60: codes with a cell > 3 rows outside their target mux's block, or sharing no cell with any sibling "
                        "and > 3 frames outside it (mapping/muxcheck.py); refused "
                        "in goal D by flow/certify.py", "outliers": gross},
              open(os.path.join(OUT, "mux_outliers.json"), "w"), indent=0, sort_keys=True)
    ctl = ["R4_X5_Y14_N0_I28->C4_X6_Y10_N0_I20", "LE_BUFFER_X30_Y11_N0_I1->R4_X26_Y11_N0_I20",
           "R24_X5_Y22_N0_I0->C4_X28_Y23_N0_I9"]
    json.dump({"_controls": {h: h in flagged for h in ctl}, "_muxes": nmux, "_certified flagged": sorted(cert),
               "flagged": flagged}, open(os.path.join(OUT, "muxcheck.json"), "w"), indent=0, sort_keys=True)
    print(f"{nmux} muxes; flagged {len(flagged)} inputs, {len(cert)} certified; gross outliers {len(gross)} "
          f"-> out/mux_outliers.json; controls {[h in flagged for h in ctl]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#65 step 1 (Kepler's Quartus-side test, #63): do I/O blocks drive the wires D1 counts as not yet supported (out/d1_unsupported.json)?

out/d1_unsupported.json lists switches whose source wire no switch of the model drives and no corpus build ever drove;
most are at the die edges, next to the I/O columns and rows.  The corpus used only the Vidor's test pins (two pad
positions at the bottom-left), so it says little about the edges.  Here: unforced Quartus builds of padmap.py's iopin
design (input A on a package pin, one LUT) with the LUT placed right next to the pin's pad and a few LABs inward, for
every mapped pin (out/padmap.json, 138 pins on all four sides).  Quartus routes freely; the timing report's route says
which wires the I/O block drives.  These builds are only compiled, never loaded on the board.

  edgeio.py [--jobs N] [--depth 0,1,3] [--along 0] [--out F]  -> out/edgeio.json {"builds": {job: [locs of the A path]},
                                          "driven": {wire: [jobs]}, "unreachable driven": {wire: [jobs]}}
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def inward(x: int, y: int, d: int, labs: set, s: int = 0):
    """The LAB d steps inward from the pad at (x, y) (the nearest LAB when d = 0), shifted s steps along the edge,
    or None."""
    if x == 0:
        c = (1 + d, y + s)
    elif x >= 41:
        c = (40 - d, y + s)
    elif y == 0:
        c = (x + s, 1 + d)
    else:
        c = (x + s, 28 - d)
    return c if c in labs else None


def one(pin: str, loc: tuple):
    import routes
    import xdev
    job = xdev.Job("c10_016", f"iopin:{pin}:0", loc)
    try:
        r = routes.route(job, inputs="A")
    except SystemExit as e:
        return pin, loc, None, str(e)[:160]
    return pin, loc, [x[0] for x in (r or {}).get("paths", {}).get("A", [])], None


def main() -> int:
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 8
    depth = [int(d) for d in (a[a.index("--depth") + 1] if "--depth" in a else "0,1,3").split(",")]
    # --along -2,-1,1,2: also shift the LUT along the edge (r3-201 sampled each I/O block's mux with 1-3 wires only)
    along = [int(d) for d in (a[a.index("--along") + 1] if "--along" in a else "0").split(",")]
    import basegen as B
    labs = {(x, y) for (x, y), _f0, _l0 in B.labs()}
    pads = json.load(open(os.path.join(OUT, "padmap.json")))
    todo = sorted({(pin, c + (0,)) for pin, (x, y, _n) in pads.items() for d in depth for s_ in along
                   for c in [inward(x, y, d, labs, s_)] if c})
    unr = {h.split("->")[0] for h in json.load(open(os.path.join(OUT, "d1_unsupported.json")))["switches"]}
    builds, driven, errors = {}, {}, {}
    with cf.ProcessPoolExecutor(jobs) as ex:
        for pin, loc, locs, err in ex.map(one, *zip(*todo)):
            name = f"{pin}@X{loc[0]}Y{loc[1]}"
            if err or not locs:
                errors[name] = err or "no route for A"
                continue
            builds[name] = locs
            if len(builds) % 50 == 0:                    # saved as it goes (2026-12-19): a stopped run keeps its routes
                json.dump({"builds": builds, "errors": errors, "partial": True}, open(os.path.join(OUT, (a[a.index("--out") + 1]
                          if "--out" in a else "edgeio.json") + ".partial"), "w"))
            for i, w in enumerate(locs):
                if w.startswith("IO_DATAIN") and i + 1 < len(locs):
                    driven.setdefault(locs[i + 1], []).append(name)
    hit = {w: js for w, js in driven.items() if w in unr}
    seen_unr = sorted(w for b in builds.values() for w in b if w in unr)
    json.dump({"builds": builds, "errors": errors, "driven": driven, "unreachable driven": hit,
               "unreachable on a route": sorted(set(seen_unr))}, open(os.path.join(OUT, a[a.index("--out") + 1] if "--out" in a else "edgeio.json"), "w"), indent=0)
    kinds = {}
    for w in driven:
        kinds[w.split("_X")[0]] = kinds.get(w.split("_X")[0], 0) + 1
    print(f"{len(todo)} builds planned, {len(builds)} routed, {len(errors)} failed; wires an I/O block drives first: "
          f"{len(driven)} {kinds}; of them on the unreachable list: {len(hit)}; unreachable wires anywhere on a route: "
          f"{len(set(seen_unr))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

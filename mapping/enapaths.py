#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal C (C2): pin routes onto LAB control lines, composed from the pin path library and strictly accepted taps.

A register enable (or clear) from an input pin enters a LAB through a LAB line that feeds the LAB control mux; the
pin path library (mapping/iopaths.py: whole corpus routes, pin -> LAB line) reached such a line for pin B in one LAB
of the measured area (2026-12-10).  This adds, for every library route whose hops are all strictly accepted, a route
that leaves it at one of its R4 / C4 wires through a strictly accepted tap onto a control-feeding line (slot 2: enable
/ sync clear; slot 0: async clear) of any LAB.  Every hop of an added route is a hop certify.Strict accepts, so a
design using it is certified (or refused) exactly as before; only the choice of LABs grows.

The added keys are listed under "_composed" in out/iopaths.json (rerunning first removes the previous ones), so the
library's corpus routes stay as they were.
  enapaths.py [--dry]
"""
from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("mapping", "lib", "flow", "nextpnr")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    import strictgap as SG
    path = os.path.join(OUT, "iopaths.json")
    lib = json.load(open(path))
    inp = lib["input"]
    for k in lib.get("_composed", []):                   # rerun: start from the corpus routes
        inp.pop(k, None)
    ctl = json.load(open(os.path.join(OUT, "ctlmux.json")))
    ctl_lines = {int(k.split("|")[0]) for k, v in ctl.items() if not k.startswith("_") and k[-2:] in ("|0", "|2")
                 and 1 <= len(v) <= 2 and k not in ctl["_mirrored"]}       # as c10lp_netlist.py's CTL_LINES
    g = SG.graph({(x, y) for x in range(0, 34) for y in range(0, 27)})
    ok = lambda a, b: not (SG.S.parse(a) and SG.S.parse(b)) or a.startswith(("IOPAD", "IOIBUF")) \
        or not SG.st.status(a, b).startswith("not")
    added = {}
    for k, p in sorted(inp.items()):
        pin = k.split("|")[0]
        nodes = [pin] + p
        if not all(ok(a, b) for a, b in zip(nodes, nodes[1:])):
            continue
        for i, w in enumerate(p):
            pw = SG.S.parse(w)
            if not pw or pw[0] not in ("R4", "C4"):
                continue
            for v, cost in g.get(w, ()):
                pv = SG.S.parse(v)
                if cost or pv[0] != "LOCAL_INTERCONNECT" or pv[3] not in ctl_lines:
                    continue
                key = f"{pin}|{v}"
                if key in inp:
                    continue
                route = p[:i + 1] + [v]
                if key not in added or len(route) < len(added[key]):    # the shortest
                    added[key] = route
    per_pin = {}
    for k in added:
        per_pin[k.split("|")[0]] = per_pin.get(k.split("|")[0], 0) + 1
    print(f"composed control-line routes: {len(added)} {per_pin}")
    if "--dry" in sys.argv:
        return 0
    inp.update(added)
    lib["_composed"] = sorted(added)
    tmp = path + ".tmp"
    json.dump(lib, open(tmp, "w"), indent=0)
    os.replace(tmp, path)
    return 0


if __name__ == "__main__":
    sys.exit(main())

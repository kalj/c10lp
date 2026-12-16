#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #45: whose are the held output-path hops' extra cells?  For each hop the direct table holds (a cell outside its
code set in every forced build with it and clear without), and each other hop X on its library path: in the corpus
index's builds (Quartus corpus + fuzz), how often the cell is set in builds that route X but not the held hop, and in
builds that route the held hop.  A cell set in (nearly) every build with X and no held hop is X's: the held hop's code
lacks nothing there.  Only hops between LE buffers, R4, C4 and LAB lines are in the index (R24 / C16 hops are not).

  outattr.py   (reads out/measured_goald_direct_report.json, docs/goal_d/outforce122.json, the corpus index)
               -> out/outattr.json and a line per cell
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    import numpy as np
    import classsolve as CS
    rep = json.load(open(os.path.join(OUT, "measured_goald_direct_report.json")))
    r = json.load(open(os.path.join(HERE, "docs", "goal_d", "outforce122.json")))
    ix = CS.load_index()
    hops = ix["hops"]
    held = {h: v for h, v in rep.items() if isinstance(v, dict) and v.get("verdict", "").startswith("held")}
    want = set()
    for h in held:
        p = r[h]["path"]
        want |= {(a, b) for a, b in zip(p, p[1:])}
    builds_of = {w: [] for w in want}
    for b, hs in enumerate(hops):
        for w in want.intersection(hs):
            builds_of[w].append(b)
    has = lambda b, cell: (lambda c, t: (lambda i: i < len(c) and c[i] == t)(np.searchsorted(c, t)))(ix["cells"][b], cell[0] * CS.ROW + cell[1])
    out = {}
    for h, v in held.items():
        p = r[h]["path"]
        hh = tuple(h.split("->"))
        own = set(builds_of.get(hh, []))
        for c in v["cells outside the code set with, clear without"]:
            cell = (c[0], c[1])
            row = {"with the hop (corpus)": [int(sum(has(b, cell) for b in own)), len(own)], "neighbours": {}}
            for x in zip(p, p[1:]):
                if x == hh:
                    continue
                bs = [b for b in builds_of.get(x, []) if b not in own]
                if bs:
                    row["neighbours"]["->".join(x)] = [int(sum(has(b, cell) for b in bs)), len(bs)]
            out[f"{h} {cell}"] = row
            print(f"{h} {cell}: {row}", flush=True)
    json.dump(out, open(os.path.join(OUT, "outattr.json"), "w"), indent=1, sort_keys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

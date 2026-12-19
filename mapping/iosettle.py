#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#65: settle the not-yet-supported switches (out/d1_unsupported.json) from every I/O enumeration run (iomux.py).

Per source wire u of a listed switch:
  - driven:  some I/O block's input (IO_DATAIN) was honoured onto u   -> the switches return to D1's denominator;
  - refused: tried from one or more bonded I/O slots, every one refused at (or one line before) the I/O block -> wire
             hop, never honoured                                      -> "not drivable on this package" (with the slots);
  - untested: no probe reached u (no continuation in the model, or not a candidate);
  - the hole: u starts next to the LAB grid's hole (the configuration logic; #65), kept apart.
The negative controls of every run are counted too (all must be refused).

  iosettle.py FILE...     (iomux outputs in out/)  -> out/iosettle.json and counts on stdout
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
REFUSED = ("the I/O block -> wire hop", "before the wire")


def main() -> int:
    recs = []
    for f in sys.argv[1:]:
        recs += list(json.load(open(os.path.join(OUT, f))).values())
    ctl = [r for r in recs if r.get("control") and "error" not in r]
    real = [r for r in recs if not r.get("control")]
    driven = {r["wire"] for r in real if r.get("honoured")}
    slots = collections.defaultdict(set)
    for r in real:
        if not r.get("honoured") and r.get("refused at") in REFUSED:
            slots[r["wire"]].add(r["io"])
    u = json.load(open(os.path.join(OUT, "d1_unsupported.json")))["switches"]
    out = {"driven": [], "refused": {}, "untested": [], "hole": []}
    c = collections.Counter()
    for h in u:
        w = h.split("->")[0]
        m = re.search(r"_X(\d+)_Y(\d+)", w)
        x, y = int(m[1]), int(m[2])
        if 1 <= x <= 10 and 13 <= y <= 21:
            out["hole"].append(h); c["the hole"] += 1
        elif w in driven:
            out["driven"].append(h); c["driven: back to D1"] += 1
        elif w in slots:
            n = len(slots[w])
            out["refused"][h] = n; c[f"refused, {min(n, 3)}{'+' if n >= 3 else ''} slot(s)"] += 1
        else:
            out["untested"].append(h); c["untested"] += 1
    json.dump(out, open(os.path.join(OUT, "iosettle.json"), "w"), indent=0)
    print(f"{len(recs)} records; negative controls: {len(ctl)} run, {sum(1 for r in ctl if r.get('honoured'))} honoured "
          f"(must be 0)")
    for k, n in sorted(c.items()):
        print(f"  {n:6} switches: {k}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#60 (Kepler's point 14): the far-end check.  Every known missing code cell (rd98511, rd99532 / rd106027, the 9
confirmed by r3-148 / r3-149, #58's two) sits at the other end of a long wire the switch drives or is driven by:
C4 2-4 LAB rows away, R4 3-4 columns away.  So: for each corpus build, its residue (mapping/residue.py --decoder,
docs/goal_d/residue_builds_r1.json.gz) restricted to cells within the span of a routed long wire; per switch on such a
wire, the cells in that restricted residue in every one of its builds (>= --min) are flagged.

Acceptance (Kepler): the controls must come out, the hops r3-148 refuted must not.

  farend.py [--min N] [--span N]   -> out/farend.json and the control / refuted counts
"""
from __future__ import annotations

import collections
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
LONG = ("C4", "R4", "C16", "R24")
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N\d+_I\d+$")


def main() -> int:
    import basegen as B
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    mn, span = int(opt("--min", "2")), int(opt("--span", "5"))
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    fx = {}
    for (x, y), (f0, l0) in anc.items():
        fx.setdefault(x, f0)
    ly = {}
    for (x, y), (f0, l0) in anc.items():
        ly.setdefault(y, l0)

    def lab_of(f, r):
        """The (x, y) whose frame block / row band holds cell (f, r) (nearest anchor)."""
        bx = min(fx, key=lambda x: abs(f - fx[x] - 0) if f >= fx[x] - 20 else 10 ** 9)
        by = min(ly, key=lambda y: abs(r - ly[y]))
        return bx, by

    rb = json.load(gzip.open(os.path.join(HERE, "docs", "goal_d", "residue_builds_r1.json.gz")))
    dirs = [os.path.expanduser("~/.cache/c10lp-corpus"), os.path.join(OUT, "fuzz_corpus")]
    lcache = {}
    per = collections.defaultdict(list)                  # switch -> [far-end residue set per build]
    for name, cells in rb.items():
        r = None
        for d in dirs:
            p = os.path.join(d, name)
            if os.path.exists(p):
                r = json.load(open(p))
                break
        if r is None:
            continue
        hops = set()
        for path in r.get("paths", {}).values():
            ns = [x[0] for x in path if isinstance(x, list) and x and isinstance(x[0], str)]
            hops |= set(zip(ns, ns[1:]))
        labs_c = {}
        for f, row in cells:
            k = (f, row)
            if k not in lcache:
                lcache[k] = lab_of(f, row)
            labs_c[k] = lcache[k]
        for u, v in hops:
            near = set()
            for w in (u, v):
                m = NODE.match(w)
                if not m or m[1] not in LONG:
                    continue
                x, y = int(m[2]), int(m[3])
                if m[1] in ("C4", "C16"):
                    near |= {(x + dx, y + dy) for dy in range(-span, span + 1) for dx in (-1, 0, 1)}
                else:
                    near |= {(x + dx, y + dy) for dx in range(-span, span + 1) for dy in (-1, 0, 1)}
            if near:
                per[f"{u}->{v}"].append(frozenset(k for k, l in labs_c.items() if l in near))
    flagged = {}
    for h, sets in per.items():
        if len(sets) >= mn:
            common = frozenset.intersection(*sets)
            if common:
                flagged[h] = {"builds": len(sets), "cells": sorted(list(c) for c in common)}
    # acceptance
    ctl = {"R4_X5_Y14_N0_I28->C4_X6_Y10_N0_I20": (282, 955), "R24_X5_Y22_N0_I0->C4_X28_Y23_N0_I9": (1560, 1511),
           "LE_BUFFER_X6_Y3_N0_I30->C4_X5_Y0_N0_I46": (246, 169), "LE_BUFFER_X7_Y2_N0_I30->C4_X6_Y0_N0_I40": (281, 103)}
    for f in ("tiersample148_assoc.json", "tiersample149_remeasure.json"):
        p = os.path.join(OUT, f)
        if os.path.exists(p):
            for h, e in json.load(open(p)).items():
                if isinstance(e, dict) and str(e.get("far verdict", "")).startswith("far cell set in every"):
                    fb = [set(map(tuple, x)) for x in e["far set (builds)"]]
                    for c in set.intersection(*fb):
                        ctl[h] = c
    found = {h: (h in flagged and list(c) in flagged[h]["cells"]) if h in per else None for h, c in ctl.items()}
    refuted = set()
    p = os.path.join(OUT, "tiersample148_assoc.json")
    if os.path.exists(p):
        refuted = {h for h, e in json.load(open(p)).items() if isinstance(e, dict)
                   and str(e.get("far verdict", "")).startswith(("far cells not with", "far cell set with the hop and in a control"))}
    ref_flagged = sorted(refuted & set(flagged))
    json.dump({"_controls": found, "_refuted flagged": ref_flagged, "flagged": flagged},
              open(os.path.join(OUT, "farend.json"), "w"), indent=0, sort_keys=True)
    print(f"{len(per)} switches on long wires seen; flagged {len(flagged)}")
    print(f"controls found: {sum(1 for v in found.values() if v)} of {sum(1 for v in found.values() if v is not None)} "
          f"with builds ({len(found)} in all): {found}")
    print(f"refuted hops (r3-148) flagged: {len(ref_flagged)} of {len(refuted)} -> out/farend.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

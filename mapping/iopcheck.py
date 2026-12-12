#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Re-check released correlation codes (out/measured_iopath.json) on Quartus's own bitstreams, without CRC bytes
(issue #26: codes made by the pre-fix reader that were not re-derived).

For each listed hop u -> v: the corpus builds that route it (positives) and the builds that route something else into
v (negatives, at most --neg), grouped by the source that drives v in them.  For each code cell, its real byte (routegraph.cell_of) is read in every positive and
negative.  Around the code (+-3 frames, +-8 rows) every other cell is read too: one set in every positive and in no
negative was a candidate the code lacks; that missed select cells shared with other inputs (issue #26 / #37), so now: a
window cell set in every positive and, within each source group of the negatives (>= 2 builds), set in all or none.
Verdict per hop:
  - "confirmed": >= 3 positives, every code cell set in every positive, no candidate cell;
  - "code cell not always set": a code cell is clear in some positive (the code has a cell that isn't the hop's);
  - "possible missing cell": a candidate as above (on a fixed pin path it may be the next hop's: needs a measurement);
  - "too few builds": fewer than 3 positives.

  iopcheck.py HOPS.json [--neg N] [--out FILE]        (HOPS.json: a list of "u->v")
  iopcheck.py HOPS.json --wide                        (a +-12 frame, +-40 row window instead of +-3 / +-8)
  iopcheck.py --control                                (the two known cases with their old codes -> out/iopcheck_control.json)
                                                       -> out/iopcheck.json (default)
"""
from __future__ import annotations

import collections
import glob
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
CORPUS = os.environ.get("C10LP_CORPUS", os.path.expanduser("~/.cache/c10lp-corpus"))


def main() -> int:
    import numpy as np
    import routegraph as G
    a = sys.argv[1:]
    control = "--control" in a
    if control:
        # the test of the test (issue #26 / #37): the two hops whose released one-cell codes were known to lack a cell,
        # with those old codes; the criterion must report exactly the missing cells
        hops = list(CONTROL)
    else:
        hops = json.load(open(a[0]))
    nneg = int(a[a.index("--neg") + 1]) if "--neg" in a else 200
    dst = a[a.index("--out") + 1] if "--out" in a else os.path.join(OUT, "iopcheck.json")
    rel = json.load(open(os.environ.get("C10LP_IOPATH", os.path.join(OUT, "measured_iopath.json"))))
    if control:
        rel = {h: {"cells": c["old code"]} for h, c in CONTROL.items()}
        dst = os.path.join(OUT, "iopcheck_control.json")
    want = {tuple(h.split("->")) for h in hops}
    vs = {v for _u, v in want}
    pos, intos = collections.defaultdict(list), collections.defaultdict(list)
    files = sorted(glob.glob(os.path.join(CORPUS, "*.route.json")))
    for rp in files:
        try:
            r = json.load(open(rp))
        except (OSError, ValueError):
            continue
        seen = set()
        for p in r.get("paths", {}).values():
            ns = [n[0] for n in p if isinstance(n, list) and n and isinstance(n[0], str)]
            for x, y in zip(ns, ns[1:]):
                if y in vs and (x, y) not in seen:
                    seen.add((x, y))
                    (pos[(x, y)] if (x, y) in want else intos[y]).append((rp, x))
    zero = np.frombuffer(open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read(), dtype=np.uint8)

    def bits(rp, cells):
        b = np.frombuffer(open(rp[:-len(".route.json")] + ".rbf", "rb").read(), dtype=np.uint8)
        if len(b) != len(zero):
            return None
        return [int((b[32 + f * 255 + by] >> pl) & 1) if (f, by, pl) != (None, None, None) else 0 for f, by, pl in cells]

    rnd = random.Random(1)
    res, verdicts = {}, collections.Counter()
    for h in sorted(hops):
        u, v = h.split("->")
        code = [tuple(c) for c in rel[h]["cells"]]
        P = [rp for rp, _x in pos.get((u, v), [])]
        posset = set(P)
        Nsrc = [(rp, x) for rp, x in dict.fromkeys(intos.get(v, [])) if rp not in posset]
        Nsrc = rnd.sample(Nsrc, min(nneg, len(Nsrc)))
        N = [rp for rp, _x in Nsrc]
        fs = [f for f, _r in code]
        rs = [r for _f, r in code]
        wf, wr = (12, 40) if "--wide" in a else (3, 8)    # --wide: cells far from the code (issue #26: #36's codes
        window = [(f, r) for f in range(min(fs) - wf, max(fs) + wf + 1)   # had them outside +-3 frames)
                  for r in range(min(rs) - wr, max(rs) + wr + 1)]
        phys = {c: G.cell_of(*c) for c in window}
        window = [c for c in window if phys[c]]
        cand = [c for c in window if c not in code]
        allc = [c for c in code if phys.get(c)] + cand
        pb = [x for x in (bits(rp, [phys[c] for c in allc]) for rp in P) if x is not None]
        nbs = [(src, b_) for (rp, src) in Nsrc if (b_ := bits(rp, [phys[c] for c in allc])) is not None]
        nb = [b_ for _s, b_ in nbs]
        groups = collections.defaultdict(list)            # negatives by the source that drives v there
        for src, b_ in nbs:
            groups[src].append(b_)
        nc = len([c for c in code if phys.get(c)])
        code_pos = [sum(x[i] for x in pb) for i in range(nc)]
        code_neg = [sum(x[i] for x in nb) for i in range(nc)]
        # issue #26 (#37): a select cell shared with other inputs is set in some negatives, so "in no negative" misses it.
        # Robust: set in every positive, and within each source group of the negatives (>= 2 builds) set in all or
        # none (a mux's select cells follow the source; a companion or noise cell doesn't)
        def consistent(j):
            for bl in groups.values():
                if len(bl) >= 2 and 0 < sum(b_[nc + j] for b_ in bl) < len(bl):
                    return False
            return True
        missing = [allc[nc + j] for j in range(len(cand))
                   if pb and all(x[nc + j] for x in pb) and consistent(j)]
        # (with no source group of >= 2 negatives nothing contradicts a candidate: it stays one, so the code is not
        # confirmed; the control's R24 hop, with 1 negative, was called confirmed before this)
        if len(pb) < 3:
            verdict = "too few builds"
        elif any(n < len(pb) for n in code_pos):
            verdict = "code cell not always set"
        elif missing:
            verdict = "possible missing cell"
        else:
            verdict = "confirmed"
        verdicts[verdict] += 1
        res[h] = {"verdict": verdict, "code": [list(c) for c in code], "positives": len(pb), "negatives": len(nb),
                  "code cells set in positives": code_pos, "code cells set in negatives": code_neg,
                  "candidate missing cells": [list(c) for c in missing],
                  # how often each candidate is set when another source drives v (set for every source: a cell of
                  # v's use, not of this hop)
                  "candidates set in negatives": [sum(x[nc + cand.index(c)] for x in nb) for c in missing],
                  "negative sources": {s_: len(bl) for s_, bl in groups.items()}}
    json.dump(res, open(dst, "w"), indent=1)
    print(f"{len(hops)} hops, {len(files)} corpus builds read: {dict(verdicts)} -> {os.path.relpath(dst, HERE)}")
    if control:
        ok = all(sorted(map(tuple, res[h]["candidate missing cells"])) == [tuple(c["missing"])] for h, c in CONTROL.items())
        for h, c in CONTROL.items():
            print(f"control {h}: old code {c['old code']}, reported {res[h]['candidate missing cells']}, known missing "
                  f"{c['missing']} -> {'PASS' if sorted(map(tuple, res[h]['candidate missing cells'])) == [tuple(c['missing'])] else 'FAIL'}")
        return 0 if ok else 1
    return 0


CONTROL = {"C16_X3_Y1_N0_I7->C16_X3_Y12_N0_I0": {"old code": [[171, 760]], "missing": [168, 755]},   # out/c16measure.json
           "R24_X5_Y22_N0_I0->C4_X19_Y23_N0_I9": {"old code": [[990, 1510]], "missing": [987, 1511]}}


if __name__ == "__main__":
    sys.exit(main())

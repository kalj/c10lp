#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#71 (Kepler, point 2 condition 3): the corpus half of the mux check, for codes that lack a cell (#60's kind, which no
static shape rule can see for a class code: it lacks the cell at every position).

For an input u of the mux at target v, with code C (cells relative to v's anchor), over the corpus index:
  with   = builds that route u -> v                         (the cells set in all of them: always set when u -> v is used)
  others = builds that route another input w -> v, not u -> v, from at least two distinct w
  ctl    = builds that route u to another target, not to v  (u's own driver mux and context: set with u, not the hop's)
  missing = (cells set in every 'with' build) - (cells set in any 'others' build) - (cells set in any 'ctl' build) - C
A non-empty 'missing' says the code lacks a cell.  Needs >= 4 'with' builds, >= 2 distinct w, >= 1 control; otherwise
"not checkable".  The window is wide (frames -30..34, rows -400..400 around v's anchor), because #60's missing cell lay
278 rows away; findings are reported inside / outside the mux's 4 x 2 block separately.

Calibration (Kepler, 2026-12-21): (1) on certified line muxes with their real codes the check must flag nothing (or
what it flags is listed as findings); (2) class-level seeding: a cell dropped from the code at every position must be
flagged, rate stated inside and outside the block.

  corpuscheck.py [--muxes N] [--seed S]   -> out/corpuscheck.json and a summary (local corpus index)
"""
from __future__ import annotations

import collections
import json
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
ROW = 1 << 16
WF, WR = (-30, 34), (-400, 400)
MINWITH = 4


def window(cells: np.ndarray, f0: int, l0: int) -> frozenset:
    lo, hi = np.searchsorted(cells, [(f0 + WF[0]) * ROW, (f0 + WF[1] + 1) * ROW])
    w = cells[lo:hi]
    f, r = w // ROW, w % ROW
    sel = (r >= l0 + WR[0]) & (r <= l0 + WR[1])
    return frozenset(zip((f[sel] - f0).tolist(), (r[sel] - l0).tolist()))


def check_one(u, v, code, uses, ix, f0, l0, sib=None):
    """-> ("not checkable", reason) or ("ok", set()) or ("missing", cells)."""
    with_ = uses.get((u, v), [])
    if len(with_) < MINWITH:
        return "not checkable", "fewer than 4 builds with the hop"
    wb = set(with_)
    oth, ws = [], set()
    for (a, b), bs in uses.items():
        if b == v and a != u:
            for x in bs:
                if x not in wb:
                    oth.append((x, a)); ws.add(a)
    if len(ws) < 2:
        return "not checkable", "fewer than 2 other inputs routed"
    ctl = [x for (a, b), bs in uses.items() if a == u and b != v for x in bs if x not in wb]
    if not ctl:
        return "not checkable", "no control (u routed elsewhere)"
    always = None
    for b in with_:
        w = window(ix["cells"][b], f0, l0)
        always = w if always is None else always & w
    # a cell set in a build routing another input w counts against it only where w's own code doesn't explain it: a group
    # cell shared with w is set whenever w is used, and dropping it from u's code must still be seen (v1 subtracted every
    # cell set in another input's build and missed 39 of 52 seeded drops, all group cells); an input without a known code
    # explains nothing
    sib = sib or {}
    for b, w_ in oth:
        always = always - (window(ix["cells"][b], f0, l0) - sib.get(w_, frozenset()))
        if not always - code:
            break
    for b in ctl:
        always = always - window(ix["cells"][b], f0, l0)
        if not always - code:
            break
    miss = always - code
    return ("missing", miss) if miss else ("ok", set())


def main() -> int:
    import basegen as B
    import classsolve as CS
    import linecheck as L
    import muxanalyse as MA
    a = sys.argv[1:]
    nmux = int(a[a.index("--muxes") + 1]) if "--muxes" in a else 200
    rnd = random.Random(int(a[a.index("--seed") + 1]) if "--seed" in a else 71)
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    acc = json.load(open(os.path.join(OUT, "measured_classsolve_accepted.json")))
    M = L.muxes(os.path.join(OUT, "measured_classsolve_accepted.json"))
    sample = rnd.sample(sorted(v for v, c in M.items() if not L.check(c)), min(nmux, len(M)))
    want = set(sample)
    ix = CS.load_index()
    # uses: (u, v) -> builds, for the sampled targets and for every hop out of their inputs (the controls)
    ins = {u for v in sample for u in M[v]}
    uses = collections.defaultdict(list)
    for b, hs in enumerate(ix["hops"]):
        for h in hs:
            if h[1] in want or h[0] in ins:
                uses[h].append(b)
    print(f"{len(sample)} certified line muxes sampled; {len(ix['hops'])} builds in the local index", flush=True)
    res = collections.Counter(); seeded = collections.Counter(); finds = []
    for v in sample:
        pv = CS.parse(v)
        an = CS.vanchor(pv[1], pv[2], anc)
        if not an:
            continue
        f0, l0 = an
        sub = {k: bs for k, bs in uses.items() if k[1] == v or k[0] in M[v]}
        for u, code in M[v].items():
            sib = {w: c for w, c in M[v].items() if w != u}
            st, info = check_one(u, v, code, sub, ix, f0, l0, sib)
            res[st if st != "not checkable" else f"not checkable: {info}"] += 1
            if st == "missing":
                finds.append({"hop": f"{u}->{v}", "code": sorted(code), "always set, not explained": sorted(info)})
            if st == "not checkable" or len(code) < 2:
                continue
            # class-level seeding: the code without one of its cells (as it would be at every position)
            c = rnd.choice(sorted(code))
            st2, info2 = check_one(u, v, code - {c}, sub, ix, f0, l0, sib)
            inb = -1 <= c[0] - min(x[0] for x in code) <= 3 and abs(c[1] - min(x[1] for x in code)) <= 1
            seeded[("in block" if inb else "outside", "caught" if st2 == "missing" and c in info2 else "missed")] += 1
    print("certified codes:", dict(res))
    print("seeded drops:", dict(seeded))
    json.dump({"certified": dict(res), "seeded": {f"{a}|{b}": n for (a, b), n in seeded.items()}, "findings": finds},
              open(os.path.join(OUT, "corpuscheck.json"), "w"), indent=0)
    return 0


if __name__ == "__main__":
    sys.exit(main())

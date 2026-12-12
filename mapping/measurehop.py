#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure named hops directly: fresh fuzz designs that force a net through the hop, in varied surroundings, and the
cells Quartus sets for it at their real bytes (goal C hold, 2026-12-11: hops whose released code may lack a cell).

For each hop u -> v and each build: a context of K random nets (rcffuzz.Planner.plan), plus one net planned through
u -> v (Planner.net), built and forced as rcffuzz does (its routes back-annotated).  A build counts only if the hop's
net was honoured.  For each candidate cell (the released code's cells and the suspected extra cells, as (frame, row)),
the real byte is routegraph.cell_of and its bit is read from the build's bitstream.

  measurehop.py --hop U->V --cells F,R F,R ... [--hop ... --cells ...] [--builds N] [--nets K] [--seed S] [--workers W]
                [--window FRAMES,ROWS]   (also: every cell set in all honoured builds around the listed cells)
                -> out/measurehop.json (per hop: builds honoured; per cell: set in how many)
Builds go to C10LP_FUZZ (default out/measurehop_builds/): bitstreams, never pushed.
"""
from __future__ import annotations

import json
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
os.environ.setdefault("C10LP_FUZZ", os.path.join(OUT, "measurehop_builds"))


def main() -> int:
    import rcffuzz
    import routegraph as G
    a = sys.argv[1:]
    hops = []                                            # [(u, v, [(frame, row)])]
    i = 0
    while i < len(a):
        if a[i] == "--hop":
            u, v = a[i + 1].split("->")
            cells = []
            j = i + 2
            if j < len(a) and a[j] == "--cells":
                j += 1
                while j < len(a) and not a[j].startswith("--"):
                    f, r = a[j].split(",")
                    cells.append((int(f), int(r)))
                    j += 1
            hops.append((u, v, cells))
            i = j
        else:
            i += 1
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    nb, nets, seed, workers = opt("--builds", 12), opt("--nets", 20), opt("--seed", 9100), opt("--workers", 6)
    P = rcffuzz.Planner()
    plans = []
    for hi, (u, v, _c) in enumerate(hops):
        for b in range(nb):
            s = seed * 1000 + hi * 100 + b
            rnd = random.Random(s)
            ctx = P.plan(nets, rnd)
            used = {n for _u, _v, p, _s, _d, _q in ctx for n in p}
            used_le = {x for _u, _v, _p, sl, dl, _q in ctx for x in (sl, dl)}
            r = P.net(u, v, used, used_le, rnd)
            if not r:
                plans.append((hi, None, s))
                continue
            path, sl, dl, port = r
            plans.append((hi, [(u, v, path, sl, dl, port)] + ctx, s))
    win = [int(x) for x in a[a.index("--window") + 1].split(",")] if "--window" in a else None   # FRAMES,ROWS
    res = {f"{u}->{v}": {"cells": [list(c) for c in cs], "builds": 0, "honoured": 0, "no path": 0,
                         "set": [0] * len(cs), "window": []} for u, v, cs in hops}

    def one(job):
        hi, plan, s = job
        u, v, cs = hops[hi]
        e = res[f"{u}->{v}"]
        if plan is None:
            e["no path"] += 1
            return
        r = rcffuzz.build(plan, s)
        e["builds"] += 1
        if "error" in r:
            return
        import xdev                                      # the build's exact name, as rcffuzz.build makes it
        spec = "-".join(f"{p_[3][0]}_{p_[3][1]}_{p_[3][2]}_{p_[4][0]}_{p_[4][1]}_{p_[4][2]}" for p_ in plan)
        nm = xdev.Job("c10_016", f"fz:{s}:{spec}", (10, 10, 0), "vidor").name + ".route.json"
        name = [nm] if os.path.exists(os.path.join(os.environ["C10LP_FUZZ"], nm)) else []
        if not name:
            return
        rj = json.load(open(os.path.join(os.environ["C10LP_FUZZ"], name[0])))
        if not rj.get("forced", {}).get(f"{u}->{v}"):
            return
        rbf = open(os.path.join(os.environ["C10LP_FUZZ"], name[0][:-len(".route.json")] + ".rbf"), "rb").read()
        e["honoured"] += 1
        if win and cs:
            # every cell set in a window around the listed cells (LUT cells of the LABs around left out): a cell set in
            # every honoured build and not listed may be one the code lacks (issue #26, the one-cell codes)
            import lutpos
            fs, rs = [c[0] for c in cs], [c[1] for c in cs]
            lut = set()
            import re as _re
            m_ = _re.search(r"_X(\d+)_Y(\d+)_", v)
            for xx in range(int(m_[1]) - 1, int(m_[1]) + 2):
                for yy in range(int(m_[2]) - 1, int(m_[2]) + 2):
                    for n_ in range(0, 32, 2):
                        try:
                            lut |= {(ff, ii + lutpos.PLANE_START[pp]) for ff, ii, pp in lutpos._predict_phys(xx, yy, n_)}
                        except (ValueError, KeyError):
                            pass
            on = []
            for fr in range(min(fs) - win[0], max(fs) + win[0] + 1):
                for row in range(min(rs) - win[1], max(rs) + win[1] + 1):
                    c = G.cell_of(fr, row)
                    if c and (fr, row) not in lut and (rbf[32 + c[0] * 255 + c[1]] >> c[2]) & 1:
                        on.append([fr, row])
            e["window"].append(on)
        for k, (f, row) in enumerate(cs):
            fb = G.cell_of(f, row)
            if fb and (rbf[32 + fb[0] * 255 + fb[1]] >> fb[2]) & 1:
                e["set"][k] += 1

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, plans))
    for e in res.values():
        if e["window"]:
            listed = {tuple(c) for c in e["cells"]}
            e["always set in window"] = sorted(set.intersection(*[set(map(tuple, o)) for o in e["window"]]) - listed)
        e.pop("window")
    json.dump(res, open(os.path.join(OUT, "measurehop.json"), "w"), indent=1)
    for k, e in res.items():
        print(f"{k}: {e['honoured']} honoured of {e['builds']} built ({e['no path']} without a planned path); "
              + ", ".join(f"{tuple(c)} set in {n}" for c, n in zip(e["cells"], e["set"]))
              + (f"; always set in the window besides: {e['always set in window']}" if "always set in window" in e else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

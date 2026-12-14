#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure hops on output-pin library paths directly (plan step 3, 2026-12-14): the output-side twin of
mapping/forcemeasure.py, for hops mapping/measurehop.py can't plan a net through (into R24, the pin column at Y0, from far
LE buffers: r3-116).

Per hop and build: a one-net fz design (xdev "fz:", one entry: no XOR tree, so dst0 drives the output pin Q directly)
with dst0 in the LE whose buffer starts the library output path (out/iopaths.json "output") and src0 in another LE nearby
(varied per build); d[0] is forced along the whole library path to the pin (+ the base route's BLOCK_INPUT_MUX node).
Recorded per build: honoured or not, each model cell's bit at its real byte (routegraph.cell_of), and the cells set in a
window around the model's cells; per hop: the cells set in every honoured build ("always set"), so a missing or extra
cell shows (compare the base routes' own cells: the window also holds other hops of the same path).

  outforce.py [--hops FILE] [--builds N] [--seed S] [--window F,R] [--only HOP] [--workers W] [--resume]
        FILE: {hop: {"model": [[frame, row], ...], "path": <library output key>}, ...} (default out/outpath_onehop.json)
        -> out/outforce.json
Builds (Quartus fits) run in fzreduce's work root; bitstreams are never pushed.
"""
from __future__ import annotations

import json
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def opt(a, k, d):
    return a[a.index(k) + 1] if k in a else d


def le_of_buffer(node: str):
    """LE_BUFFER_X{x}_Y{y}_N0_I{b} -> (x, y, LCCOMB N): an LE at N drives buffers N and N + 1 (flow/router.py)."""
    p = node.split("_")
    x, y, b = int(p[2][1:]), int(p[3][1:]), int(p[5][1:])
    return x, y, b & ~1


def main() -> int:
    a = sys.argv[1:]
    import fzreduce as R
    import rcfforce as F
    import routegraph as G
    import xdev
    hops = json.load(open(opt(a, "--hops", os.path.join(OUT, "outpath_onehop.json"))))
    if "--only" in a:
        hops = {k: e for k, e in hops.items() if k == opt(a, "--only", "")}
    lib = json.load(open(os.path.join(OUT, "iopaths.json")))["output"]
    import basegen as B
    labs = sorted((x, y) for (x, y), _f, _l in B.labs())
    nb = int(opt(a, "--builds", "6"))
    rnd = random.Random(int(opt(a, "--seed", "1")))
    wf, wr = (int(x) for x in opt(a, "--window", "6,30").split(","))
    dst = opt(a, "--out", os.path.join(OUT, "outforce.json"))
    res = json.load(open(dst)) if os.path.exists(dst) and "--resume" in a else {}

    def bit(rbf, fr):
        c = G.cell_of(*fr)
        return int((rbf[32 + c[0] * 255 + c[1]] >> c[2]) & 1) if c else None

    # every build reads every hop's code cells and a control per hop (its cells one frame over: a code that is wrong
    # on purpose, which the reading must report as wrong), so each cell is judged in builds with the hop and without it
    # (Kepler on #45: set in every build with the hop, clear in every build without it, and a control)
    probe = {tuple(c) for e in hops.values() for c in e["model"]} | {(c[0] + 1, c[1]) for e in hops.values() for c in e["model"]}
    # --probe-window F,R (Kepler on #45, completeness): every cell within F frames / R rows of each hop's code cells is read
    # in every build too, so a cell outside the code that is set with the hop and clear without it shows (no background
    # subtraction: the reader judges with / without per cell)
    if "--probe-window" in a:
        pf, pr = (int(x) for x in opt(a, "--probe-window", "8,40").split(","))
        probe |= {(f + df, r + dr) for e in hops.values() for f, r in e["model"]
                  for df in range(-pf, pf + 1) for dr in range(-pr, pr + 1)}
        res["_probe_window"] = [pf, pr]
    probe = sorted(probe)
    res["_probe"] = [list(c) for c in probe]
    import threading
    from concurrent.futures import ThreadPoolExecutor
    lock = threading.Lock()
    seeds = {hop: rnd.randrange(10**9) for hop in sorted(hops)}   # per hop: the same builds whatever the worker count

    def one(hop):
        e = hops[hop]
        rnd_ = random.Random(seeds[hop])
        path = lib[e["path"]] if e.get("path") in lib else None
        if not path or not path[0].startswith("LE_BUFFER"):
            with lock:
                res[hop] = {"error": "no library output path starting at an LE buffer"}
            return
        tx, ty, tn = le_of_buffer(path[0])
        model = [tuple(c) for c in e["model"]]
        fr = range(min(f for f, _r in model) - wf, max(f for f, _r in model) + wf + 1)
        rr = range(min(r for _f, r in model) - wr, max(r for _f, r in model) + wr + 1)
        rec = {"path": path, "dst LE": [tx, ty, tn], "builds": [], "model": [list(c) for c in model]}
        for k in range(nb):
            # a source LE in a real LAB near the target (r3-118: a random spot in the M9K column X13 made Quartus refuse the
            # base design, "illegal location assignment")
            sx, sy = rnd_.choice([p_ for p_ in labs if abs(p_[0] - tx) <= 2 and abs(p_[1] - ty) <= 2] or [(tx, ty)])
            sn = rnd_.choice([n for n in range(0, 32, 2) if (sx, sy, n) != (tx, ty, tn)])
            mk = rnd_.randrange(len(xdev.FZ_MASKS))
            job = xdev.Job("c10_016", f"fz:{rnd_.randrange(10**6)}:" + "_".join(map(str, (sx, sy, sn, tx, ty, tn, mk))),
                           (tx, ty, 0), "vidor")
            b = {"src LE": [sx, sy, sn]}
            try:
                pr = F.Project(job, R.ROOT)
                old = F.branches(pr.base_rcf)["d[0]"][0][0]
                new = list(path) + ([old[-1]] if old[-1].startswith("BLOCK_INPUT_MUX") else [])
                fits, rbf = pr.force_batch([("d[0]", old, new)], want_rbf=True)
                b["honoured"] = bool(fits and fits[0][0])
                b["message"] = (fits[0][1] if fits else "")[:160]
                if rbf and b["honoured"]:
                    b["model cells"] = [bit(rbf, c) for c in model]
                    b["window set"] = sorted([f, r] for f in fr for r in rr if bit(rbf, (f, r)))
                    b["probe set"] = [i for i, c in enumerate(probe) if bit(rbf, c)]
            except (Exception, SystemExit) as ex:         # noqa: BLE001  (a failed base build exits: one build lost, not the run)
                b["error"] = f"{type(ex).__name__}: {ex}"[:200]
            rec["builds"].append(b)
        hon = [b for b in rec["builds"] if b.get("honoured") and "window set" in b]
        rec["honoured"] = len(hon)
        rec["model cells set"] = [sum(b["model cells"][i] or 0 for b in hon) for i in range(len(model))]
        if hon:
            common = set(map(tuple, hon[0]["window set"]))
            for b in hon[1:]:
                common &= set(map(tuple, b["window set"]))
            rec["always set in window"] = sorted(list(c) for c in common)
        with lock:
            res[hop] = rec
            print(f"{hop}: {rec['honoured']} honoured of {nb}; model cells set {rec['model cells set']}", flush=True)
            json.dump(res, open(dst, "w"), indent=1)

    todo = [h for h in sorted(hops) if h not in res and not h.startswith("_")]
    with ThreadPoolExecutor(int(opt(a, "--workers", "1"))) as ex:
        list(ex.map(one, todo))
    json.dump(res, open(dst, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

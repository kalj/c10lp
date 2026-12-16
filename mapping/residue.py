#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#60: explain every set cell of a build (the X-Ray / Trellis 'unknown bits' reading) and find codes that lack a cell.

Per corpus build: the cells it sets, minus everything known to set cells there: the model cells of every switch its
back-annotated routes use (all nets, long wires included), LUT cells, LE input-select cells (out/limux_cells.json) and
the configuration of every LE that drives a route (rule bundles).  What is left in the routing zone (sdecode.zone) is
the build's residue: cells no known code explains.
Per switch with >= --min builds: the residue cells present in every one of its builds.  A code that lacks a cell
shows its missing cell there, also a cell its mux shares with sibling inputs (the association check missed those).
Positive controls (built in): rd98511's R4_X5_Y14_I28 -> C4_X6_Y10_I20 must show (282, 955), rd99532's
C4_X28_Y23_I9 -> LOCAL_INTERCONNECT_X28_Y26_I12 must show (1560, 1511), when their builds are in the index.

  residue.py [--min N] [--jobs J] [--limit N] [--background F] [--decoder]   (--decoder: the residue is the full
      strict decoder's unknown cells minus the routed switches' model cells: far fewer (0-15 a corpus build); slower)
  (without --decoder:   (F: a residue cell in more than F of all builds is
                                                                  background, default 0.02)   -> out/residue.json and a summary
"""
from __future__ import annotations

import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
CONTROLS = {"R4_X5_Y14_N0_I28->C4_X6_Y10_N0_I20": (282, 955),
            "C4_X28_Y23_N0_I9->LOCAL_INTERCONNECT_X28_Y26_N0_I12": (1560, 1511)}
_G = {}


def _le_cells(buf):
    import lutpos
    import sdecode as SD
    p = buf.split("_")
    x, y, b = int(p[2][1:]), int(p[3][1:]), int(p[5][1:])
    n = b - b % 2
    rb = _G["le"].get((x, y))
    if rb is None:
        try:
            rb = SD.rule_bundles({(x, y)})
        except Exception:                                # noqa: BLE001
            rb = {}
        _G["le"][(x, y)] = rb
    return {(f, i + lutpos.PLANE_START[pp]) for key, cs in rb.items()
            if key[0] in ("osel", "osel2", "used", "feedback", "pair") and key[1:4] == (x, y, n) for f, i, pp in cs}


def _bits(h):
    import lutpos
    c = _G["bits"].get(h)
    if c is None:
        try:
            c = {(f, i + lutpos.PLANE_START[p]) for f, i, p in (_G["m"].bits(*h) or [])}
        except Exception:                                # noqa: BLE001
            c = set()
        _G["bits"][h] = c
    return c


def _zone(f, r):
    import lutpos
    z = _G["z"].get((f, r))
    if z is None:
        for pp, st in sorted(lutpos.PLANE_START.items(), key=lambda t: -t[1]):
            if r >= st:
                z = _G["dec"].zone((f, r - st, pp))
                break
        _G["z"][(f, r)] = z
    return z


def _one(b):
    """(build, its routed switches, its residue cells) or None."""
    ix = _G["ix"]
    name = ix["names"][b]
    r = None
    for d in _G["dirs"]:
        p = os.path.join(d, name)
        if os.path.exists(p):
            r = json.load(open(p))
            break
    if r is None:
        return None
    hops = set()
    for path in r.get("paths", {}).values():
        ns = [x[0] for x in path if isinstance(x, list) and x and isinstance(x[0], str)]
        hops |= set(zip(ns, ns[1:]))
    expl = set()
    for h in hops:
        expl |= _bits(h)
        if h[0].startswith("LE_BUFFER"):
            expl |= _le_cells(h[0])
    if _G.get("decoder"):
        # the full strict decoder's unknown cells (it attributes LE and LAB configuration, controls, the clock tree and
        # the periphery by its rules), minus the model cells of every switch the build routes (certified or not)
        import lutpos
        p_ = os.path.join(os.path.dirname(p), name.replace(".route.json", ".rbf"))
        try:
            out = _G["dec"].decode(open(p_, "rb").read())
        except Exception:                                # noqa: BLE001
            return None
        unk = {(c[0], c[1] + lutpos.PLANE_START[c[2]]) for c in out["unknown"]
               if isinstance(c, tuple) and len(c) == 3 and isinstance(c[0], int)}
        left = sorted(c for c in unk - expl - _G["lim"] if _zone(*c) == "routing")
        return b, [f"{u}->{v}" for u, v in hops], left
    CS = _G["CS"]
    cells = {(int(c) // CS.ROW, int(c) % CS.ROW) for c in ix["cells"][b]}
    left = sorted(c for c in cells - expl - _G["lut"] - _G["lim"] if _zone(*c) == "routing")
    return b, [f"{u}->{v}" for u, v in hops], left


def main() -> int:
    import basegen as B
    import classsolve as CS
    import lutpos
    import sdecode as SD
    import switchmodel as S
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    ix = CS.load_index()
    lut = set()
    for (x, y), _f, _l in B.labs():
        for n in range(0, 32, 2):
            try:
                lut |= {(f, i + lutpos.PLANE_START[p]) for f, i, p in lutpos._predict_phys(x, y, n)}
            except (ValueError, KeyError):
                pass
    lp = os.path.join(OUT, "limux_cells.json")
    if not os.path.exists(lp):
        raise SystemExit("out/limux_cells.json missing (the LE input-select cells; see RESEARCH_LOG 2026-12-16)")
    _G.update(ix=ix, m=S.Model(), dec=SD.Decoder(), lut=lut, lim={tuple(c) for c in json.load(open(lp))}, le={},
              bits={}, z={}, CS=CS, dirs=[os.environ.get("C10LP_CORPUS", os.path.expanduser("~/.cache/c10lp-corpus")),
                                          os.environ.get("C10LP_FUZZ", os.path.join(OUT, "fuzz_corpus"))])
    _G["decoder"] = "--decoder" in a                     # (needs the decoder cache for the active mode)
    builds = list(range(len(ix["names"])))[:int(opt("--limit", "100000000"))]
    jobs = int(opt("--jobs", "1"))
    per_hop = collections.defaultdict(list)                # switch -> [residue set per build]
    sizes, all_res, per_build = [], [], {}
    names_ = ix["names"]
    if jobs > 1:
        import gc
        import multiprocessing as mp
        gc.collect()
        gc.freeze()
        with mp.get_context("fork").Pool(jobs) as pool:
            it = pool.imap_unordered(_one, builds, chunksize=64)
            for k, r in enumerate(it):
                if r:
                    b, hops, left = r
                    sizes.append(len(left))
                    ls = frozenset(map(tuple, left))
                    all_res.append(ls)
                    per_build[b] = ls
                    for h in hops:
                        per_hop[h].append(ls)
                if k % 5000 == 0:
                    print(f"  {k}/{len(builds)}", flush=True)
    else:
        for b in builds:
            r = _one(b)
            if r:
                _b, hops, left = r
                sizes.append(len(left))
                ls = frozenset(map(tuple, left))
                all_res.append(ls)
                per_build[_b] = ls
                for h in hops:
                    per_hop[h].append(ls)
    mn = int(opt("--min", "2"))
    # background: residue cells unexplained in more than --background (2%) of all builds are constant parts of the
    # corpus's designs no switch code accounts for, not a cell one switch lacks (both known missing cells are rarer:
    # 135 and 33 builds of 40,055)
    freq = collections.Counter()
    for sets in per_hop.values():
        pass
    seen_b = collections.Counter()
    for ls in all_res:
        seen_b.update(ls)
    # (not with --decoder, Kepler on #60: a missing cell of a very common switch would be in many builds' residue and
    # dropped as background; the decoder residue is small, so frequent residue cells are reported instead, #49-like)
    frequent = {c: n for c, n in seen_b.items() if n > float(opt("--background", "0.02")) * max(len(all_res), 1)}
    bg = set() if _G.get("decoder") else set(frequent)
    flagged = {}
    for h, sets in per_hop.items():
        if len(sets) >= mn:
            common = frozenset.intersection(*sets) - bg
            if common:
                flagged[h] = {"builds": len(sets), "cells": sorted(list(c) for c in common)}
    ctl = {h: (h in flagged and list(c) in flagged[h]["cells"]) for h, c in CONTROLS.items() if h in per_hop}
    sizes.sort()
    # every build's residue (name -> cells), so the attribution can be re-done and re-checked (Kepler on #60)
    json.dump({names_[k]: sorted(list(c) for c in v) for k, v in per_build.items() if v},
              open(os.path.join(OUT, "residue_builds.json"), "w"), separators=(",", ":"))
    json.dump({"_controls": ctl, "_builds": len(sizes), "_builds with residue 0": sum(1 for x in sizes if x == 0),
               "_background cells (dropped)": len(bg), "_frequent residue cells": {f"{c[0]},{c[1]}": n for c, n in frequent.items()},
               "flagged": flagged}, open(os.path.join(OUT, "residue.json"), "w"),
              indent=0, sort_keys=True)
    print(f"{len(sizes)} builds; residue per build median {sizes[len(sizes) // 2] if sizes else 0}; switches with >= {mn} "
          f"builds: {sum(1 for s in per_hop.values() if len(s) >= mn)}; flagged {len(flagged)}; positive controls: {ctl}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

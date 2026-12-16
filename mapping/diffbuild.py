#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#60: differential builds (X-Ray style): which cells, anywhere on the chip, depend on one switch u -> v.

Per switch: two fuzz builds of the same design (same LEs, same forced context nets), built from one base compile:
  A: a net from a source LE through u -> v to a destination LE's input port (rcffuzz's planner);
  B: the same source LE to the same destination port by a route that avoids v.
Both builds' back-annotated routes are read in full (every net: an unforced net that Quartus routed differently is
accounted for too).  The cells set in A and not in B, minus the model cells of every hop A routes and B doesn't (u -> v
included), minus LUT and LE input-select cells, are cells no known code explains: if u -> v's code is complete they
are empty.  No window, no statistics: the whole core is compared.

  diffbuild.py HOPS.json [--seed S] [--nets K] [--workers W] [--out F]   -> out/diffbuild.json
      HOPS.json: a JSON list of "u->v" (e.g. a sample of certified switches, or the positive controls)
Builds go to C10LP_FUZZ (default out/diffbuild_builds/): bitstreams, never pushed.
"""
from __future__ import annotations

import collections
import json
import os
import random
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
os.environ.setdefault("C10LP_FUZZ", os.path.join(OUT, "diffbuild_builds"))
QOF = {"DATAC": 0, "DATAD": 1, "DATAB": 2, "DATAA": 3}       # rcffuzz.PHYS inverted


def alt_path(P, start, dst_le, port, avoid, used):
    """A route from `start` (the source LE buffer) to a line of dst_le's LAB that feeds `port`, avoiding `avoid`."""
    import switchmodel as S
    q, par = QOF[port], (dst_le[2] // 2) % 2
    lab = (dst_le[0], dst_le[1])

    def goal(n):
        p = S.parse(n)
        return (n.startswith("LOCAL_INTERCONNECT") and p and (p[1], p[2]) == lab
                and f"LI|{p[3]}|{q}|{par}" in P.li)
    best, frontier, seen = {start: [start]}, [start], {start}
    for _d in range(7):
        nxt = []
        for n in frontier:
            for m, _c in P.g.get(n, ()):
                if m in seen or m in avoid or m in used:
                    continue
                seen.add(m)
                best[m] = best[n] + [m]
                if goal(m):
                    return best[m]
                nxt.append(m)
        frontier = nxt
    return None


def cells_of(rbf: bytes):
    import lutpos
    out = set()
    for o in range(32, len(rbf)):
        b = rbf[o]
        if b:
            f, i = divmod(o - 32, 255)
            if f == 0 or i >= 253:                       # the first frame (options) and each frame's CRC bytes
                continue
            for p in range(8):
                if b >> p & 1 and p in lutpos.PLANE_START:
                    out.add((f, i + lutpos.PLANE_START[p]))
    return out


def hops_of(route_json: str):
    r = json.load(open(route_json))
    out = set()
    for path in r.get("paths", {}).values():
        ns = [x[0] for x in path if isinstance(x, list) and x and isinstance(x[0], str)]
        out |= set(zip(ns, ns[1:]))
    return out, r


def main() -> int:
    import basegen as B
    import lutpos
    import rcffuzz
    import switchmodel as S
    import xdev
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    hops = [tuple(h.split("->")) for h in json.load(open(a[0]))]
    seed, nets, workers = int(opt("--seed", "7600")), int(opt("--nets", "10")), int(opt("--workers", "4"))
    P = rcffuzz.Planner()
    m = S.Model()
    lut = set()
    for (x, y), _f, _l in B.labs():
        for n_ in range(0, 32, 2):
            try:
                lut |= {(f, i + lutpos.PLANE_START[p]) for f, i, p in lutpos._predict_phys(x, y, n_)}
            except (ValueError, KeyError):
                pass
    lim = {tuple(c) for c in json.load(open(opt("--limux", os.path.join(OUT, "limux_cells.json"))))} \
        if os.path.exists(opt("--limux", os.path.join(OUT, "limux_cells.json"))) else set()
    res = {}

    def one(arg):
        k, (u, v) = arg
        h = f"{u}->{v}"
        rnd = random.Random(seed * 1000 + k)
        ctx = P.plan(nets, rnd)
        used = {n for _u, _v, p, _s, _d, _q in ctx for n in p}
        used_le = {z for _u, _v, _p, sl, dl, _q in ctx for z in (sl, dl)}
        ra = P.net(u, v, used, used_le, rnd)
        if not ra:
            res[h] = {"verdict": "no path through the switch"}
            return
        pa, src, dst, port = ra
        pb = alt_path(P, pa[0], dst, port, {v}, used)
        if not pb:
            res[h] = {"verdict": "no alternative route"}
            return
        s = seed * 1000 + k
        got = {}
        for tag, path in (("A", pa), ("B", pb)):
            r = rcffuzz.build([(u, v, path, src, dst, port)] + ctx, s)
            spec = "-".join(f"{p_[3][0]}_{p_[3][1]}_{p_[3][2]}_{p_[4][0]}_{p_[4][1]}_{p_[4][2]}"
                            for p_ in [(u, v, path, src, dst, port)] + ctx)
            nm = xdev.Job("c10_016", f"fz:{s}:{spec}", (10, 10, 0), "vidor").name
            base = os.path.join(os.environ["C10LP_FUZZ"], nm)
            if "error" in r or not os.path.exists(base + ".route.json"):
                res[h] = {"verdict": f"build {tag} failed: {r.get('error', 'no routes')}"}
                return
            for ext in (".rbf", ".route.json"):
                shutil.move(base + ext, base + f".{tag}{ext}")
            hs, rj = hops_of(base + f".{tag}.route.json")
            ok = rj.get("forced", {}).get(f"{u}->{v}")
            got[tag] = (cells_of(open(base + f".{tag}.rbf", "rb").read()), hs, ok)
        (ca, ha, oka), (cb, hb, _okb) = got["A"], got["B"]
        if not oka or (u, v) not in ha or (u, v) in hb:
            res[h] = {"verdict": "the switch not in A only (forcing not honoured)"}
            return
        a_only = ha - hb
        known = set()
        for x in a_only:
            try:
                known |= {(f, i + lutpos.PLANE_START[p]) for f, i, p in (m.bits(*x) or [])}
            except Exception:                            # noqa: BLE001
                pass
        diff = ca - cb
        unexplained = sorted(diff - known - lut - lim)
        own = {(f, i + lutpos.PLANE_START[p]) for f, i, p in (m.bits(u, v) or [])}
        res[h] = {"verdict": "complete (no unexplained cell)" if not unexplained else "unexplained cells in A only",
                  "unexplained": [list(c) for c in unexplained], "own code set in A": sorted(own & ca) == sorted(own),
                  "a only hops": sorted(f"{x}->{y}" for x, y in a_only), "diff A-B": len(diff), "diff B-A": len(cb - ca)}

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, list(enumerate(hops))))
    dst = opt("--out", os.path.join(OUT, "diffbuild.json"))
    json.dump(res, open(dst, "w"), indent=1, sort_keys=True)
    print(dict(collections.Counter(e["verdict"] for e in res.values())), "->", dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal C (C2, bigger designs): which LABs each LE slot reaches over strictly accepted switches only, for a
connectivity-aware placement (nextpnr/strictplace.py).

For every LAB in the window and every LE slot (both buffers of the slot), a search over the normal routing graph
(mapping/strictgap.py: tile pips made absolute) using only pips certify.Strict accepts; a LAB counts as reached when
one of its LAB lines is.  Within the source LAB itself the LE's own local line always reaches (not listed).
  labconn.py [X0,Y0,X1,Y1]        (default the measured area 4,8,9,14) -> out/labconn.json
Output: {"reach": {"x,y,slot": {"tx,ty": {line: excursion beyond the source / sink box, in LABs}}}, "lines": {"x,y": {"LINE": {k: [[LE, IN]]}, "LL": {...}}}} (slot = LE slot n = 0, 2, ..., 30; LE13 / LE15 left out as in strict mode).
"""
import collections
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("mapping", "lib", "flow", "nextpnr")]
OUT = os.path.join(HERE, "out")


def _tile(xy):
    import regionscore as RS
    return RS._tile(xy)



_G = _INBOX = None
RADIUS = None


def _reach(src):
    """The LAB lines each LE slot of LAB src reaches over strictly accepted switches (breadth-first, fewest hops)."""
    import strictgap as SG
    g, inbox = _G, _INBOX
    sx, sy = src
    out = {}
    for slot in range(0, 32, 2):
        if slot // 2 in (13, 15):
            continue
        start = [f"LE_BUFFER_X{sx}_Y{sy}_N0_I{b}" for b in (slot, slot + 1)]
        # breadth-first (fewest hops), each node with the extent of its path so far; a reached LAB line keeps the
        # path's excursion beyond the source / sink bounding box (nextpnr's routers search near the net's box:
        # a reachable line over a far detour isn't routable for them, rd32044 2026-12-08)
        ext = {b_: (sx, sx, sy, sy) for b_ in start}
        todo, reach = collections.deque(start), {}
        while todo:
            u = todo.popleft()
            pu = SG.S.parse(u)
            x0_, x1_, y0_, y1_ = ext[u]
            if pu and pu[0] == "LOCAL_INTERCONNECT":
                tx, ty = pu[1], pu[2]
                if (tx, ty) in inbox and (tx, ty) != (sx, sy) and (RADIUS is None or max(abs(tx - sx), abs(ty - sy)) <= RADIUS):
                    exc = max(0, min(sx, tx) - x0_, x1_ - max(sx, tx), min(sy, ty) - y0_, y1_ - max(sy, ty))
                    d = reach.setdefault(f"{tx},{ty}", {})
                    d[pu[3]] = min(d.get(pu[3], 99), exc)
                continue                                 # a LAB line feeds LUT inputs only
            for v in g.get(u, ()):
                if v not in ext:
                    pv = SG.S.parse(v)
                    if RADIUS is not None and pv and max(abs(pv[1] - sx), abs(pv[2] - sy)) > RADIUS + 4:
                        continue                         # beyond the radius (+4: an R4 / C4 spans 4 LABs)
                    ext[v] = (min(x0_, pv[1]), max(x1_, pv[1]), min(y0_, pv[2]), max(y1_, pv[2])) if pv else ext[u]
                    todo.append(v)
        out[f"{sx},{sy},{slot}"] = {k: {str(ln): e for ln, e in sorted(v.items())} for k, v in sorted(reach.items())}
    return out

def main() -> int:
    import strictgap as SG
    av = sys.argv[1:]
    opt = lambda k: av[av.index(k) + 1] if k in av else None
    pos_ = [x for i, x in enumerate(av) if not x.startswith("--") and (i == 0 or not av[i - 1].startswith("--"))]
    box = tuple(map(int, (pos_[0] if pos_ else "4,8,9,14").split(",")))
    # --radius R (goal D, D-R3): searches stay within R LABs of the source (+1 for the wires' span), so a whole-die
    # table stays local and small; --out FILE: elsewhere than out/labconn.json (the placer's table)
    global RADIUS
    RADIUS = int(opt("--radius")) if opt("--radius") else None
    dst = opt("--out") or os.path.join(OUT, "labconn.json")
    x0, y0, x1, y1 = box
    labs = sorted((x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if (x, y) in SG.labs)
    # the graph over the window plus a margin (routes may leave the box and come back)
    mx, my = (5, 6) if RADIUS is None else (RADIUS + 5, RADIUS + 5)
    need = sorted({(x + dx, y + dy) for x, y in labs for dx in range(-mx, mx + 1) for dy in range(-my, my + 1)} & SG.labs)
    g = collections.defaultdict(list)
    with ProcessPoolExecutor(int(os.environ.get("JOBS", "12"))) as ex:
        for pips in ex.map(_tile, need, chunksize=4):
            for u, v, c in pips or ():
                if c == 0:                               # strictly accepted only
                    g[u].append(v)
    global _G, _INBOX
    _G, _INBOX = g, set(labs)
    out = {}
    import multiprocessing as mp
    with mp.get_context("fork").Pool(int(os.environ.get("JOBS", "12"))) as pool:
        for part in pool.imap_unordered(_reach, labs, chunksize=4):
            out.update(part)
    # per LAB: which LE inputs each LAB line and each LE's local line feed (tile pips LINEk / LLk -> LEn_INj)
    lin = {}
    for x, y in labs:
        import stwalk                                    # the shared walk (issue #23)
        pips = _tile((x, y)) and stwalk.tile(x, y)
        d = {"LINE": {}, "LL": {}}
        for s_, d_ in pips or ():
            mm = re.match(r"(LINE|LL)(\d+)$", s_)
            mi = re.match(r"LE(\d+)_IN(\d+)$", d_)
            if mm and mi:
                d[mm[1]].setdefault(mm[2], []).append([int(mi[1]), int(mi[2])])
        lin[f"{x},{y}"] = d
    # the LEs with a strict D5 output path, for nextpnr/strictplace.py (computed once here, not in every placer run),
    # with the hash of the tables they were computed from
    import strictplace as SP
    ol = sorted(SP.output_labs_compute())
    json.dump({"box": list(box), "reach": out, "lines": lin, "outles": [list(t) for t in ol], "outles_fp": SP.tables_fp()},
              open(dst + ".tmp", "w"))
    os.replace(dst + ".tmp", dst)   # placer runs read it meanwhile
    n = [len(v) for v in out.values()]
    print(f"{len(labs)} LABs, {len(out)} LE slots: reach {sum(n) / max(len(n), 1):.1f} of {len(labs) - 1} other LABs "
          f"on average -> {os.path.relpath(dst, HERE)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

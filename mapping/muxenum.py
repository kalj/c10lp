#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Mux enumeration with the RCF oracle (goal C, milestone R2): measure LAB-line select muxes input by input.

Base design mprobe (lib/xdev.py): source LEs in LAB S, each driving a single-input LE alone in its own target LAB, so
a target LAB's line-select area holds exactly one selection.  A probe reroutes target i's net so that it enters the
target LAB through candidate input w -> line L: the route is a short prefix of hops known legal (Quartus's corpus
routes, out/corpus_hops.json) from the source LE's buffer to w, then w -> L.  One probe per target per fit (distinct
signals), so one fit answers up to 8 targets.

Per honoured probe the raw measurement is absolute, not a difference of two builds (the old oracle's XOR lost cells
the old and new routes shared, 115 of 117 corpus uses wrong): the target LAB's select area (frames -19..+15, rows
-66..+3 from its anchor) in the forced build, minus the all-zero baseline.  It still holds the target LE's own
input-mux cells for line L; analysis (--analyse) separates them and compares the codes with the corpus keys.
Candidates: every (wire kind, index, dx, dy) -> line seen in the corpus into a LAB line (out/corpus_hops.json),
translated to the target.  Raw data only, derived facts: out/muxenum.json.

  muxenum.py run SX,SY T1X,T1Y [T2X,T2Y ...] [--max N] [--workers W]
  muxenum.py analyse
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import basegen as B  # noqa: E402
import rcfforce as F  # noqa: E402
import routegraph as G  # noqa: E402
import xdev  # noqa: E402

OUT = os.path.join(HERE, "out")
RES = os.path.join(OUT, "muxenum.json")
ROOT = os.path.join(os.environ.get("CLAUDE_JOB_DIR", OUT), "tmp", "rcfmux")
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
SEL_F, SEL_R = (-19, 15), (-66, 3)                      # the line-select area relative to the LAB anchor


def parse(n):
    m = NODE.match(n)
    return (m[1], int(m[2]), int(m[3]), int(m[4])) if m else None


def legal_graph():
    """Hops Quartus used in its corpus routes (legal), as an adjacency map, and the relative inputs of LAB lines."""
    H = json.load(open(os.path.join(OUT, "corpus_hops.json")))
    adj = collections.defaultdict(set)
    rel = set()                                          # (wire kind, index, dx, dy, line)
    for h, e in H.items():
        u, v = h.split("->")
        if e["bad"]:
            continue
        adj[u].add(v)
        pu, pv = parse(u), parse(v)
        if pu and pv and pv[0] == "LOCAL_INTERCONNECT" and pu[0] in ("R4", "C4", "LE_BUFFER", "C16", "R24"):
            rel.add((pu[0], pu[3], pu[1] - pv[1], pu[2] - pv[2], pv[3]))
    return adj, rel


_NEXT = None


def next_hops(u: str):
    """Relative hop patterns of Quartus's corpus routes from a node of u's kind and index, translated to u."""
    global _NEXT
    if _NEXT is None:
        _NEXT = collections.defaultdict(set)
        for h, e in json.load(open(os.path.join(OUT, "corpus_hops.json"))).items():
            a, b = (parse(x) for x in h.split("->"))
            if a and b and not e["bad"] and b[0] in ("R4", "C4", "C16", "R24"):
                _NEXT[(a[0], a[3])].add((b[0], b[3], b[1] - a[1], b[2] - a[2]))
    pu = parse(u)
    return [f"{k}_X{pu[1] + dx}_Y{pu[2] + dy}_N0_I{i}" for k, i, dx, dy in _NEXT.get((pu[0], pu[3]), ())] if pu else []


def prefix(m, lg, srcs: list, w: str, avoid: set, depth: int = 3):
    """Shortest path from one of srcs to wire w: corpus hop patterns translated (next_hops), each legal here
    (legal_here) and priced by the switch model; at most `depth` hops, avoiding nodes in `avoid`."""
    prev, frontier = {s_: None for s_ in srcs}, list(srcs)
    for _ in range(depth):
        nxt = []
        for u in frontier:
            for v in next_hops(u):
                if v in prev or v in avoid or not legal_here(lg, u, v) or not m.bits(u, v):
                    continue
                prev[v] = u
                if v == w:
                    path = [v]
                    while prev[path[-1]] is not None:
                        path.append(prev[path[-1]])
                    return path[::-1]
                nxt.append(v)
        frontier = nxt
    return None


def legal_here(lg: dict, u: str, v: str) -> bool:
    """The hop's legality key (mapping/legality.py) was seen legal and never refused."""
    import legality as LG
    kp, _a, _b = LG.kindpair(u, v)
    e = lg.get(kp)
    if not e:
        return False
    k = LG.keyof(e["key"], u, v)
    return k in set(e["legal"]) and k not in set(e["refused"])


def area(buf: bytes, zero: bytes, tx: int, ty: int, anc: dict) -> list:
    """Cells set in buf and clear in the zero baseline, in target LAB (tx, ty)'s select area."""
    f0, l0 = anc[(tx, ty)]
    out = []
    for df in range(SEL_F[0], SEL_F[1] + 1):
        for dr in range(SEL_R[0], SEL_R[1] + 1):
            c = G.cell_of(f0 + df, l0 + dr)
            if c is None:
                continue
            f, i, p = c
            o = 32 + f * 255 + i
            if buf[o] >> p & 1 and not zero[o] >> p & 1:
                out.append([df, dr])
    return out


def run(sx: int, sy: int, targets: list, maxp: int, workers: int) -> int:
    import switchmodel as S
    m = S.Model()
    _adj, rel = legal_graph()
    lg = json.load(open(os.path.join(OUT, "legality.json")))
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    zero = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    spec = "-".join(f"{x}_{y}" for x, y in targets)
    job = xdev.Job("c10_016", f"mprobe:{spec}", (sx, sy, 0), "vidor")
    res = json.load(open(RES)) if os.path.exists(RES) else {}
    done = res.setdefault(job.name, {"targets": targets, "probes": {}})["probes"]
    pr = F.Project(job, ROOT)
    nets = F.nets(pr.base_rcf)
    paths = {s: [F.node_name(r) for r in p] for s, p in nets.items()}
    used = {n for p in paths.values() for n in p}
    sig = {}                                             # target -> (signal, old path)
    for s, p in paths.items():
        if p and p[-1].startswith("LOCAL_INTERCONNECT"):
            pv = parse(p[-1])
            if (pv[1], pv[2]) in {tuple(t) for t in targets} and p[0].startswith("LE_BUFFER_X%d_Y%d_" % (sx, sy)):
                sig[(pv[1], pv[2])] = (s, p)
    # the base itself: each target's select area with its own route's selection
    base = {f"{x},{y}": area(pr.ident_rbf, zero, x, y, anc) for (x, y) in sig}
    res[job.name]["base"] = {k: {"path": sig[tuple(map(int, k.split(",")))][1], "cells": v} for k, v in base.items()}
    # candidates per target: every corpus-seen input (wire kind, index, dx, dy) -> line, translated
    todo = collections.defaultdict(list)
    for (tx, ty), (s, old) in sig.items():
        avoid = {n for n in used if not n.startswith(("LE_BUFFER", "IO_", "C16", "R24"))} - set(old)
        for kind, idx, dx, dy, line in sorted(rel):
            w = f"{kind}_X{tx + dx}_Y{ty + dy}_N0_I{idx}"
            L = f"LOCAL_INTERCONNECT_X{tx}_Y{ty}_N0_I{line}"
            key = f"{w}->{L}"
            if key in done or L in used:
                continue
            if kind == "LE_BUFFER":
                continue                                 # neighbour / own-LAB sources need a source there (later)
            if not legal_here(lg, w, L):
                continue                                 # not legal at this position class (or never seen)
            b0 = int(old[0].rsplit("_I", 1)[1])
            pre = prefix(m, lg, [old[0].rsplit("_I", 1)[0] + f"_I{b0 - b0 % 2 + j}" for j in (0, 1)], w, avoid)
            if pre:
                todo[(tx, ty)].append((key, (s, old, pre + [L])))
        todo[(tx, ty)] = todo[(tx, ty)][:maxp]
    n = max((len(v) for v in todo.values()), default=0)
    print(f"{job.name}: {len(sig)} targets, {sum(len(v) for v in todo.values())} probes in {n} fits", flush=True)
    clones = [F._clone(pr, k) for k in range(workers)]
    rounds = [[todo[t][r] for t in todo if r < len(todo[t])] for r in range(n)]

    def work(k):
        out = []
        for rd in rounds[k::workers]:
            fits, rbf = clones[k].force_batch([pb for _key, pb in rd], want_rbf=True)
            for (key, pb), (ok, msg) in zip(rd, fits):
                tx, ty = parse(pb[2][-1])[1:3]
                out.append((key, pb, ok, msg, area(rbf, zero, tx, ty, anc) if ok and rbf else None))
        return out
    import concurrent.futures as cf
    t0 = time.time()
    with cf.ThreadPoolExecutor(workers) as ex:
        rows = [r for part in ex.map(work, range(workers)) for r in part]
    for row in rows:
        key, pb, ok, msg = row[:4]
        done[key] = {"honoured": bool(ok), "msg": (msg or "")[:120], "path": pb[2],
                     "cells": row[4]}
    json.dump(res, open(RES, "w"), separators=(",", ":"))
    print(f"{len(rows)} probes, {sum(1 for r in rows if r[2])} honoured, {time.time() - t0:.0f} s", flush=True)
    return 0


def main() -> int:
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    maxp = int(a[a.index("--max") + 1]) if "--max" in a else 1000
    workers = int(a[a.index("--workers") + 1]) if "--workers" in a else 5
    a = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or not a[i - 1].startswith("--"))]
    if a[0] == "run":
        sx, sy = map(int, a[1].split(","))
        return run(sx, sy, [tuple(map(int, t.split(","))) for t in a[2:]], maxp, workers)
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main())

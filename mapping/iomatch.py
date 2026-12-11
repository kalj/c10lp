#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Long-wire hop codes by correlation over the corpus (goal C: the pin paths' hops), Project X-Ray's method.

X-Ray's segmatch: many designs, each with known "tags" (here: the hops Quartus routed, from the build's route.json);
a tag's bits are those set in every design that uses it and in none of the designs that don't.  Here, for a hop
u -> v whose source is a long wire or an I/O input (IO_DATAIN, C16, R24): positives are the corpus builds that route
it, negatives the builds that route nothing into v (another source into v would set v's shared mux cells).  Its code
is the cells set (against the all-zero design) in every positive and in no negative, within a window around v; the
positives are split in two halves whose codes must agree.  Absolute positions: the pin paths are fixed.

  iomatch.py [--hops FILE] [--max-pos N] [--neg N] [--check U->V] [--out FILE]   (default out/measured_iopath.json)
Output: out/measured_iopath.json {"u->v": {"cells": [[frame, index, plane]], "pos": n, "neg": n}}.
"""
from __future__ import annotations

import collections
import glob
import json
import os
import random
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import basegen as B  # noqa: E402
import lutpos  # noqa: E402

OUT = os.path.join(HERE, "out")
CORPUS = os.path.expanduser(os.environ.get("C10LP_CORPUS", OUT))
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N(\d+)_I(\d+)$")     # (N: the I/O blocks' inputs, e.g. IO_DATAIN_X3_Y0_N2_I1)
SRC = ("IO_DATAIN", "C16", "R24")
PERIPH = 36                                              # periphery frames (1..36: I/O configuration)


def build_hops(route: dict) -> set:
    out = set()
    for path in route.get("paths", {}).values():
        nodes = [n[0] for n in path if isinstance(n, list) and n and isinstance(n[0], str)]
        out |= set(zip(nodes, nodes[1:]))
    return out


class Cells:
    """Set cells (against the all-zero design) of a build, as absolute (frame, row) pairs, row = index + plane start."""

    def __init__(self):
        self.zero = np.frombuffer(open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read(), dtype=np.uint8)
        self.cache = {}

    def __call__(self, rbfp: str) -> frozenset:
        if rbfp not in self.cache:
            if len(self.cache) > 2500:                   # bounded (memory: ~0.5 MB a build)
                self.cache.pop(next(iter(self.cache)))
            a = np.frombuffer(open(rbfp, "rb").read(), dtype=np.uint8)
            d = a & ~self.zero
            out = []
            for o in np.nonzero(d)[0]:
                if o < 32:
                    continue
                f, i = divmod(int(o) - 32, 255)
                if i >= 253:                             # the frame's CRC-16, not configuration (classsolve._one)
                    continue
                for p in range(8):
                    if d[o] >> p & 1 and p in lutpos.PLANE_START:
                        out.append((f, i + lutpos.PLANE_START[p]))
            self.cache[rbfp] = frozenset(out)
        return self.cache[rbfp]


def window(v: str, anc: dict):
    """(frame range, row range) around wire v's tile: LAB areas of tiles within 4 columns / rows."""
    m = NODE.match(v)
    x, y = int(m[2]), int(m[3])
    near = [a for (xx, yy), a in anc.items() if abs(xx - x) <= 4 and abs(yy - y) <= max(4, 5 - y)]
    if not near:
        return None
    return ((min(f for f, _l in near) - 22, max(f for f, _l in near) + 26),
            (min(l for _f, l in near) - 90, max(l for _f, l in near) + 3))


def local(code, anc, edge=False) -> bool:
    """A switch's cells lie together: all within one LAB's area (frames -22..+26, rows -90..+3 of its anchor; the
    periphery frames, an I/O block's, apart).  Every strictly accepted table code is (spans <= 40 frames); a code
    spanning several LABs holds another hop's cells (lock's regress, 2026-12-03: a line select 140 frames off at the
    R4's far end, where Quartus always continued it)."""
    core = [c for c in code if c[0] > PERIPH]
    if edge:
        # a hop at the bottom edge (from a pin, or onto row 0-1): the I/O row's cells lie outside every LAB area,
        # like the periphery; the cells inside LAB areas must still lie in one (pins' output path: 25 edge codes
        # were rejected without this, among them hops of a certificate Quartus confirmed bit for bit)
        core = [c for c in core if any(f0 - 22 <= c[0] <= f0 + 26 and l0 - 90 <= c[1] <= l0 + 3
                                       for f0, l0 in anc.values())]
    if not core:
        return True
    return any(all(f0 - 22 <= f <= f0 + 26 and l0 - 90 <= r <= l0 + 3 for f, r in core) for f0, l0 in anc.values())


def window_has(h, fr, rr, anc) -> bool:
    """Whether hop h's target wire lies near the window (its cells could fall into it)."""
    m = NODE.match(h[1])
    if not m:
        return False
    w = window(h[1], anc)
    return w is not None and not (w[0][1] < fr[0] or w[0][0] > fr[1] or w[1][1] < rr[0] or w[1][0] > rr[1])


def main() -> int:
    a = sys.argv[1:]
    maxpos = int(a[a.index("--max-pos") + 1]) if "--max-pos" in a else 40
    nneg = int(a[a.index("--neg") + 1]) if "--neg" in a else 200
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    files = sorted(glob.glob(os.path.join(CORPUS, "*.route.json")))
    builds = []
    for f in files:
        rbfp = f.replace(".route.json", ".rbf")
        if os.path.exists(rbfp):
            builds.append((rbfp, build_hops(json.load(open(f)))))
    print(f"{len(builds)} corpus builds", flush=True)
    listed = {tuple(l.split("->")) for l in open(a[a.index("--hops") + 1]).read().split()} if "--hops" in a else set()
    if "--check" in a:
        listed.add(tuple(a[a.index("--check") + 1].split("->")))
    into = collections.defaultdict(set)                  # v -> builds routing anything into it
    users = collections.defaultdict(list)                # hop -> builds routing it
    every = collections.defaultdict(list)                # any hop -> builds routing it (targeted negatives)
    for i, (_r, hs) in enumerate(builds):
        for u, v in hs:
            into[v].add(i)
            every[(u, v)].append(i)
            mu, mv = NODE.match(u), NODE.match(v)
            # long-wire hops: from an I/O input, C16 or R24; onto a C16 / R24; into a line of the I/O row (Y0);
            # with --hops, any hop of the list (e.g. a region's missing line selects and drivers)
            if mu and mv and ((u, v) in listed or mu[1] in SRC or mv[1] in ("C16", "R24") or
                              (mv[1] == "LOCAL_INTERCONNECT" and mv[3] == "0")):
                users[(u, v)].append(i)
    if "--check" in a:
        want = [tuple(a[a.index("--check") + 1].split("->"))]
    elif "--hops" in a:
        want = [tuple(l.split("->")) for l in open(a[a.index("--hops") + 1]).read().split()]
    else:
        want = sorted(users)
    cells = Cells()
    rnd = random.Random(1)
    res, st = {}, collections.Counter()
    for n_, (u, v) in enumerate(want):
        pos = users.get((u, v), [])
        if len(pos) < 6:
            st["fewer than 6 builds"] += 1
            continue
        w = window(v, anc)
        if w is None:
            st["no window"] += 1
            continue
        (f0, f1), (r0, r1) = w
        # at the bottom edge (an I/O input, or a target in rows 0-1: the pins' C16s, D5's line): the I/O row and
        # periphery hold the cells, outside the LAB areas: every row of the nearby columns, and the periphery frames
        edge = u.startswith("IO_DATAIN") or int(NODE.match(v)[3]) <= 1
        if edge:
            r0, r1 = -10**6, 10**6
        inw = lambda s: frozenset(c for c in s if (f0 <= c[0] <= f1 and r0 <= c[1] <= r1) or (edge and c[0] <= PERIPH))
        pos = rnd.sample(pos, min(maxpos, len(pos)))
        # negatives that discriminate: builds routing a hop that often accompanies this one (the rest of a pin path)
        # but nothing into v, so cells of companions can't pass as this hop's (X-Ray's segmatch needs the same);
        # a companion never seen without this hop can't be separated: then no code
        # (not the hops out of v: they can't occur without v driven; the intersection over the positives removes
        # their cells where the continuations vary)
        cooc = collections.Counter(h for i in pos for h in builds[i][1] if h[1] != v and h[0] != v)
        neg, insep = [], False
        for h2, k2 in cooc.most_common():
            if k2 < 0.3 * len(pos):
                break
            if not window_has(h2, (f0, f1), (r0, r1), anc):
                continue
            alt = [i for i in every[h2] if i not in into[v]]
            if not alt:
                if k2 < len(pos):
                    continue                     # absent from some positives: the intersection removes its cells
                insep = True
                if "--check" in sys.argv:
                    print("inseparable from", h2, f"({k2} of {len(pos)} positives)")
                break
            neg += rnd.sample(alt, min(20, len(alt)))
        if insep:
            st["a companion hop never seen without it"] += 1
            continue
        neg = list(dict.fromkeys(neg))[:nneg] + [i for i in rnd.sample(range(len(builds)), min(len(builds), 400))
                                                 if i not in into[v]][:100]
        bg = frozenset().union(*(inw(cells(builds[i][0])) for i in neg)) if neg else frozenset()
        halves = [pos[0::2], pos[1::2]]
        codes = [frozenset.intersection(*(inw(cells(builds[i][0])) for i in h)) - bg for h in halves]
        if codes[0] != codes[1]:
            st["halves disagree"] += 1
            if "--check" in a:
                print("halves:", sorted(codes[0]), sorted(codes[1]))
            continue
        if not codes[0]:
            st["empty code"] += 1
            continue
        if not local(codes[0], anc, edge):
            st["cells not within one LAB area (another hop's)"] += 1
            continue
        res[f"{u}->{v}"] = {"cells": sorted(map(list, codes[0])), "pos": len(pos), "neg": len(neg)}
        st["accepted"] += 1
        if "--check" in a:
            print(f"{u}->{v}: code (frame, row) {sorted(codes[0])} from {len(pos)} builds, {len(neg)} negatives")
        if n_ % 50 == 0:
            print(f"  {n_}/{len(want)} {dict(st)}", flush=True)
    if "--check" not in a:
        dst = a[a.index("--out") + 1] if "--out" in a else os.path.join(OUT, "measured_iopath.json")
        json.dump(res, open(dst, "w"), separators=(",", ":"))
    print(f"long-wire hops: {dict(st)} -> out/measured_iopath.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

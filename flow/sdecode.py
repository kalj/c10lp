#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Decoder (goal C, R5), step 2: explain a bitstream with the strict switch set.

The candidates are exactly the switches a strict design may use: every routing pip of the strict chip database
(nextpnr/c10lp_arch_gen.py tile_pips with certify.Strict, made absolute) with its accepted code, plus the pin path
library's certifiable hops.  For a bitstream, a switch is "on" when every cell of its code is set (against the
all-zero design); per destination wire the candidate with the most cells wins (a code inside another is the same
mux's shared part), two incomparable ones are ambiguous.  Set cells are then sorted into:
  routing    explained by the chosen switches
  le         inside a LAB's LE frames (LUT masks, LE modes: a later step)
  other      periphery, memory / multiplier / clock columns, I/O row: not decoded here
  unknown    in a LAB's routing area and explained by nothing (should be empty for a certified file)
With --top TOP, the decoded switches are compared with the design's routed hops (certify.grade).

  sdecode.py build                   the candidate cache (out/strict_switches.json; ~5 min, parallel)
  sdecode.py RBF [--top TOP]
"""
from __future__ import annotations

import collections
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
CACHE = os.path.join(OUT, "strict_switches.json")


def _tile(xy):
    import strictgap as SG
    out = []
    try:
        pips = SG.A.tile_pips(SG.m, SG.dw, SG.nb, *xy, st=SG.st)
    except Exception:                                    # noqa: BLE001
        return []
    for s, d in pips:
        u, v = SG.absn(s, *xy), SG.absn(d, *xy)
        if u and v and u != v:
            b = SG.m.bits(u, v)
            if b:
                out.append((u, v, [list(c) for c in b]))
    return out


def build() -> int:
    os.chdir(HERE)
    import strictgap as SG
    S = SG.S
    labs = sorted(SG.labs)
    sw = {}
    with ProcessPoolExecutor(int(os.environ.get("JOBS", "8"))) as ex:
        for lst in ex.map(_tile, labs, chunksize=8):
            for u, v, b in lst:
                sw[f"{u}->{v}"] = b
    n_lab = len(sw)
    # the pin path library's certifiable hops (the strict database offers only those paths)
    d = json.load(open(os.path.join(OUT, "iopaths.json")))
    for sec in ("input", "output"):
        for key, path in d[sec].items():
            nodes = path if sec == "input" else [key] + path
            hops = [(a, b) for a, b in zip(nodes, nodes[1:]) if S.parse(a) and S.parse(b) and a != b
                    and not a.startswith(("IOPAD", "IOIBUF"))]
            if all(not SG.st.status(a, b).startswith("not") for a, b in hops):
                for a, b in hops:
                    bb = SG.m.bits(a, b)
                    if bb:
                        sw[f"{a}->{b}"] = [list(c) for c in bb]
    json.dump(sw, open(CACHE, "w"), separators=(",", ":"))
    print(f"{len(sw)} strict switches ({n_lab} LAB pips, {len(sw) - n_lab} more from pin paths) -> {CACHE}")
    return 0


class Decoder:
    def __init__(self):
        import basegen as B
        self.sw = {tuple(k.split("->")): frozenset(map(tuple, v)) for k, v in json.load(open(CACHE)).items()}
        self.zero = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
        self.anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
        self.byfirst = collections.defaultdict(list)     # a cell -> the switches whose code contains it
        for k, c in self.sw.items():
            for cell in c:
                self.byfirst[cell].append(k)

    def cells(self, rbf: bytes) -> set:
        out = set()
        for o in range(32, min(len(rbf), len(self.zero))):
            d = rbf[o] & ~self.zero[o]
            if d:
                f, i = divmod(o - 32, 255)
                if i >= 253:                             # the frame's CRC-16 (bytes 253-254), not configuration
                    continue
                for p in range(8):
                    if d >> p & 1:
                        out.add((f, i, p))
        return out

    def zone(self, c):
        """'le' / 'routing' / 'other' for a cell: by the nearest LAB anchor's frames and rows."""
        import lutpos
        f, i, p = c
        row = i + lutpos.PLANE_START[p]
        best = None
        for (x, y), (f0, l0) in self.anc.items():
            if -22 <= f - f0 <= 26 and -69 < row - l0 <= 3:
                best = (f - f0)
                if -12 <= best <= 11:
                    return "le"
        return "routing" if best is not None else "other"

    def decode(self, rbf: bytes) -> dict:
        s = self.cells(rbf)
        cand = {k for c in s for k in self.byfirst.get(c, ()) if self.sw[k] <= s}
        bydst = collections.defaultdict(list)
        for u, v in cand:
            bydst[v].append(((u, v), self.sw[(u, v)]))
        chosen, amb = {}, {}
        for v, cs in bydst.items():
            top = [c for c in cs if not any(c[1] < d[1] for d in cs)]
            if len({c[1] for c in top}) == 1:
                chosen[top[0][0]] = top[0][1]
            else:
                amb[v] = sorted(k for k, _c in top)
        explained = frozenset().union(*chosen.values()) if chosen else frozenset()
        cat = collections.Counter()
        unknown = []
        for c in s:
            if c in explained:
                cat["routing"] += 1
                continue
            z = self.zone(c)
            if z == "routing":
                unknown.append(c)
            cat[z if z != "routing" else "unknown"] += 1
        return {"switches": chosen, "ambiguous": amb, "cells": cat, "unknown": sorted(unknown)}


def main() -> int:
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "build":
        return build()
    os.chdir(HERE)
    d = Decoder()
    r = d.decode(open(a[0], "rb").read())
    print(f"{len(r['switches'])} switches decoded, {len(r['ambiguous'])} ambiguous destinations; cells: {dict(r['cells'])}")
    if r["unknown"]:
        print("  unknown cells (routing area, explained by nothing):", r["unknown"][:12])
    if "--top" in a:
        import certify
        import switchmodel as S
        g = certify.grade(a[a.index("--top") + 1], S.Model())
        routed = {h for h in g["hops"] if h in d.sw}
        dec = set(r["switches"])
        print(f"  routed hops with a strict switch: {len(routed)}; decoded: {len(dec)}; both: {len(routed & dec)}")
        for h in sorted(routed - dec)[:6]:
            print("    routed, not decoded:", h, "| ambiguous" if h[1] in r["ambiguous"] else "")
        for h in sorted(dec - routed)[:6]:
            print("    decoded, not routed:", h)
    return 0


if __name__ == "__main__":
    sys.exit(main())

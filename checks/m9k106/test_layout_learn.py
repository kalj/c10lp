#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Seeded controls for layout_learn.py (#106), on a synthetic block with a scrambled layout."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout_learn as L  # noqa: E402

W, D, N = 9, 64, 48
rnd = random.Random(106)
ok = True


def layout(f0):
    cells = [(f0 + f, 100 + i, p) for f in range(12) for i in range(8) for p in range(8)][:W * D]
    r = random.Random(7)
    r.shuffle(cells)
    return {divmod(k, W): cells[k] for k in range(W * D)}


FIXED = [(3, 5, 1), (4, 5, 1)]


def builds(site, lay, n=N, stuck=None, extra=None, invert=()):
    out = []
    for i in range(n):
        v = rnd.getrandbits(W * D)
        bits = [list(lay[divmod(k, W)]) for k in range(W * D)
                if ((v >> k) & 1) ^ (divmod(k, W) in invert) and divmod(k, W) != stuck]
        bits += [[site_f + f, i_, p] for (f, i_, p) in FIXED for site_f in [min(c[0] for c in lay.values())]]
        if extra and rnd.random() < 0.5:
            bits.append(list(extra))
        out.append({"build": f"{site}_{i}", "site": site, "layout": "x9", "width": W, "depth": D,
                    "contents": f"{v:x}", "bits": bits})
    return out


def table(site, lay):
    return [{"site": site, "width": W, "depth": D, "addr": a, "bit": b, "cell": list(c)} for (a, b), c in lay.items()]


def compact(site, lay):
    return [{"site": site, "layout": [W, D], "cells": [list(lay[divmod(k, W)]) for k in range(W * D)]}]


def check(name, cond, got=""):
    global ok
    print(("ok: " if cond else "FAIL: ") + name + ("" if cond else f" ({got})"))
    ok &= bool(cond)


la = layout(1000)
r = L.run(builds("X13_Y10", la), table("X13_Y10", la))
c = r["counts"]
check("a scrambled layout is learned completely and equals the table",
      c["learned logical bits"] == W * D and not any(c.get(k) for k in ("L1 no cell", "L3 unexplained", "T1 table differs",
                                                                         "T3 table lacks", "L4 ambiguous")), c)
check("the fixed cells are listed", len(r["groups"][f"X13_Y10 | {W}x{D}"]["fixed"]) == 2)
t = table("X13_Y10", la)
t[5]["cell"], t[77]["cell"] = t[77]["cell"], t[5]["cell"]
c = L.run(builds("X13_Y10", la), t)["counts"]
check("two logical bits swapped in the table: T1 = 2", c["T1 table differs"] == 2, c)
c = L.run(builds("X13_Y10", la), table("X13_Y10", la)[:-3])["counts"]
check("three entries missing from the table: T3 = 3", c["T3 table lacks"] == 3, c)
c = L.run(builds("X13_Y10", la, stuck=(7, 3)))["counts"]
check("a logical bit that never reaches the bitstream: L1", c["L1 no cell"] == 1, c)
c = L.run(builds("X13_Y10", la, extra=(999, 1, 1)))["counts"]
check("a cell that varies and is no logical bit: L3", c["L3 unexplained"] == 1, c)
r = L.run(builds("X13_Y10", la, invert={(2, 2)}))
check("a bit stored inverted is learned and marked", r["groups"][f"X13_Y10 | {W}x{D}"]["stored inverted"] == 1
      and not r["counts"].get("L1 no cell"), r["counts"])
c = L.run(builds("X13_Y10", la, n=6))["counts"]
check("six builds: ambiguous, no guess, no false L1 / L3", c["L4 ambiguous"] > 400 and not c.get("L1 no cell")
      and not c.get("L3 unexplained") and c["learned logical bits"] < W * D, c)
lb = layout(2500)
r = L.run(builds("X13_Y10", la) + builds("X25_Y20", lb))
check("the same layout translated to a second site: no P1", r["counts"]["P1 site pairs whose layouts are not a translation"] == 0, r["P1"])
lc = dict(lb)
k1, k2 = (1, 1), (9, 4)
lc[k1], lc[k2] = lc[k2], lc[k1]
r = L.run(builds("X13_Y10", la) + builds("X25_Y20", lc))
check("a second site with two bits placed differently: P1 names it",
      r["counts"]["P1 site pairs whose layouts are not a translation"] == 1 and r["P1"][0]["logical bits placed differently"] == 2, r["P1"])
c = L.run(builds("X13_Y10", la), compact("X13_Y10", la))["counts"]
check("the compact table format (cells in logical order) agrees too", c["learned logical bits"] == W * D and not c.get("T1 table differs")
      and not c.get("T3 table lacks"), c)
s1 = L.run([], compact("X13_Y10", la) + compact("X25_Y20", lb) + compact("X13_Y4", lc))["S1"][f"{W}x{D}"]
check("table only: the site whose layout is no translation of the others is named",
      s1["shapes"] == 2 and s1["sites off the commonest shape"] == ["X13_Y4"], s1)
L.FORMAT.update({253, 254})
r = L.run(builds("X13_Y10", la, extra=(999, 253, 1)))
g = r["groups"][f"X13_Y10 | {W}x{D}"]
check("a varying cell at a format index is counted apart, not as L3", not r["counts"].get("L3 unexplained") and len(g["format cells"]) == 1, r["counts"])
c = L.run(builds("X13_Y10", la, extra=(999, 7, 1)))["counts"]
check("... and a varying cell elsewhere is still L3", c["L3 unexplained"] == 1, c)
L.FORMAT.clear()
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

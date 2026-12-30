#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106 (F2): the M9K contents layout, learned from builds alone and compared with the main flow's table.
Independent track: imports nothing from the main flow.  It runs where the builds are; only its findings leave.

  layout_learn.py BUILDS.jsonl[.gz] [--table LAYOUT.jsonl[.gz]] [--out findings.json]

BUILDS, one JSON line per Quartus build of a memory with KNOWN random contents, everything else held fixed per group:
  {"build": "name", "site": "X13_Y10", "layout": "x9 (9x1024)", "width": 9, "depth": 1024,
   "contents": "<hex, depth*width bits, logical bit a*width+b is bit number a*width+b of the integer>",
   "bits": [[frame, index, plane], ...]}          the bits set in the build inside the block's frames (raw)
A group is (site, width, depth); the "layout" text is not used.  LAYOUT (optional, exported from the main flow's
table by mapping/m9klayout_export.py), one line per (site, layout), cells in logical order (index a * width + b):
  {"site": "X13_Y4", "layout": [width, depth], "cells": [[frame, index, plane], ...]}
(the per-bit form {"site", "width", "depth", "addr", "bit", "cell"} is read too).
--format-index I,J,...: cell indices that hold the frame format, not memory state (the frames' check bytes, 253 and
254 on this chip: they change with any contents).  Varying cells there are counted as "format cells" and are no L3.
A logical bit whose learned cell or table cell lies at such an index is still reported (L6 / T1): contents never
live in a check byte.
--table-only: no builds; report S1, the sites whose table layout is not a translation of the commonest one, per
layout: the sites that C1's builds must include.

Per group, with N builds: the signature of a cell is the set of builds where it is set; the signature of a logical
bit is the set of builds whose contents have it 1.  A cell stores a logical bit when the signatures are equal (or
complementary: stored inverted).  With random contents two logical bits share a signature with probability 2^-N, so
N >= 40 makes the 9,216 signatures distinct; fewer builds give "ambiguous", never a guess.

Findings (exit 1 on any of L1, L3, T1, T3):
  L1 no cell          an exercised logical bit (its signature is not constant) with no cell of that signature
  L2 several cells    a logical bit with more than one cell                                   (reported, not an error)
  L3 unexplained      a cell that varies over the builds and matches no logical bit: something besides the contents
                      changed, or the block holds state the model does not know
  L4 ambiguous        logical bits sharing a signature: too few builds, not measured
  L5 not exercised    logical bits that are 0 (or 1) in every build
  fixed               the cells set in every build (the mode and wiring bits of this layout at this site), listed
  T1 table differs    the table's cell for a logical bit is not the learned one
  T2 table unmeasured table entries whose logical bit is ambiguous or not exercised
  T3 table lacks      a learned logical bit the table has no entry for
Across sites of one layout: P1, the learned cell offsets relative to each site's first fixed cell differ between two
sites (the layout is not a translation: a position class, to be handled per site)."""
from __future__ import annotations

import collections
import gzip
import json
import sys


def opn(p):
    return gzip.open(p, "rt") if p.endswith(".gz") else open(p)


FORMAT = set()


def learn(builds):
    """builds of ONE group -> (map {(addr, bit): [cells]}, inverted set, findings dict)."""
    n = len(builds)
    full = (1 << n) - 1
    w, d = builds[0]["width"], builds[0]["depth"]
    csig = collections.defaultdict(int)
    for i, b in enumerate(builds):
        if (b["width"], b["depth"]) != (w, d):
            raise SystemExit(f"{b['build']}: width / depth differ inside a group")
        for c in b["bits"]:
            csig[tuple(c)] |= 1 << i
    ints = [int(b["contents"], 16) for b in builds]
    lsig = {}
    for k in range(w * d):
        s = 0
        for i, v in enumerate(ints):
            s |= ((v >> k) & 1) << i
        lsig[k] = s
    by_sig = collections.defaultdict(list)
    for k, s in lsig.items():
        by_sig[s].append(k)
    cells_by = collections.defaultdict(list)
    for c, s in csig.items():
        cells_by[s].append(c)
    f = collections.defaultdict(list)
    m, inv, used = {}, set(), set()
    for s, ks in by_sig.items():
        if s in (0, full):
            f["L5 not exercised"] += [divmod(k, w) for k in ks]
            continue
        if len(ks) > 1:
            f["L4 ambiguous"] += [divmod(k, w) for k in ks]
            continue
        k = ks[0]
        cs, cinv = cells_by.get(s, []), cells_by.get(full ^ s, [])
        if not cs and cinv:
            cs = cinv
            inv.add(divmod(k, w))
        if not cs:
            f["L1 no cell"].append(divmod(k, w))
            continue
        if len(cs) > 1:
            f["L2 several cells"].append([divmod(k, w), sorted(cs)])
        m[divmod(k, w)] = sorted(cs)
        used.update(cs)
    amb = {s for s, ks in by_sig.items() if len(ks) > 1}
    for c, s in csig.items():
        if s == full:
            f["fixed"].append(c)
        elif c not in used and s not in amb and (full ^ s) not in amb:
            f["format cells" if c[1] in FORMAT else "L3 unexplained"].append([c, bin(s).count("1")])
    for k, cs in m.items():
        if any(c[1] in FORMAT for c in cs):
            f["L6 learned at a format index"].append(k)
    return m, inv, {k: sorted(v) for k, v in f.items()}


def run(builds, table=()):
    groups = collections.defaultdict(list)
    for b in builds:
        groups[(b["site"], f'{b["width"]}x{b["depth"]}')].append(b)
    tab = collections.defaultdict(dict)
    for e in table:
        if "cells" in e:
            w, d = e["layout"]
            for k, c in enumerate(e["cells"]):
                tab[(e["site"], f"{w}x{d}")][divmod(k, w)] = tuple(c)
        else:
            tab[(e["site"], f'{e["width"]}x{e["depth"]}')][(e["addr"], e["bit"])] = tuple(e["cell"])
    out, cnt, rel = {}, collections.Counter(), collections.defaultdict(dict)
    for g, bl in sorted(groups.items()):
        m, inv, f = learn(bl)
        r = {"builds": len(bl), "learned logical bits": len(m), "stored inverted": len(inv), **f}
        if g in tab:
            t = tab[g]
            r["T1 table differs"] = sorted([list(k), list(t[k]), m[k]] for k in m if k in t and t[k] not in m[k])
            r["T3 table lacks"] = sorted(k for k in m if k not in t)
            r["T2 table unmeasured"] = len([k for k in t if k not in m])
        for k in ("L1 no cell", "L3 unexplained", "L4 ambiguous", "L5 not exercised", "T1 table differs", "T3 table lacks"):
            cnt[k] += len(r.get(k, []))
        cnt["groups"] += 1
        cnt["learned logical bits"] += len(m)
        out[f"{g[0]} | {g[1]}"] = r
        if m:
            f0 = min(c for cs in m.values() for c in cs)
            rel[g[1]][g[0]] = {k: tuple((c[0] - f0[0], c[1] - f0[1], c[2] - f0[2]) for c in cs) for k, cs in m.items()}
    p1 = []
    for lay, sites in rel.items():
        names = sorted(sites)
        for s in names[1:]:
            a, b = sites[names[0]], sites[s]
            dif = [k for k in a if k in b and a[k] != b[k]]
            if dif:
                p1.append({"layout": lay, "sites": [names[0], s], "logical bits placed differently": len(dif),
                           "first": [list(dif[0]), a[dif[0]], b[dif[0]]]})
    cnt["P1 site pairs whose layouts are not a translation"] = len(p1)
    return {"counts": dict(cnt), "P1": p1, "groups": out, "S1": table_shapes(tab)}


def table_shapes(tab):
    """Per layout: the table's sites grouped by relative shape (cells minus the site's first cell)."""
    shapes = collections.defaultdict(lambda: collections.defaultdict(list))
    for (site, lay), t in tab.items():
        ks = sorted(t)
        f0 = t[ks[0]]
        shapes[lay][hash(tuple((t[k][0] - f0[0], t[k][1] - f0[1], t[k][2] - f0[2]) for k in ks))].append(site)
    out = {}
    for lay, g in shapes.items():
        gs = sorted(g.values(), key=len, reverse=True)
        out[lay] = {"sites": sum(map(len, gs)), "shapes": len(gs), "sites off the commonest shape": sorted(sum(gs[1:], []))}
    return out


def main() -> int:
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    if "--format-index" in a:
        FORMAT.update(int(x) for x in a[a.index("--format-index") + 1].split(","))
    builds = []
    if "--table-only" not in a:
        with opn(a[0]) as f:
            builds = [json.loads(x) for x in f if x.strip()]
    table = []
    if "--table" in a:
        with opn(a[a.index("--table") + 1]) as f:
            table = [json.loads(x) for x in f if x.strip()]
    r = run(builds, table)
    for lay, e in sorted(r["S1"].items()):
        print(f"S1 table {lay}: {e['sites']} sites, {e['shapes']} shapes; off the commonest: {e['sites off the commonest shape']}")
    for k, v in r["counts"].items():
        print(f"{k}: {v}")
    if "--out" in a:
        json.dump(r, open(a[a.index("--out") + 1], "w"), default=list)
    c = r["counts"]
    return 1 if any(c.get(k) for k in ("L1 no cell", "L3 unexplained", "T1 table differs", "T3 table lacks")) else 0


if __name__ == "__main__":
    sys.exit(main())

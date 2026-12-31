#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106: which cells of an M9K block's band differ between used and unused blocks?

Independent of lib/m9kblock.py: it knows no table of the block.  Input is one JSON line per (build, block):
  {"site": [x, y], "used": true, "group": "9x512/global", "cells": [[frame, row], ...]}
"cells" are the SET bits of the band, relative to the block (frame - F[x], unrolled row - row origin of y), raw bits,
baseline NOT removed.  "group" is free text (layout / clock source); it only splits the report.

For every cell in the frame range it counts how often it is set in unused blocks and in used blocks, and reports
  fixed     set in all blocks, used or not            (not configuration)
  config    set in >= --hi of one side and <= --lo of the other   (the reader must name it)
  mixed     anything else that differs by more than --delta between the sides (routes, ports, contents: listed)
A cell the reader's table lacks and this lists as config is a miss.  --known FILE: JSON list of [frame, row] the reader
names; config cells outside it are printed as MISSED and the exit code is 1.

  strip_diff.py RECORDS.jsonl[.gz] [--frames -24 -12] [--known FILE] [--hi 0.99] [--lo 0.01] [--delta 0.05] [--json OUT]
  strip_diff.py --selftest
"""
import collections
import gzip
import json
import sys


def scan(recs, f0, f1, hi=0.99, lo=0.01, delta=0.05):
    n = collections.Counter()
    cnt = {True: collections.Counter(), False: collections.Counter()}
    sites = {True: collections.defaultdict(set), False: collections.defaultdict(set)}
    for r in recs:
        u = bool(r["used"])
        n[u] += 1
        for f, y in {(int(c[0]), int(c[1])) for c in r["cells"]}:
            if f0 <= f <= f1:
                cnt[u][(f, y)] += 1
                sites[u][(f, y)].add(tuple(r["site"]))
    out = {"blocks": {"used": n[True], "unused": n[False]}, "fixed": [], "config": [], "mixed": []}
    if not n[True] or not n[False]:
        raise SystemExit("need both used and unused blocks")
    for c in sorted(set(cnt[True]) | set(cnt[False])):
        ru, rn = cnt[True][c] / n[True], cnt[False][c] / n[False]
        e = {"cell": list(c), "used": round(ru, 4), "unused": round(rn, 4),
             "sites used": len(sites[True][c]), "sites unused": len(sites[False][c])}
        if ru >= hi and rn >= hi:
            out["fixed"].append(e)
        elif (ru >= hi and rn <= lo) or (rn >= hi and ru <= lo):
            out["config"].append(e)
        elif abs(ru - rn) > delta:
            out["mixed"].append(e)
    return out


def selftest():
    import random
    rnd = random.Random(1)
    recs = []
    for i in range(400):
        used = i % 2 == 0
        cells = [[-14, -34], [-13, -34]]                       # fixed
        if not used:
            cells.append([-13, -29])                           # clear when used
        if used:
            cells.append([-15, -40])                           # set when used
        if used and rnd.random() < 0.5:
            cells.append([-14, -10])                           # a port cell: mixed
        if rnd.random() < 0.02:
            cells.append([-12, -3])                            # noise on both sides
        cells.append([-30, 0])                                 # outside the range
        recs.append({"site": [13, 1 + i % 28], "used": used, "cells": cells})
    r = scan(recs, -16, -12)
    ok = True

    def check(name, cond):
        nonlocal ok
        ok &= bool(cond)
        print(("ok:   " if cond else "FAIL: ") + name)
    cfg = {tuple(e["cell"]) for e in r["config"]}
    check("the cell cleared by use and the cell set by use are config", cfg == {(-13, -29), (-15, -40)})
    check("the two always-set cells are fixed", {tuple(e["cell"]) for e in r["fixed"]} == {(-14, -34), (-13, -34)})
    check("the port cell is mixed, the noise cell and the out-of-range cell are in no list",
          {tuple(e["cell"]) for e in r["mixed"]} == {(-14, -10)})
    check("a cell missing from the known list is a miss", sorted(cfg - {(-13, -29)}) == [(-15, -40)])
    r2 = scan([dict(x, cells=[c for c in x["cells"] if c != [-13, -29] or x["site"][1] != 6]) for x in recs], -16, -12)
    check("a config cell absent at one site (1 of 14 unused) is no longer 'config' at 0.99 but still listed as mixed",
          (-13, -29) in {tuple(e["cell"]) for e in r2["mixed"]})
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


def main():
    a = sys.argv[1:]
    if "--selftest" in a:
        return selftest()

    def opt(k, d, n=1):
        if k in a:
            i = a.index(k)
            return a[i + 1] if n == 1 else a[i + 1:i + 1 + n]
        return d
    f0, f1 = map(int, opt("--frames", ["-24", "-12"], 2))
    op = gzip.open if a[0].endswith(".gz") else open
    recs = [json.loads(line) for line in op(a[0], "rt") if line.strip()]
    r = scan(recs, f0, f1, float(opt("--hi", 0.99)), float(opt("--lo", 0.01)), float(opt("--delta", 0.05)))
    by = collections.defaultdict(list)
    for x in recs:
        by[x.get("group", "")].append(x)
    if len(by) > 1:                                             # per group against ALL unused blocks
        unused = [x for x in recs if not x["used"]]
        r["per group"] = {}
        for g, xs in sorted(by.items()):
            us = [x for x in xs if x["used"]]
            if us and unused:
                rg = scan(us + unused, f0, f1)
                r["per group"][g] = {"blocks": rg["blocks"], "config": rg["config"]}
    known = None
    if "--known" in a:
        known = {tuple(c) for c in json.load(open(opt("--known", None)))}
    cfg = {tuple(e["cell"]) for e in r["config"]}
    for g in r.get("per group", {}).values():
        cfg |= {tuple(e["cell"]) for e in g["config"]}
    missed = sorted(cfg - known) if known is not None else []
    r["missed"] = [list(c) for c in missed]
    print(f"blocks: {r['blocks']}; frames {f0}..{f1}: fixed {len(r['fixed'])}, config {len(cfg)} "
          f"(with per-group ones), mixed {len(r['mixed'])}" + (f"; MISSED by the known list: {missed}" if known is not None else ""))
    for e in r["config"]:
        print("  config", e)
    if "--json" in a:
        json.dump(r, open(opt("--json", None), "w"), indent=0)
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())

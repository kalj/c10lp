#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Static bit-ownership check of the feature-bit table (#77).  Independent track: reads only the exported table
(export_bits.py's JSON lines: pip, bits, status), imports nothing from the main flow.

Model (README glossary): a mux is all the PIPs into one destination wire; a PIP's feature bits turn it on.  So:

  S1 shared-bit   one bit is a feature bit of PIPs into two different destination wires.  A bit sits in one mux;
                  a claim from a second mux is wrong for one of them (or names one wire twice).  ERROR when at
                  least two of the destinations have a certified PIP on that bit, else a note.
  S2 same-code    two PIPs from different sources into one destination have exactly the same bits: the decoder
                  cannot tell them apart.  ERROR when at least two are certified, WARNING when one is.
  S3 contained    a PIP's bits are a proper subset of a sibling's (same destination).  Counted, not an error: a
                  two-level mux can look like this; the decoder must take the largest match.
  S4 odd-count    a PIP whose number of bits differs from at least 90% of the PIPs with the same signature (source
                  type and index, destination type and index, offset) over >= 20 positions.  WARNING: a candidate
                  for a missing or an extra bit at that position.

  own_static.py TABLE.jsonl.gz [--out findings.json]      exit 1 if any ERROR
"""
from __future__ import annotations

import collections
import gzip
import json
import re
import sys

W = re.compile(r"^([A-Z0-9_]+?)_X(\d+)_Y(\d+)_N\d+_I(\d+)$")


def load(path):
    op = gzip.open if path.endswith(".gz") else open
    out = []
    with op(path, "rt") as f:
        for line in f:
            e = json.loads(line)
            if e.get("bits"):
                out.append((e["pip"], frozenset(tuple(b) for b in e["bits"]), not e["status"].startswith("not")))
    return out


def signature(pip):
    u, v = pip.split("->")
    a, b = W.match(u), W.match(v)
    if not (a and b):
        return None
    return (a[1], int(a[4]), b[1], int(b[4]), int(b[2]) - int(a[2]), int(b[3]) - int(a[3]))


def check(table):
    """table: [(pip, frozenset(bits), certified)] -> {"errors": [...], "warnings": [...], "counts": {...}}"""
    err, warn, cnt = [], [], collections.Counter()
    own = collections.defaultdict(list)
    mux = collections.defaultdict(list)
    for p, b, c in table:
        v = p.split("->")[1]
        mux[v].append((p, b, c))
        for x in b:
            own[x].append((p, v, c))
    cnt["PIPs with bits"] = len(table)
    cnt["certified"] = sum(c for _, _, c in table)
    cnt["bits"] = len(own)
    cnt["muxes"] = len(mux)
    for x, lst in sorted(own.items()):
        dests = {v for _, v, _ in lst}
        if len(dests) < 2:
            continue
        cd = {v for _, v, c in lst if c}
        cnt["S1 bits claimed from two destinations"] += 1
        if len(cd) >= 2:
            err.append({"rule": "S1 shared-bit", "bit": list(x),
                        "pips": [{"pip": p, "certified": c} for p, _, c in sorted(lst)]})
        elif len(cd) == 1:
            cnt["S1 with one certified destination (note)"] += 1
    for v, lst in mux.items():
        by = collections.defaultdict(list)
        for p, b, c in lst:
            by[b].append((p, c))
        for b, ps in by.items():
            if len(ps) > 1:
                nc = sum(c for _, c in ps)
                rec = {"rule": "S2 same-code", "destination": v, "bits": sorted(map(list, b)),
                       "pips": [{"pip": p, "certified": c} for p, c in sorted(ps)]}
                if nc >= 2:
                    err.append(rec)
                elif nc == 1:
                    warn.append(rec)
                else:
                    cnt["S2 with no certified PIP (note)"] += 1
        codes = list(by)
        if len(codes) <= 80:
            for a in codes:
                if any(a < b for b in codes):
                    cnt["S3 PIPs contained in a sibling"] += len(by[a])
                    cnt["S3 certified"] += sum(c for _, c in by[a])
    sig = collections.defaultdict(list)
    for p, b, c in table:
        s = signature(p)
        if s:
            sig[s].append((p, len(b), c))
    for s, lst in sig.items():
        if len(lst) < 20:
            continue
        n, k = collections.Counter(x for _, x, _ in lst).most_common(1)[0]
        if k < len(lst) and k >= 0.9 * len(lst):
            for p, x, c in lst:
                if x != n:
                    warn.append({"rule": "S4 odd-count", "pip": p, "certified": c, "bits": x, "usual": n, "positions": len(lst)})
    cnt["errors"] = len(err)
    cnt["warnings"] = len(warn)
    return {"errors": err, "warnings": warn, "counts": dict(cnt)}


def main() -> int:
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    r = check(load(a[0]))
    for k, v in r["counts"].items():
        print(f"{k}: {v}")
    c = collections.Counter(e["rule"] for e in r["errors"])
    w = collections.Counter((e["rule"], e.get("certified", True)) for e in r["warnings"])
    print("errors by rule:", dict(c))
    print("warnings by rule (certified?):", {f"{k[0]} / {'certified' if k[1] else 'not certified'}": v for k, v in w.items()})
    if "--out" in a:
        json.dump(r, open(a[a.index("--out") + 1], "w"), indent=1)
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#71 (Kepler, point 3): a static check for LOCAL_INTERCONNECT (line) muxes, which #60's mux rule (muxcheck.py) skips,
calibrated with seeded faults before any line mux enters the model.

The make-up of a line mux, from the certified ones (2026-12-20: 33,289 muxes with >= 4 coded inputs): codes of 1 or 2
cells; all cells of a mux in a block of at most 4 frames x 2 rows (33,211 of them 2-3 frames x 1 row); two-cell codes
mostly share both cells with siblings (group cells).  Rule, per target with >= 4 coded inputs:
  - "too many cells": a code of more than 2 cells;
  - "outside the block": a cell more than 1 frame / 1 row outside the box of the cells >= 2 inputs share;
  - "not distinct": two inputs with the same code.  (A 1-cell code inside a sibling's 2-cell code is the line mux's
    normal make-up: one input per group is selected by the group cell alone, 79,495 certified codes; a first version
    that refused subsets refused all of them.)
Calibration: the rule must refuse nothing on the certified line muxes (except what is listed as a finding); then faults
are seeded into certified muxes and the catch rate is reported per fault kind:
  - drop: remove one cell of a 2-cell code;
  - neighbour: replace one cell with a cell of the next line's mux in the same LAB;
  - far: move one cell by 2-6 frames or 1-3 rows;
  - swap: exchange two inputs' codes (not detectable statically by construction: reported as a known blind spot).

  linecheck.py [--codes FILE] [--seed S]     FILE: accepted keys (default out/measured_classsolve_accepted.json)
      -> out/linecheck.json and a summary
"""
from __future__ import annotations

import collections
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def check(codes: dict) -> dict:
    """codes: input -> frozenset of (frame, row) cells relative to the target's anchor.  -> input -> reason (refused)."""
    bad = {}
    if len(codes) < 4:
        return bad
    # v3 (2026-12-21): the block is the mux's own shape, at most 4 frames x 2 rows (offsets 0-3 / 0-1: 33,283 of the
    # 33,289 certified line muxes); an input is outside when its cells stretch its siblings' span beyond that.  (v2 took
    # the box of the cells two inputs share: with one shared cell it shrank to one frame and refused 1,448 codes of
    # 4-frame muxes, rule shape rather than faults.)
    for u, cs in codes.items():
        if len(cs) > 2:
            bad[u] = "too many cells"
            continue
        rest = [c for w, c2 in codes.items() if w != u for c in c2]
        allc = rest + list(cs)
        fs, rs = [c[0] for c in allc], [c[1] for c in allc]
        if (max(fs) - min(fs) > 3 or max(rs) - min(rs) > 1) and \
                (max(c[0] for c in rest) - min(c[0] for c in rest) <= 3 and max(c[1] for c in rest) - min(c[1] for c in rest) <= 1):
            bad[u] = "outside the block"
    items = list(codes.items())
    for i, (u, a) in enumerate(items):
        for w, b in items[i + 1:]:
            if a == b:
                bad.setdefault(u, "not distinct")
    return bad


def muxes(accfile: str, prefix: str = "LOCAL_INTERCONNECT") -> dict:
    import basegen as B
    import classsolve as CS
    import muxanalyse as MA
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    acc = json.load(open(accfile))
    ins = collections.defaultdict(list)
    for h in json.load(open(os.path.join(OUT, "strict_switches_goald.json"))):
        a, b = h.split("->")
        if b.startswith(prefix):
            ins[b].append(a)
    out = {}
    for v, us in ins.items():
        codes = {}
        for u in us:
            k = CS.key_of(u, v, anc, MA)
            ks = "|".join(map(str, k)) if k else None
            if ks in acc:
                codes[u] = frozenset(map(tuple, acc[ks]["code"]))
        if len(codes) >= 4:
            out[v] = codes
    return out


def main() -> int:
    accfile = sys.argv[sys.argv.index("--codes") + 1] if "--codes" in sys.argv else \
        os.path.join(OUT, "measured_classsolve_accepted.json")
    rnd = random.Random(int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else 71)
    M = muxes(accfile)
    clean = {v: check(c) for v, c in M.items()}
    refused = {f"{u}->{v}": r for v, b in clean.items() for u, r in b.items()}
    print(f"{len(M)} certified line muxes with >= 4 coded inputs; refused inputs: {len(refused)} "
          f"{collections.Counter(refused.values())}")
    # seeded faults, only in muxes the rule leaves clean
    ok_mux = [v for v, b in clean.items() if not b]
    by_lab = collections.defaultdict(list)
    for v in M:
        by_lab[v.rsplit("_N0_I", 1)[0]].append(v)
    res = collections.defaultdict(collections.Counter)
    for _ in range(4000):
        v = rnd.choice(ok_mux)
        codes = dict(M[v])
        u = rnd.choice(sorted(codes))
        cs = set(codes[u])
        kind = rnd.choice(["drop", "neighbour", "far", "swap"])
        if kind == "drop":
            if len(cs) < 2:
                continue
            cs.discard(rnd.choice(sorted(cs)))
        elif kind == "neighbour":
            nb = [w for w in by_lab[v.rsplit("_N0_I", 1)[0]] if w != v]
            if not nb:
                continue
            other = M[rnd.choice(nb)]
            pool = sorted({c for c2 in other.values() for c in c2} - {c for c2 in codes.values() for c in c2})
            if not pool:
                continue
            cs.discard(rnd.choice(sorted(cs)))
            cs.add(rnd.choice(pool))
        elif kind == "far":
            f, r = rnd.choice(sorted(cs))
            cs.discard((f, r))
            cs.add((f + rnd.choice([-1, 1]) * rnd.randint(2, 6), r) if rnd.random() < 0.5 else
                   (f, r + rnd.choice([-1, 1]) * rnd.randint(1, 3)))
        else:
            w = rnd.choice([x for x in sorted(codes) if x != u])
            codes[u], codes[w] = codes[w], codes[u]
            res[kind]["caught" if check(codes) else "missed"] += 1
            continue
        codes[u] = frozenset(cs)
        res[kind]["caught" if u in check(codes) or check(codes) else "missed"] += 1
    for k, c in sorted(res.items()):
        n = c["caught"] + c["missed"]
        print(f"  seeded '{k}': caught {c['caught']} of {n} ({100 * c['caught'] / max(n, 1):.1f}%)")
    json.dump({"refused on certified": refused, "seeded": {k: dict(c) for k, c in res.items()}},
              open(os.path.join(OUT, "linecheck.json"), "w"), indent=0, sort_keys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Legality evidence per hop kind: which switches exist where (verification plan V1, certify.py).

Key evidence (corpusledger.py) says which cells a hop sets where it was used; it doesn't say the switch exists at a
new position.  rd1824 (2026-12-01): a C4 -> C4 hop with a span of 2 rows was certified and Quartus refused it (RCF
error).  Legal hops: every hop of Quartus's corpus routes (out/corpus_hops.json) and of designs it honoured
(out/verified_hops.json).  Refused: the RCF errors and not-honoured hops in out/hopfix.json.  Per kind pair (e.g.
C4 -> C4), the coarsest candidate key that separates the two sets (no key both seen legal and refused) is kept; a hop
is backed when its key was seen legal.  For C4 -> C4 with a span of 2 rows, (source index, target index, Y mod 4)
separates 15 legal from 15 refused keys.

  legality.py        -> out/legality.json {kind pair: {"key": name, "legal": [...], "refused": [...]}}
"""
from __future__ import annotations

import collections
import json
import os
import re

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
OUT = os.path.join(HERE, "out")
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
# candidate keys, coarsest first: (name, function of (source node, target node) parsed)
CANDS = [
    ("i,i2,dx,dy", lambda a, b: (a[3], b[3], b[1] - a[1], b[2] - a[2])),
    ("i,i2,dx,dy,y4", lambda a, b: (a[3], b[3], b[1] - a[1], b[2] - a[2], a[2] % 4)),
    ("i,i2,dx,dy,y4,x2", lambda a, b: (a[3], b[3], b[1] - a[1], b[2] - a[2], a[2] % 4, a[1] % 2)),
    ("i,i2,dx,dy,y4,x8", lambda a, b: (a[3], b[3], b[1] - a[1], b[2] - a[2], a[2] % 4, a[1] % 8)),
    ("i,i2,dx,dy,xy4,x8", lambda a, b: (a[3], b[3], b[1] - a[1], b[2] - a[2], (a[1] + a[2]) % 4, a[1] % 8, a[2] % 4)),
]


def parse(n: str):
    m = NODE.match(n)
    return (m[1], int(m[2]), int(m[3]), int(m[4])) if m else None


def kindpair(u: str, v: str):
    a, b = parse(u), parse(v)
    return (f"{a[0]}->{b[0]}", a, b) if a and b else (None, None, None)


def keyof(name: str, u: str, v: str):
    _k, a, b = kindpair(u, v)
    f = dict(CANDS)[name]
    return repr(f(a, b))


def main() -> int:
    legal, refused = collections.defaultdict(set), collections.defaultdict(set)
    for f in ("corpus_hops.json", "verified_hops.json"):
        p = os.path.join(OUT, f)
        for h in (json.load(open(p)) if os.path.exists(p) else {}):
            k, a, b = kindpair(*h.split("->"))
            if k:
                legal[k].add((a, b))
    for h, e in json.load(open(os.path.join(OUT, "hopfix.json"))).items():
        if isinstance(e, dict) and e.get("refused") and "->" in h:
            k, a, b = kindpair(*h.split("->"))
            if k:
                refused[k].add((a, b))
    out = {}
    for k in sorted(set(legal) | set(refused)):
        for name, f in CANDS:
            ls = {repr(f(a, b)) for a, b in legal[k]}
            rs = {repr(f(a, b)) for a, b in refused[k]}
            if not ls & rs:
                out[k] = {"key": name, "legal": sorted(ls), "refused": sorted(rs)}
                break
        else:
            name, f = CANDS[-1]                          # no candidate separates: refused keys stay refused
            ls = {repr(f(a, b)) for a, b in legal[k]}
            rs = {repr(f(a, b)) for a, b in refused[k]}
            out[k] = {"key": name, "legal": sorted(ls - rs), "refused": sorted(rs), "unseparated": len(ls & rs)}
        e = out[k]
        print(f"{k:34s} key {e['key']:20s} legal {len(e['legal']):6d} refused {len(e['refused']):4d}"
              + (f"  UNSEPARATED {e['unseparated']}" if e.get("unseparated") else ""))
    json.dump(out, open(os.path.join(OUT, "legality.json"), "w"), separators=(",", ":"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

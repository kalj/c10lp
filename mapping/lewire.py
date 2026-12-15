#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Which R4 / C4 wire indices each source kind drives, per target start column and per target start row, in Quartus's
corpus (out/corpus_index.pkl).

certify.Strict uses it as a guard: a hop from an LE, R4 or C4 onto an R4 / C4 whose target index that source kind
never drives at that start column, or at that start row, in the corpus isn't certified by a rule or a class / solved
code (a direct measurement at the position still counts).  Why: at the die's edges the wire numbering differs (R4s
starting at X0 are driven as I68-I135; the driver rule offered I17-I33 and Quartus refused LE_BUFFER_X3_Y5_I12 ->
R4_X0_Y5_I25, issue #40); the same holds for R4 -> R4 rules and C4 -> R4 / C4 -> C4 class codes at the edges (Kepler,
issue #40: 1,823 r4r4 rule switches at the X0 edge, 79 C4 -> R4 onto X0, 384 C4 -> C4 at the top rows).

  lewire.py        -> out/le_wire_index.json {"col": {"LE_BUFFER|R4|0": [68, ...], ...}, "row": {...}}
"""
import collections
import json
import os
import pickle
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
W = re.compile(r"(R4|C4)_X(\d+)_Y(\d+)_N0_I(\d+)$")


def main() -> int:
    sys.path.insert(0, os.path.join(HERE, "mapping"))
    import classsolve as CS
    ix = CS.load_index()
    col, row = collections.defaultdict(set), collections.defaultdict(set)
    for hs in ix["hops"]:
        for u, v in hs:
            sk = u.split("_X")[0]
            m = W.match(v)
            if m and sk in ("LE_BUFFER", "R4", "C4"):
                col[f"{sk}|{m[1]}|{int(m[2])}"].add(int(m[4]))
                row[f"{sk}|{m[1]}|{int(m[3])}"].add(int(m[4]))
    res = {"col": {k: sorted(v) for k, v in sorted(col.items())}, "row": {k: sorted(v) for k, v in sorted(row.items())}}
    json.dump(res, open(os.path.join(OUT, "le_wire_index.json"), "w"), indent=0)
    print(f"{len(col)} (source, target, column) and {len(row)} (source, target, row) entries -> out/le_wire_index.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

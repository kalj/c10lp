#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Which R4 / C4 wire indices an LE drives, per wire kind and start column, in Quartus's corpus (out/corpus_index.pkl).

certify.Strict uses it as a guard (2026-12-13): an LE -> R4 / C4 hop whose target index no LE drives at that start
column in the corpus isn't certified by a rule or a class / solved code (a direct measurement at the position still
counts).  Why: at the die's edges the wire numbering differs (R4s starting at X0 are driven as I68-I135; the driver
rule offered I17-I33 there, and Quartus refused LE_BUFFER_X3_Y5_I12 -> R4_X0_Y5_I25 in goal D's spread batch), and
class codes generalised from interior columns offered R4 I16 at X38, where no LE drives an index above 15.

  lewire.py        -> out/le_wire_index.json {"R4|0": [68, 69, ...], ...}
"""
import collections
import json
import os
import pickle
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")


def main() -> int:
    ix = pickle.load(open(os.path.join(OUT, "corpus_index.pkl"), "rb"))
    used = collections.defaultdict(set)
    for hs in ix["hops"]:
        for u, v in hs:
            if u.startswith("LE_BUFFER"):
                m = re.match(r"(R4|C4)_X(\d+)_Y\d+_N0_I(\d+)$", v)
                if m:
                    used[f"{m[1]}|{int(m[2])}"].add(int(m[3]))
    res = {k: sorted(v) for k, v in sorted(used.items())}
    json.dump(res, open(os.path.join(OUT, "le_wire_index.json"), "w"), indent=0)
    print(f"{len(res)} (kind, start column) entries, {sum(map(len, res.values()))} driven indices -> out/le_wire_index.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

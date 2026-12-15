#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Path variety of the specimens of class keys with 1-2 switches on the die (#51, Kepler's refuting test): per key,
the distinct hops into u and out of v over its corpus specimens. One of each means every specimen reached the switch
the same way, so a neighbour's cells can't be told from the switch's own.

  fewdiv.py [SOLVED.json]   -> counts on stdout and out/fewdiv.json; with SOLVED (a measured_classsolve file), also
                               the counts for its keys carrying "die_positions" (solved under #51's rule)
"""
from __future__ import annotations

import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    import classsolve as CS
    CS._IX = CS._load()
    few = CS.fewpos()
    solved = set()
    if len(sys.argv) > 1:
        solved = {k for k, e in json.load(open(sys.argv[1])).items() if "die_positions" in e}
    b = lambda n: "0" if n == 0 else "1" if n == 1 else "2-3" if n <= 3 else "4+"
    dist, dist_s = collections.Counter(), collections.Counter()
    out = {}
    for ks in few:
        k = tuple(int(x) if x.lstrip("-").isdigit() else x for x in ks.split("|"))
        inst = CS._IX["keyed"].get(k, [])
        if len(inst) < 6:
            continue
        preds, succs, src, sink = CS.few_sides(k, inst)
        row = ("source" if src else b(len(preds)), "sink" if sink else b(len(succs)))
        dist[row] += 1
        if ks in solved:
            dist_s[row] += 1
        out[ks] = {"specimens": len(inst), "preds": len(preds), "succs": len(succs), "source": src, "sink": sink}
    json.dump(out, open(os.path.join(OUT, "fewdiv.json"), "w"), indent=0, sort_keys=True)
    print(f"few-position keys with >= 6 specimens: {len(out)}; (distinct hops into u, out of v): "
          f"{dict(sorted(dist.items()))}")
    if solved:
        print(f"of them solved under #51's rule ({len(solved)} keys): {dict(sorted(dist_s.items()))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

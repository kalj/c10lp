#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Class keys with fewer than 3 switches on the whole die (#51): their v positions, for the solver's position rule.

The solver requires >= 3 positions per key (review D4: a code resting on one position must not be applied at others).
A key with 1 or 2 switches on the die has no other positions: it may be solved when its specimens cover every one of
them (classsolve.solve_key, holdout.py).  Built from coverage's per-switch list of never-solved switches (a key is
listed there with all its die switches, since none is solved).

  fewpos.py   (needs out/coverage_unverified.json and out/coverage_keys.json)  -> out/fewpos_keys.json {key: [v, ...]}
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
    os.chdir(HERE)
    import classsolve as CS
    import muxanalyse as MA
    import strictgap as SG
    why = "never solved (too few specimens / positions)"
    hops = json.load(open(os.path.join(OUT, "coverage_unverified.json")))[why]
    count = json.load(open(os.path.join(OUT, "coverage_keys.json")))[why]          # key -> switches on the die
    vs = collections.defaultdict(set)
    for h in hops:
        u, v = h.split("->")
        k = CS.key_of(u, v, SG.st.anc, MA)
        if k:
            vs["|".join(map(str, k))].add(v)
    out = {k: sorted(s) for k, s in vs.items() if count.get(k, 99) < 3 and len(s) == count[k]}
    json.dump(out, open(os.path.join(OUT, "fewpos_keys.json"), "w"), indent=0, sort_keys=True)
    print(f"{len(out)} keys with 1-2 switches on the die ({sum(map(len, out.values()))} switches) -> out/fewpos_keys.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#63: how much of D1's unverified tail has a source wire that no build of the corpus index ever drove (no routed hop
into it, nothing in any build's 'into' set).  A forced build can't be planned through such a switch: Quartus can't be
asked to route into a wire whose drivers are unknown.

  undriven.py      -> out/undriven.json {bucket: [switches]} and counts (uses C10LP_INDEX / out/corpus_index.pkl)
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
    ix = CS.load_index()
    driven = set()
    for hs in ix["hops"]:
        for a, b in hs:
            driven.add(b)
    for xs in ix["intos"]:
        driven.update(xs)
    u = json.load(open(os.path.join(OUT, "coverage_unverified.json")))
    res, kinds = {}, collections.Counter()
    for bucket, sw in u.items():
        res[bucket] = sorted(h for h in sw if not h.startswith("LE_BUFFER") and h.split("->")[0] not in driven)
        kinds.update(h.split("->")[0].split("_X")[0] for h in res[bucket])
    json.dump(res, open(os.path.join(OUT, "undriven.json"), "w"), indent=0)
    print(f"{len(ix['names'])} builds indexed; unverified switches whose source wire was never driven:")
    for b, sw in u.items():
        print(f"  {b:45} {len(res[b]):6} of {len(sw):6}")
    print(f"  total {sum(len(v) for v in res.values())} of {sum(len(v) for v in u.values())}; by source kind "
          f"{dict(kinds.most_common(5))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

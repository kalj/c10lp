#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#59 step 1: every R24 / C16 hop Quartus has routed (back-annotated routes of the corpus designs, out/*_jobs.json, as
mapping/longwire.py reads them).  A routed hop exists: derived facts only.  rcffuzz's planner adds them as edges with
C10LP_FUZZ_LONG=out/longhops_seen.json, so forced fuzz builds can go through long wires.

  longseen.py   -> out/longhops_seen.json {"u->v": uses}
"""
from __future__ import annotations

import collections
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    import routes
    files = set()
    for f in sorted(glob.glob(os.path.join(OUT, "*_jobs.json"))):
        if "holdout" not in f and "m9k" not in f:
            files |= set(json.load(open(f)))
    hops = collections.Counter()
    for n in sorted(files):
        for rp in (os.path.join(OUT, n + ".route.json"), os.path.join(OUT, "builds", n + ".route.json")):
            if os.path.exists(rp):
                for a, b in routes.pips(json.load(open(rp))):
                    if a.startswith(("R24", "C16")) or b.startswith(("R24", "C16")):
                        hops[f"{a}->{b}"] += 1
                break
    json.dump(dict(sorted(hops.items())), open(os.path.join(OUT, "longhops_seen.json"), "w"), indent=0)
    print(f"{len(files)} designs: {len(hops)} distinct R24 / C16 hops, {sum(hops.values())} uses -> out/longhops_seen.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The producer of out/goald_exists.json, goal D's existence gate (certify: a solved class code certifies a switch only
at a position where that key's switch is shown to exist).

Merges any number of
  exist_routed.json files  (mapping/existtargets.py: solved switches routed in a machine's corpus index, by key / position)
  existence.json files     (mapping/existence.py: hops honoured when forced, "exists"; refusals are never added)
into {"by_key": {solved key: [[x, y], ...]}} (x, y: the target wire's LAB position).

  existgate.py FILE [FILE ...]          -> out/goald_exists.json and counts
"""
from __future__ import annotations

import json
import os
import sys

os.environ["C10LP_GOALD"] = "1"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]


def main() -> int:
    import classsolve as CS
    import muxanalyse as MA
    import strictgap as SG
    by = {}
    n_routed = n_forced = 0
    for f in sys.argv[1:]:
        d = json.load(open(f))
        for k, ps in d.get("by_key", {}).items():
            by.setdefault(k, set()).update(map(tuple, ps))
            n_routed += len(ps)
        for h in d.get("exists", []):
            u, v = h.split("->")
            k = CS.key_of(u, v, SG.st.anc, MA)
            if k:
                pv = CS.parse(v)
                by.setdefault("|".join(map(str, k)), set()).add((pv[1], pv[2]))
                n_forced += 1
    json.dump({"by_key": {k: sorted(map(list, ps)) for k, ps in sorted(by.items())}},
              open(os.path.join(HERE, "out", "goald_exists.json"), "w"), separators=(",", ":"))
    print(f"{len(by)} keys, {sum(len(p) for p in by.values())} key positions "
          f"({n_routed} from routed lists, {n_forced} from forced builds) -> out/goald_exists.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

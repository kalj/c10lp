#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#71 (Kepler's first step): in-degree per target wire over the whole die, from the hops Quartus is seen to use.

For every LAB routing wire (R4, C4, R24, C16, LOCAL_INTERCONNECT) the distinct sources that drive it in the committed
existence data (docs/goal_d/existence*: hops Quartus routed or accepted in a forced route), split by the target's kind
and position class (interior; die edge; next to the LAB grid's hole; next to a memory / multiplier column), and the
share of those hops the switch model holds.  The interior ceiling per kind (Kepler on #71: R4 12, C4 18, line 18) is
the multiplexer size; a wire below its ceiling has inputs not yet seen.

  indegree.py      -> out/indegree.json {kind: {class: {wires, sources: [median, p90, max], hops, in model}}} + table
"""
from __future__ import annotations

import collections
import glob
import gzip
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
KINDS = {"R4", "C4", "R24", "C16", "LE_BUFFER", "LOCAL_INTERCONNECT"}
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")


def pclass(x: int, y: int) -> str:
    if 1 <= x <= 10 and 13 <= y <= 21:
        return "hole"
    if x <= 1 or x >= 38 or y <= 1 or y >= 25:
        return "edge"
    if x in (12, 13, 14, 17, 18, 19, 24, 25, 26, 33, 34, 35):
        return "next to M9K / mult"
    return "interior"


def main() -> int:
    obs = set()
    for f in glob.glob(os.path.join(HERE, "docs", "goal_d", "existence*.json*")):
        obs |= set(json.load(gzip.open(f) if f.endswith(".gz") else open(f)).get("exists", []))
    model = set(json.load(open(os.path.join(OUT, "strict_switches_goald.json"))))
    for f in ("coverage_unverified.json",):
        p = os.path.join(OUT, f)
        if os.path.exists(p):
            model |= {h for v in json.load(open(p)).values() for h in v}
    srcs = collections.defaultdict(set)
    for h in obs:
        a, b = h.split("->")
        if a.split("_X")[0] in KINDS and b.split("_X")[0] in KINDS:
            srcs[b].add(a)
    res = collections.defaultdict(dict)
    rows = collections.defaultdict(lambda: {"n": [], "hops": 0, "in model": 0})
    for w, ss in srcs.items():
        m = NODE.match(w)
        if not m:
            continue
        k = (m[1], pclass(int(m[2]), int(m[3])))
        rows[k]["n"].append(len(ss))
        rows[k]["hops"] += len(ss)
        rows[k]["in model"] += sum(1 for s in ss if f"{s}->{w}" in model)
    print(f"{'target kind':20} {'class':20} {'wires':>7} {'sources med/p90/max':>20} {'hops':>9} {'in model':>9}")
    for (kind, cl), r in sorted(rows.items()):
        n = sorted(r["n"])
        st = [statistics.median(n), n[int(0.9 * (len(n) - 1))], n[-1]]
        res[kind][cl] = {"wires": len(n), "sources": st, "hops": r["hops"], "in model": r["in model"]}
        print(f"{kind:20} {cl:20} {len(n):7} {'/'.join(str(int(x)) for x in st):>20} {r['hops']:9} {r['in model']:9}")
    json.dump(res, open(os.path.join(OUT, "indegree.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

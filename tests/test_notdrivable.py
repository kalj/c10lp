#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#71 (Kepler): a standing check on out/d1_not_drivable.json ("not drivable on this package", #65).  No switch on it
may have a source wire that Quartus is seen to use: as the source or the target of any hop in the committed existence
data (docs/goal_d/existence*), local lines included.  Such a wire is driven, so the entry is wrong and must go back to
D1.  The check grows stricter as the corpus grows."""
import glob
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    p = os.path.join(HERE, "out", "d1_not_drivable.json")
    if not os.path.exists(p):
        print("no d1_not_drivable.json -> SKIP")
        return 0
    used = set()
    for f in glob.glob(os.path.join(HERE, "docs", "goal_d", "existence*.json*")):
        for h in json.load(gzip.open(f) if f.endswith(".gz") else open(f)).get("exists", []):
            a, b = h.split("->")
            used.add(a)
            used.add(b)
    sw = json.load(open(p))["switches"]
    bad = sorted({h.split("->")[0] for h in sw} & used)
    ok = not bad
    print(f"{len(sw)} 'not drivable' switches; source wires Quartus is seen to use: {len(bad)} {bad[:5]} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

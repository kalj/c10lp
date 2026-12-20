#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#72: certify's guard on interior codes at irregular positions (an end in X1-X10 Y13-Y21, or in row 0).  Goal C's rule
tier and the class-measurement tier must not certify a hop there that Quartus has never been seen to use, whatever the
holds say: the switches #72 found refused must be refused by the guard itself with their holds lifted."""
import glob
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]


def main() -> int:
    os.environ["C10LP_GOALD"] = "1"
    if not os.path.exists(os.path.join(HERE, "out", "strict_switches_goald.json")):
        print("no goal-D tables -> SKIP")
        return 0
    import certify
    import switchmodel as S
    ex, ref = set(), set()
    for f in glob.glob(os.path.join(HERE, "docs", "goal_d", "existence*.json*")):
        d = json.load(gzip.open(f) if f.endswith(".gz") else open(f))
        ex |= set(d.get("exists", []))
        ref |= set(d.get("refused", []))
    st = certify.Strict(S.Model())
    held = json.load(open(os.path.join(HERE, "out", "assoc_hold.json")))["held"]
    cases = sorted(h for h in held if h in ref and h not in ex)
    leak = []
    for h in cases:
        st.assoc_held.discard(h)
        s = st.status(*h.split("->"))
        if not s.startswith("not"):
            leak.append((h, s))
    ok = bool(cases) and not leak
    print(f"{len(cases)} held switches Quartus refuses, holds lifted: certified again {len(leak)} {leak[:3]} "
          f"-> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

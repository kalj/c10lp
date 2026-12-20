#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#72 (Kepler): a standing check that needs no build.  No switch that certify accepts (goal D) may be recorded as refused
by Quartus in a committed existence file (docs/goal_d/existence*) and as existing in none.  It would have caught #40,
#46, #72's six and its 45 at the time; run it after every merge and every existence run.

  test_refused_certified.py [--list FILE]   FILE: write the offending switches with their refusal counts
"""
import glob
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]


def main() -> int:
    os.environ["C10LP_GOALD"] = "1"
    files = glob.glob(os.path.join(HERE, "docs", "goal_d", "existence*.json*"))
    if not files or not os.path.exists(os.path.join(HERE, "out", "strict_switches_goald.json")):
        print("no existence data or no goal-D tables -> SKIP")
        return 0
    ex, ref = set(), {}
    for f in files:
        d = json.load(gzip.open(f) if f.endswith(".gz") else open(f))
        ex |= set(d.get("exists", []))
        r = d.get("refused", {})
        for h in r:
            ref[h] = ref.get(h, 0) + (r[h] if isinstance(r, dict) and isinstance(r[h], int) else 1)
    only = {h: n for h, n in ref.items() if h not in ex}
    import certify
    import switchmodel as S
    st = certify.Strict(S.Model())
    bad = {}
    for h, n in only.items():
        u, v = h.split("->")
        s = st.status(u, v)
        if not s.startswith("not"):
            bad[h] = {"refusals": n, "status": s}
    if "--list" in sys.argv:
        json.dump(bad, open(sys.argv[sys.argv.index("--list") + 1], "w"), indent=0, sort_keys=True)
    ok = not bad
    print(f"{len(only)} hops refused and never seen existing; certified among them: {len(bad)} "
          f"{sorted(bad)[:3]} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

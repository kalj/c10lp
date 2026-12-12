#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chip-wide coverage of the LAB routing switches by the verified database, as STATUS reports it (issue #35).

Walks every LAB's routing switches (the strict walk of strictgap: nextpnr's tile_pips per LAB) and asks certify's
Strict.status for each, with C10LP_GOALD=1 so solved class codes count (out/measured_classsolve_accepted.json):
  - verified without solved codes: measured / rules (goal C's tables);
  - solved, two machines agree: a solved code accepted by two or more machines (mergesolved.py's accepted_by);
  - solved, one machine (provisional);
  - unverified: certify refuses it.
"Two tests" = the first two.  Prints counts and percentages; writes out/coverage.json.

  coverage.py
"""
from __future__ import annotations

import collections
import json
import os
import resource
import sys

os.environ["C10LP_GOALD"] = "1"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("mapping", "lib", "flow", "nextpnr")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    os.chdir(HERE)
    import classsolve as CS
    import muxanalyse as MA
    import strictgap as SG
    acc = json.load(open(os.path.join(OUT, "measured_classsolve_accepted.json")))
    c = collections.Counter()
    for (x, y) in sorted(SG.labs):
        import stwalk                                    # the shared walk (issue #23)
        for s_, d_ in stwalk.tile(x, y):
            u, v = SG.absn(s_, x, y), SG.absn(d_, x, y)
            if not (u and v):
                continue
            st = SG.st.status(u, v)
            if st.startswith("not"):
                c["unverified"] += 1
            elif st.startswith("solved for its class"):
                k = CS.key_of(u, v, SG.st.anc, MA)
                e = acc.get("|".join(map(str, k))) if k else None
                c["solved, two machines agree" if e and len(e.get("accepted_by", [])) >= 2
                  else "solved, one machine (provisional)"] += 1
            else:
                c["verified without solved codes"] += 1
        SG.m.clear_cache()                               # the per-tile cache grows without bound otherwise
    tot = sum(c.values())
    groups = ("verified without solved codes", "solved, two machines agree", "solved, one machine (provisional)", "unverified")
    for g in groups:
        print(f"{g}: {c[g]} ({100 * c[g] / tot:.2f}%)")
    two = c[groups[0]] + c[groups[1]]
    print(f"total {tot}: two tests {100 * two / tot:.2f}%, provisional {100 * c[groups[2]] / tot:.2f}%, "
          f"unverified {100 * c[groups[3]] / tot:.2f}%; peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB")
    json.dump({"total": tot, **{g: c[g] for g in groups}}, open(os.path.join(OUT, "coverage.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

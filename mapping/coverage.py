#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chip-wide coverage of the LAB routing switches by the verified database, as STATUS reports it (issue #35).

Walks every LAB's routing switches (the strict walk of strictgap: nextpnr's tile_pips per LAB) and asks certify's
Strict.status for each, with C10LP_GOALD=1 so solved class codes count (out/measured_classsolve_accepted.json):
  - verified without solved codes: measured / rules (goal C's tables);
  - solved, two data sources agree: accepted from Quartus's corpus and from fuzz builds (mergesolved.py's sources);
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
    # every key some machine solved (accepted or not), for the reasons of the unverified ones
    solved = set()
    for f in ("measured_classsolve.json", "classsolve_worker.json"):
        if os.path.exists(os.path.join(OUT, f)):
            solved |= set(json.load(open(os.path.join(OUT, f))))
    c = collections.Counter()
    kinds = collections.defaultdict(collections.Counter)     # u kind -> v kind: counts per group
    why = collections.Counter()                              # unverified: why
    for (x, y) in sorted(SG.labs):
        import stwalk                                    # the shared walk (issue #23)
        for s_, d_ in stwalk.tile(x, y):
            u, v = SG.absn(s_, x, y), SG.absn(d_, x, y)
            if not (u and v):
                continue
            st = SG.st.status(u, v)
            kd = f"{u.split('_X')[0]} -> {v.split('_X')[0]}"
            if st.startswith("not"):
                c["unverified"] += 1
                kinds[kd]["unverified"] += 1
                k = CS.key_of(u, v, SG.st.anc, MA)
                ks = "|".join(map(str, k)) if k else None
                why["no class key" if not ks else "accepted, but certify refuses it" if ks in acc
                    else "solved, not accepted" if ks in solved else "never solved (too few specimens / positions)"] += 1
            elif st.startswith("solved for its class"):
                k = CS.key_of(u, v, SG.st.anc, MA)
                e = acc.get("|".join(map(str, k))) if k else None
                g = ("solved, two data sources agree" if e and len(e.get("sources", [])) >= 2
                     else "solved, one machine (provisional)")
                c[g] += 1
                kinds[kd][g] += 1
            else:
                c["verified without solved codes"] += 1
                kinds[kd]["verified without solved codes"] += 1
        SG.m.clear_cache()                               # the per-tile cache grows without bound otherwise
    tot = sum(c.values())
    groups = ("verified without solved codes", "solved, two data sources agree", "solved, one machine (provisional)", "unverified")
    for g in groups:
        print(f"{g}: {c[g]} ({100 * c[g] / tot:.2f}%)")
    two = c[groups[0]] + c[groups[1]]
    print(f"total {tot}: two tests {100 * two / tot:.2f}%, provisional {100 * c[groups[2]] / tot:.2f}%, "
          f"unverified {100 * c[groups[3]] / tot:.2f}%; peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB")
    print("unverified, why:", dict(why.most_common()))
    big = sorted(kinds.items(), key=lambda kv: -kv[1]["unverified"])[:8]
    for kd, cc in big:
        n = sum(cc.values())
        print(f"  {kd}: {n} switches, unverified {cc['unverified']} ({100 * cc['unverified'] / n:.0f}%)")
    json.dump({"total": tot, **{g: c[g] for g in groups}, "unverified, why": dict(why),
               "by kind": {kd: dict(cc) for kd, cc in sorted(kinds.items())}},
              open(os.path.join(OUT, "coverage.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

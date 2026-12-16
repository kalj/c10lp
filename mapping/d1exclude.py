#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#54 (Karl, 2026-12-16): the switches D1's denominator leaves out, and certify refuses in every goal-D build.

A switch is listed when Quartus refused a forced route at that hop in >= 2 attempts (an RCF error at that hop;
mapping/existence.py over all fuzz builds, no --only) and no build ever routed it: not a fuzz build (existence.py
counts those as existing) and not a build of the corpus index.  Re-run after each campaign merge with the newest
existence file: a switch any build routes, or a force honours, leaves the list.

  d1exclude.py EXISTENCE.json      -> out/d1_excluded.json (and what changed against the previous list)
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
RULE = ("#54 (Karl, 2026-12-16): a switch leaves D1's denominator when Quartus refused a forced route at that hop in "
        ">= 2 attempts and no build (fuzz or corpus) ever routed it; it returns as soon as any build routes it or a force "
        "is honoured. Built by mapping/d1exclude.py from existence.py over all fuzz builds and the corpus index.")


def main() -> int:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    import classsolve as CS
    ex = json.load(open(sys.argv[1]))
    ix = CS.load_index()
    routed = {f"{u}->{v}" for hs in ix["hops"] for u, v in hs}
    excl = sorted(h for h, n in ex["refused"].items() if n >= 2 and h not in routed)
    p = os.path.join(OUT, "d1_excluded.json")
    old = set(json.load(open(p))["excluded"]) if os.path.exists(p) else set()
    json.dump({"_rule": RULE, "excluded": excl}, open(p, "w"), indent=0)
    print(f"{len(excl)} switches excluded (was {len(old)}): {len(set(excl) - old)} added, {len(old - set(excl))} "
          f"returned -> out/d1_excluded.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

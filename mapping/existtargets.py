#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The existence campaign's targets (2026-12-14, the user's OK to use RCF errors as an existence oracle): every goal-D
certified switch (certify.Strict with C10LP_GOALD=1, solved codes) at a position where the hop was never routed in this
machine's corpus index (classsolve's, Quartus corpus and fuzz builds).  Fuzzing them (rcffuzz with C10LP_FUZZ_TARGETS)
records per hop honoured / rerouted / "rcf error at hop K": the switch exists there, or Quartus refuses it.

  existtargets.py [--limit N] [--seed S]     -> out/exist_targets.json (a list of "u->v"), counts on stdout, and
                                                out/exist_routed.json (the solved switches routed here, by key and position)
"""
from __future__ import annotations

import collections
import json
import os
import random
import sys

os.environ["C10LP_GOALD"] = "1"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]


def main() -> int:
    import classsolve as CS
    import stwalk
    import strictgap as SG
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    CS._IX = CS._load()
    routed = set()
    for hs in CS._IX["ix"]["hops"]:
        routed.update(hs)
    out, c, bykey = [], collections.Counter(), {}
    for (x, y) in sorted(SG.labs):
        for s_, d_ in stwalk.tile(x, y):
            u, v = SG.absn(s_, x, y), SG.absn(d_, x, y)
            if not (u and v) or not SG.st.status(u, v).startswith("solved"):
                continue
            if (u, v) in routed:
                c["solved, routed here"] += 1
                k = CS.key_of(u, v, SG.st.anc, __import__("muxanalyse"))
                if k:
                    pv = CS.parse(v)
                    bykey.setdefault("|".join(map(str, k)), set()).add((pv[1], pv[2]))
            else:
                c["solved, never routed here"] += 1
                out.append(f"{u}->{v}")
        SG.m.clear_cache()
    random.Random(int(opt("--seed", "1"))).shuffle(out)
    out = out[:int(opt("--limit", str(len(out))))]
    json.dump(sorted(out), open(os.path.join(HERE, "out", "exist_targets.json"), "w"))
    # the solved switches this index shows routed, per key and position (mapping/existgate.py merges these)
    json.dump({"by_key": {k: sorted(map(list, ps)) for k, ps in sorted(bykey.items())}},
              open(os.path.join(HERE, "out", "exist_routed.json"), "w"), separators=(",", ":"))
    print(dict(c), "->", len(out), "targets in out/exist_targets.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

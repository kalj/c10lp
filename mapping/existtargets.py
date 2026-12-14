#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The existence campaign's targets (2026-12-14, the user's OK to use RCF errors as an existence oracle): every goal-D
certified switch (certify.Strict with C10LP_GOALD=1, solved codes) at a position where the hop was never routed in this
machine's corpus index (classsolve's, Quartus corpus and fuzz builds).  Fuzzing them (rcffuzz with C10LP_FUZZ_TARGETS)
records per hop honoured / rerouted / "rcf error at hop K": the switch exists there, or Quartus refuses it.

  existtargets.py [--limit N] [--seed S] [--jobs J]     -> out/exist_targets.json (a list of "u->v"), counts on stdout, and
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


_ROUTED = set()


def _lab(xy):
    """One LAB's solved switches: (never routed here, counts, routed ones by key and position)."""
    import classsolve as CS
    import muxanalyse as MA
    import stwalk
    import strictgap as SG
    x, y = xy
    out, c, bk = [], collections.Counter(), {}
    for s_, d_ in stwalk.tile(x, y):
        u, v = SG.absn(s_, x, y), SG.absn(d_, x, y)
        if not (u and v) or not SG.st.status(u, v).startswith("solved"):
            continue
        if (u, v) in _ROUTED:
            c["solved, routed here"] += 1
            k = CS.key_of(u, v, SG.st.anc, MA)
            if k:
                pv = CS.parse(v)
                bk.setdefault("|".join(map(str, k)), set()).add((pv[1], pv[2]))
        else:
            c["solved, never routed here"] += 1
            out.append(f"{u}->{v}")
    SG.m.clear_cache()
    return out, c, bk


def main() -> int:
    import classsolve as CS
    import stwalk
    import strictgap as SG
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    # only the set of routed hops is needed: read the index's hop lists directly, not classsolve._load (which builds the
    # solver's per-hop, per-key and per-target tables over every routed hop: 30-40 GB at 82,300 builds, r3-126)
    import pickle
    ix = pickle.load(open(CS.INDEX, "rb"))
    routed = set()                                      # every build counts (held-out builds are Quartus routes too)
    for hs in ix["hops"]:
        routed.update(map(tuple, hs))
    del ix
    global _ROUTED
    _ROUTED = routed
    SG.st.exists = {}                                    # the gate this list feeds must not filter it (2026-12-14)
    labs = sorted(SG.labs)
    stwalk.fill(labs, False, int(opt("--jobs", "8")))  # the whole-die walk first (cached; parallel)
    out, c, bykey = [], collections.Counter(), {}
    # the status walk per LAB in a process pool (r3-126 ran it in one process: 3% of benny's CPU); the routed set and
    # the walk are shared copy-on-write after the fork
    import multiprocessing as mp
    with mp.get_context("fork").Pool(int(opt("--jobs", "8"))) as pool:
        for o, cc, bk in pool.imap_unordered(_lab, labs, chunksize=4):
            out += o
            c.update(cc)
            for k, ps in bk.items():
                bykey.setdefault(k, set()).update(ps)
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

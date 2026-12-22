#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The long-wire hops (onto / off R24 and C16) of every corpus build, in one pass over the route records, saved next to
the corpus index.  The index leaves them out; corpuscheck needs them (their cells are subtracted, and they count as
drivers).  Reading each build's route record on demand made r3-250 about 3.5 h per chunk of 500 muxes (benny,
2026-12-22); with this file corpuscheck never parses JSON.

  longindex.py [--jobs J]   -> out/long_hops_index.pkl: {"names": [...] as the corpus index, "hops": {build: [(u, v)]}}
"""
from __future__ import annotations

import json
import os
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
DST = os.path.join(OUT, "long_hops_index.pkl")


def _one(path: str) -> list:
    try:
        out = []
        for p in json.load(open(path)).get("paths", {}).values():
            ns = [x[0] for x in p if isinstance(x, list) and x and isinstance(x[0], str)]
            out += [(a, b) for a, b in zip(ns, ns[1:]) if a.startswith(("R24", "C16")) or b.startswith(("R24", "C16"))]
        return out
    except (OSError, ValueError):
        return []


def main() -> int:
    import classsolve as CS
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 8
    ix = CS.load_index()
    dirs = [CS.CORPUS, os.environ.get("C10LP_FUZZ", os.path.join(OUT, "fuzz_corpus"))]
    dirs += [d for d in os.environ.get("C10LP_FUZZ_EXTRA", "").split(":") if d]
    paths = {f: os.path.join(d, f) for d in dirs if os.path.isdir(d) for f in os.listdir(d) if f.endswith(".route.json")}
    names = ix["names"]
    todo = [(b, paths.get(n if n.endswith(".route.json") else n + ".route.json")) for b, n in enumerate(names)]
    found = [(b, p) for b, p in todo if p]
    hops = {}
    with ProcessPoolExecutor(jobs) as ex:
        for (b, _p), hs in zip(found, ex.map(_one, [p for _b, p in found], chunksize=64)):
            if hs:
                hops[b] = [(sys.intern(u), sys.intern(v)) for u, v in hs]
    pickle.dump({"names": names, "hops": hops}, open(DST, "wb"), protocol=pickle.HIGHEST_PROTOCOL)
    n = sum(len(v) for v in hops.values())
    print(f"{len(names)} builds in the index, {len(found)} route records found, {len(hops)} with long hops ({n} hops) -> {DST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

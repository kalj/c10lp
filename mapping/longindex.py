#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The long-wire hops (onto / off R24 and C16) of every corpus build, in one pass over the route records, saved for
corpuscheck (the corpus index leaves them out; reading each route record on demand made r3-250 ~3.5 h per chunk on
benny's large fuzz records).

v2 (2026-12-22, benny's diagnosis): v1 loaded the whole corpus index for its build names and kept Python tuples, and
reached 37 GB on benny's 161,911 builds before writing anything.  Now: no corpus index (builds are keyed by their route
file's basename, the name the index uses), node names stored once, and each build's long hops an int32 (n, 2) array of
node ids (8 bytes a hop).

  longindex.py [--jobs J]   -> out/long_hops_index.pkl {"fmt": 2, "nodes": [...], "hops": {basename: int32 (n, 2)}}
"""
from __future__ import annotations

import json
import os
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
DST = os.path.join(OUT, "long_hops_index.pkl")


def _one(path: str):
    try:
        out = []
        for p in json.load(open(path)).get("paths", {}).values():
            ns = [x[0] for x in p if isinstance(x, list) and x and isinstance(x[0], str)]
            out += [(a, b) for a, b in zip(ns, ns[1:]) if a.startswith(("R24", "C16")) or b.startswith(("R24", "C16"))]
        return os.path.basename(path), out
    except (OSError, ValueError):
        return os.path.basename(path), None             # unreadable: recorded as such, not as 'no long hops' (fmt 3)


def main() -> int:
    import classsolve as CS                              # only for the corpus directories, not the index
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 8
    dirs = [CS.CORPUS, os.environ.get("C10LP_FUZZ", os.path.join(OUT, "fuzz_corpus"))]
    dirs += [d for d in os.environ.get("C10LP_FUZZ_EXTRA", "").split(":") if d]
    files = sorted(os.path.join(d, f) for d in dirs if os.path.isdir(d) for f in os.listdir(d) if f.endswith(".route.json"))
    nid, nodes, hops, n = {}, [], {}, 0
    names, bad = [], []                                  # fmt 3: every indexed record (with or without long hops), and
                                                         # the unreadable ones: corpuscheck tells 'none' from 'not indexed'

    def node_id(name: str) -> int:
        i = nid.get(name)
        if i is None:
            i = nid[name] = len(nodes)
            nodes.append(name)
        return i
    with ProcessPoolExecutor(jobs) as ex:
        for name, hs in ex.map(_one, files, chunksize=64):
            if hs is None:
                bad.append(name)
                continue
            names.append(name)
            if not hs:
                continue
            arr = np.empty((len(hs), 2), dtype=np.int32)
            for i, (u, v) in enumerate(hs):
                arr[i, 0] = node_id(u)
                arr[i, 1] = node_id(v)
            hops[name] = arr
            n += len(hs)
    pickle.dump({"fmt": 3, "nodes": nodes, "hops": hops, "names": names, "unreadable": bad}, open(DST, "wb"),
                protocol=pickle.HIGHEST_PROTOCOL)
    print(f"{len(files)} route records, {len(hops)} with long hops ({n} hops, {len(nodes)} distinct nodes), "
          f"{len(bad)} unreadable -> {DST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

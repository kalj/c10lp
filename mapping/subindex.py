#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Per-chunk sub-indexes of the corpus index for the corpus check (#103).

A corpuscheck chunk ({v: {u: code}} for ~470 target muxes) reads only builds that route a hop into one of its targets,
or out of / into one of their inputs (the sibling, control and upstream builds); every other build of the index is
loaded and never used.  On benny's full index (161,911 builds, ~14.5 GB per process) that made the check memory-bound:
3 chunks in parallel, 3 of 32 threads busy.

  subindex.py ENTRY.json [ENTRY.json ...] --out DIR [--index FILE]
      -> DIR/<entry basename>.index.pkl: the same format-2 index (fmt, nodes, names, cells, hops, intos) holding only
         those builds, whole (a kept build keeps all its hops: corpuscheck's 'explained' uses the build's other routes)

The full index is loaded once for all chunks.  Pass a sub-index to corpuscheck with C10LP_INDEX; the result must be
identical to the full-index run (tests/test_subindex.py checks that on a local index)."""
from __future__ import annotations

import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]


def needed_builds(ix: dict, entry: dict) -> list[int]:
    """Builds with a hop into a target, out of an input, or into an input (by node id)."""
    nid = {n: i for i, n in enumerate(ix["nodes"])}
    tg = np.array(sorted({nid[v] for v in entry if v in nid}), dtype=np.int64)
    ins = np.array(sorted({nid[u] for cs in entry.values() for u in cs if u in nid}), dtype=np.int64)
    both = np.union1d(tg, ins)
    keep = []
    for b, a in enumerate(ix["hops"]):
        if len(a) and (np.isin(a[:, 1], both).any() or np.isin(a[:, 0], ins).any()):
            keep.append(b)
    return keep


def subset(ix: dict, keep: list[int]) -> dict:
    out = {"fmt": ix["fmt"], "nodes": ix["nodes"]}
    for k in ("names", "cells", "hops", "intos"):
        out[k] = [ix[k][b] for b in keep]
    return out


def main() -> int:
    a = sys.argv[1:]
    if "--out" not in a:
        raise SystemExit(__doc__)
    out = a[a.index("--out") + 1]
    src = a[a.index("--index") + 1] if "--index" in a else os.environ.get("C10LP_INDEX") or os.path.join(HERE, "out", "corpus_index.pkl")
    skip = {a.index("--out") + 1, a.index("--index") + 1} if "--index" in a else {a.index("--out") + 1}
    entries = [x for i, x in enumerate(a) if not x.startswith("--") and i not in skip]
    ix = pickle.load(open(src, "rb"))
    if ix.get("fmt") != 2:
        raise SystemExit(f"{src}: format {ix.get('fmt')}, subindex.py reads format 2")
    os.makedirs(out, exist_ok=True)
    for e in entries:
        keep = needed_builds(ix, json.load(open(e)))
        dst = os.path.join(out, os.path.basename(e).replace(".json", "") + ".index.pkl")
        pickle.dump(subset(ix, keep), open(dst, "wb"), protocol=pickle.HIGHEST_PROTOCOL)
        print(f"{os.path.basename(e)}: {len(keep)} of {len(ix['hops'])} builds -> {dst}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

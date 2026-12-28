#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Write a format-2 corpus index (pickle) as a memory-mapped directory (#103).

  mmindex.py INDEX.pkl OUTDIR      -> OUTDIR/{meta,nodes,names}.json and, per key of cells / hops / intos, KEY.npy (the
                                      builds' arrays concatenated) and KEY_off.npy (offsets, one per build + 1)

Read with classsolve.load_raw / load_index (C10LP_INDEX=OUTDIR): the per-build arrays come back as read-only views, so
all processes reading the index share one copy in the page cache.  The arrays and their order are unchanged, so every
consumer sees the same values (tests/test_mmindex.py checks the equivalence and a damaged-directory control)."""
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "mapping")]
import classsolve as CS  # noqa: E402


def write(ix: dict, out: str) -> None:
    if ix.get("fmt") != 2:
        raise SystemExit(f"format {ix.get('fmt')}: mmindex.py writes format-2 indexes only")
    tmp = out + ".tmp"
    os.makedirs(tmp, exist_ok=True)
    for k in CS.MM_KEYS:
        arrs = ix[k]
        off = np.zeros(len(arrs) + 1, dtype=np.int64)
        off[1:] = np.cumsum([len(x) for x in arrs])
        shape = (int(off[-1]),) + tuple(arrs[0].shape[1:]) if len(arrs) else (0,)
        dt = arrs[0].dtype if len(arrs) else np.int64
        mm = np.lib.format.open_memmap(os.path.join(tmp, f"{k}.npy"), mode="w+", dtype=dt, shape=shape)
        for b, x in enumerate(arrs):
            mm[off[b]:off[b + 1]] = x
        mm.flush(); del mm
        np.save(os.path.join(tmp, f"{k}_off.npy"), off)
    json.dump(ix["nodes"], open(os.path.join(tmp, "nodes.json"), "w"))
    json.dump(ix["names"], open(os.path.join(tmp, "names.json"), "w"))
    json.dump({"fmt": 2, "builds": len(ix["names"])}, open(os.path.join(tmp, "meta.json"), "w"))
    if os.path.exists(out):
        raise SystemExit(f"{out} exists: remove it first")
    os.replace(tmp, out)


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    write(pickle.load(open(sys.argv[1], "rb")), sys.argv[2])
    print(f"{sys.argv[1]} -> {sys.argv[2]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

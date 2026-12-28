#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#103: the memory-mapped corpus index (mapping/mmindex.py, read by classsolve.load_raw) is equivalent to the pickle.
  1. a synthetic format-2 index round-trips: every per-build array equal, names / nodes equal, arrays read-only;
  2. on a local format-2 index (C10LP_TEST_INDEX, if given): corpuscheck on 40 of #56's candidate muxes gives identical
     outputs and per-hop verdicts from the pickle, the directory, and the directory with C10LP_INDEX_LAZY=1;
  3. controls: a damaged directory (an offsets file of the wrong length) stops, and a changed cell is seen."""
import gzip
import json
import os
import pickle
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import classsolve as CS  # noqa: E402
import mmindex as MM  # noqa: E402

ok = True
tmp = tempfile.mkdtemp()
rng = np.random.default_rng(103)
ix = {"fmt": 2, "nodes": [f"N{i}" for i in range(50)], "names": [f"b{i}" for i in range(7)],
      "cells": [rng.integers(0, 10**9, rng.integers(0, 20)).astype(np.int64) for _ in range(7)],
      "hops": [rng.integers(0, 50, (rng.integers(0, 9), 2)).astype(np.int32) for _ in range(7)],
      "intos": [rng.integers(0, 50, rng.integers(0, 9)).astype(np.int32) for _ in range(7)]}
d = os.path.join(tmp, "x.mmidx"); MM.write(ix, d)
r = CS.load_raw(d)
for k in CS.MM_KEYS:
    if any(not np.array_equal(a, b) for a, b in zip(ix[k], r[k])) or len(ix[k]) != len(r[k]):
        print("FAIL: round trip", k); ok = False
if r["names"] != ix["names"] or r["nodes"] != ix["nodes"]:
    print("FAIL: names / nodes"); ok = False
try:
    r["cells"][1][:1] = 0
    print("FAIL: arrays writable"); ok = False
except (ValueError, TypeError):
    pass
# controls
np.save(os.path.join(d, "hops_off.npy"), np.zeros(3, dtype=np.int64))
try:
    CS.load_raw(d); print("FAIL: a damaged directory was read"); ok = False
except SystemExit:
    pass
d2 = os.path.join(tmp, "y.mmidx"); ix2 = dict(ix); ix2["cells"] = [c.copy() for c in ix["cells"]]
ix2["cells"][3] = ix2["cells"][3] + 1 if len(ix2["cells"][3]) else np.array([5], dtype=np.int64)
MM.write(ix2, d2)
if all(np.array_equal(a, b) for a, b in zip(CS.load_raw(d2)["cells"], ix["cells"])):
    print("FAIL: control: a changed cell isn't seen"); ok = False

idx = os.environ.get("C10LP_TEST_INDEX")
cand = os.path.join(HERE, "out", "entry56_candidates.json")
n = 0
if idx and os.path.exists(idx) and os.path.exists(cand):
    big = pickle.load(open(idx, "rb"))
    if big.get("fmt") == 2:
        dm = os.path.join(tmp, "big.mmidx"); MM.write(big, dm)
        c = json.load(open(cand)); ks = sorted(c)[500:540]
        entry = os.path.join(tmp, "e.json"); json.dump({k: c[k] for k in ks}, open(entry, "w"))

        def run(index, tag):
            env = dict(os.environ, C10LP_GOALD="1", C10LP_INDEX=index, C10LP_CC_ALLOW_NOLONG="1")
            subprocess.run([sys.executable, os.path.join(HERE, "mapping", "corpuscheck.py"), "--entry", entry, "--target",
                            "R4", "--out", os.path.join(tmp, f"{tag}.json.gz"), "--verdicts",
                            os.path.join(tmp, f"{tag}.v.json.gz")], cwd=HERE, env=env, capture_output=True, text=True,
                           check=True)
            return json.load(gzip.open(os.path.join(tmp, f"{tag}.json.gz"))), json.load(gzip.open(os.path.join(tmp, f"{tag}.v.json.gz")))
        r_pkl = run(idx, "pkl")
        if r_pkl != run(dm, "mm"):
            print("FAIL: corpuscheck differs between the pickle and the memory-mapped index"); ok = False
        os.environ["C10LP_INDEX_LAZY"] = "1"                 # #103: the lazy per-build view, same results
        if r_pkl != run(dm, "mmlazy"):
            print("FAIL: corpuscheck with the lazy index view differs"); ok = False
        del os.environ["C10LP_INDEX_LAZY"]
        n = len(big["names"])
print(f"round trip + controls{f'; corpuscheck on {n} builds' if n else ' (no local format-2 index given)'}:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

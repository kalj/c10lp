#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""r3-276 (2026-12-28): corpuscheck.long_hops() read a build with no long-hop record (no long_hops_index.pkl entry, no
route file under the corpus / C10LP_FUZZ) as 'no R24 / C16 hops', silently, so those cells went unsubtracted.  Now such
builds are collected in _LONG_MISS and main() stops (exit 3) unless C10LP_CC_ALLOW_NOLONG=1.
  1. a build whose route file is missing is recorded as a miss;
  2. control: a build whose route file exists (with an R24 hop) is not, and its long hop is returned;
  3. with the index (format 3) loaded, a build absent from it is a miss; one indexed with or without long hops is not."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.environ.setdefault("C10LP_GOALD", "1")
import corpuscheck as C  # noqa: E402

ok = True
tmp = tempfile.mkdtemp()
json.dump({"paths": {"n1": [["R24_X1_Y1_N0_I0"], ["C4_X1_Y2_N0_I3"]]}}, open(os.path.join(tmp, "b_have.route.json"), "w"))


def reset(index=None):
    C._LONG.clear()
    C._LONG["_index"] = index
    C._LONG_MISS.clear()
    C._PATHS = {f: os.path.join(tmp, f) for f in os.listdir(tmp)}


C._EXPL["ix"] = {"names": ["b_have", "b_gone"]}

# 1 and 2: route files
reset()
r_have, r_gone = C.long_hops(0), C.long_hops(1)
if C._LONG_MISS != {1}:
    print("FAIL: route-file misses", C._LONG_MISS); ok = False
if r_have != (("R24_X1_Y1_N0_I0", "C4_X1_Y2_N0_I3"),) or r_gone != ():
    print("FAIL: hops", r_have, r_gone); ok = False

# 3: the index (fmt 3 lists every indexed record): a build indexed without long hops is no miss, an absent one is
import numpy as np  # noqa: E402
C._EXPL["ix"] = {"names": ["b_have", "b_gone", "b_none"]}
reset({"fmt": 3, "nodes": ["R24_X1_Y1_N0_I0", "C4_X1_Y2_N0_I3"],
       "hops": {"b_have.route.json": np.array([[0, 1]], dtype=np.int32)},
       "_names": {"b_have.route.json", "b_none.route.json"}})
C.long_hops(0); C.long_hops(1); r_none = C.long_hops(2)
if C._LONG_MISS != {1} or r_none != ():
    print("FAIL: index misses", C._LONG_MISS, r_none); ok = False

print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

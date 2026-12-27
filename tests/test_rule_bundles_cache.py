#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Kepler on #88 (2026-12-27): the decoder's per-LAB rule-bundle cache sits inside the independent check, so:
  1. every file a fresh rule_bundles call opens must be in sdecode._RB_INPUTS (the cache key), so a table added later
     can't leave a stale cache valid;
  2. the cached result equals a fresh rule_bundles(labs) for the examples' LABs (separability by LAB);
  3. control: a pickle damaged on disk is rebuilt, not used."""
import builtins
import glob
import os
import pickle
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
os.environ.setdefault("C10LP_GOALD", "1")
os.chdir(HERE)
import sdecode as D  # noqa: E402

LABS = [(4, 8), (5, 9), (6, 9), (6, 11), (7, 12)]          # within the examples' region (4,8,9,14)
ok = True

# 1. what a fresh call opens
opened, real_open = [], builtins.open
def spy(f, *a, **k):
    if isinstance(f, (str, bytes, os.PathLike)):
        opened.append(os.path.abspath(f))
    return real_open(f, *a, **k)
builtins.open = spy
try:
    fresh = D.rule_bundles(LABS)
finally:
    builtins.open = real_open
keyed = {os.path.abspath(f) for f in D._RB_INPUTS}
outside = sorted({f for f in opened if f not in keyed and not f.endswith(".pyc")})
if outside:
    print(f"rule_bundles opens files outside the cache key (add them to sdecode._RB_INPUTS): {outside}")
    ok = False

# 2. cached == fresh
cached = D._rule_bundles_cached(LABS)
if cached != fresh:
    print(f"cached rule bundles differ from a fresh call ({len(cached)} vs {len(fresh)} keys)")
    ok = False

# 3. control: damage one pickle's payload; it must be rebuilt
p = sorted(glob.glob(os.path.join(D.OUT, "rule_bundles_cache", "*", f"X{LABS[0][0]}_Y{LABS[0][1]}.pkl")),
           key=os.path.getmtime)[-1]
e = pickle.load(open(p, "rb"))
e["data"] = e["data"][:-50] + bytes(50)
pickle.dump(e, open(p, "wb"))
again = D._rule_bundles_cached(LABS)
e2 = pickle.load(open(p, "rb"))
import hashlib  # noqa: E402
if again != fresh or hashlib.sha256(e2["data"]).hexdigest() != e2["sha"]:
    print("a damaged pickle was used, or not rebuilt")
    ok = False
print(f"rule-bundle cache ({len(fresh)} bundles, {len(LABS)} LABs; key covers every file read; damaged pickle rebuilt): "
      + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)

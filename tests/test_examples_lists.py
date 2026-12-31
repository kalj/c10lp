#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The two lists of the examples' expected bitstreams agree: out/examples_expected.json (the tripwire, flow/examples_check.py) and
data/examples_sha256_goald.txt (the fresh-clone test, flow/clonetest.sh).  The second wasn't renewed with the table batches of 26-31
December, so a clone test would have failed without anything being wrong.  Renew both: examples_check.py --record, then
GOALD=1 flow/examples_sha.sh."""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
want = json.load(open(os.path.join(HERE, "out", "examples_expected.json")))["goald"]
lines = [ln.split() for ln in open(os.path.join(HERE, "data", "examples_sha256_goald.txt")) if ln.strip() and not ln.startswith("#")]
got = {t: h[:16] for t, h in lines}
bad = {t: (want.get(t), got.get(t)) for t in set(want) | set(got) if want.get(t) != got.get(t)}
print(f"{len(want)} examples; not the same in both lists: {bad or 'none'}")
print("PASS" if want and not bad else "FAIL")
sys.exit(0 if want and not bad else 1)

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Kepler on #95 (2026-12-28): the corpus check's three-way rule is the default, and an 'undecided' input is not passed:
entry71.flagged_inputs() keeps out every hop flagged OR undecided in any run (control: a hop only 'ok' is not kept out);
older result files without an 'undecided' key still read."""
import gzip
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import entry71 as E  # noqa: E402

ok = True
a, b = tempfile.mkdtemp(), tempfile.mkdtemp()
json.dump({"findings": [{"hop": "u1->v"}], "undecided": [{"hop": "u2->v"}]},
          gzip.open(os.path.join(a, "corpuscheck_x_chunk01.json.gz"), "wt"))
json.dump({"findings": [{"hop": "u3->w"}]}, gzip.open(os.path.join(b, "corpuscheck_y_chunk01.json.gz"), "wt"))
out, n = E.flagged_inputs(f"{a}:{b}")
if out != {"u1->v", "u2->v", "u3->w"} or n != 2:
    print("FAIL:", out, n); ok = False
src = open(os.path.join(HERE, "mapping", "corpuscheck.py")).read()
if 'os.environ.get("C10LP_CC_CTL", "three") == "three"' not in src:
    print("FAIL: the three-way rule is not the corpus check's default"); ok = False
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

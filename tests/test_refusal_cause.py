#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Kepler's nit on #95 (2026-12-28): strictval records why each region's attempt didn't certify, so the refusal kinds
are recountable from the record.  The classifier on the tools' own messages (the lines below are verbatim from the
#95 sweep's logs: rd983011 box, rd983001 / rd985004 whole die), plus the flow's own outcomes."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import strictval as SV  # noqa: E402

tmp = tempfile.mkdtemp()
SV.OUT = tmp
cases = {
    "placement": "ERROR: Unable to find legal placement for cell 'le119' of type 'LUT4' after 30753 attempts, check constraints",
    "routing: no path": "Warning: Failed to find a route for arc 1 of net n98.\nERROR: Routing design failed.",
    "routing: congestion": "Warning: Router1 gave up after 5000 arc routes (--router1-max-arcs).\nERROR: Routing design failed.",
    "routing: other": "ERROR: Routing design failed.",
}
ok = True
for want, log in cases.items():
    open(os.path.join(tmp, "npnr_t.log"), "w").write(log)
    got = SV.refusal_cause("make: *** [design] Error 1", "t")
    if got != want:
        print("FAIL:", want, "->", got); ok = False
os.remove(os.path.join(tmp, "npnr_t.log"))
for txt, want in (("certified by construction ...", "certified"),
                  ("certified by construction\nSTRICT: REFUSED: decode", "refused by the independent check"),
                  ("FAILED: timeout", "timeout")):
    if SV.refusal_cause(txt, "t") != want:
        print("FAIL:", want); ok = False
if not SV.refusal_cause("STOP: something else", "t").startswith("other: STOP"):
    print("FAIL: other"); ok = False
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#107 (30 Dec): the goal-D fingerprint covers the committed evidence the certifier reads (docs/goal_d/existence*):
hiding those files from it must change the fingerprint (before 30 Dec it did not, so an evidence-only change left the
walk cache keyed as before)."""
import glob
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, "lib")]
os.environ["C10LP_GOALD"] = "1"
import tablefp  # noqa: E402

a = tablefp.fingerprint()
real = glob.glob
tablefp.glob.glob = lambda pat: [] if "existence" in pat else real(pat)
b = tablefp.fingerprint()
tablefp.glob.glob = real
ev = real(os.path.join(HERE, "docs", "goal_d", "existence*.json*"))
print(f"{len(ev)} evidence files; fingerprint with them {a}, without {b}")
ok = bool(ev) and a != b
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

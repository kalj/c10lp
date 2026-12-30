#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#107 (30 Dec): a change of what only the certifier reads (here a simulated change of out/assoc_hold.json, the holds)
changes the strict walk's key but not the 'all' walk's key, so the 'all' walk (chipdb) survives hold changes, while a
change of a model table (out/overclaim_fix.json, read by the switch model) changes both."""
import builtins
import io
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
os.environ["C10LP_GOALD"] = "1"
import stwalk  # noqa: E402

real_open = builtins.open


def keys(changed=None):
    def fake(p, mode="r", *a, **k):
        if changed and str(p).endswith(changed) and "b" in mode:
            return io.BytesIO(real_open(p, mode, *a, **k).read() + b" ")
        return real_open(p, mode, *a, **k)
    builtins.open = fake
    try:
        return stwalk._key(True), stwalk._key(False)
    finally:
        builtins.open = real_open


s0, a0 = keys()
s1, a1 = keys("assoc_hold.json")
s2, a2 = keys("overclaim_fix.json")
print(f"holds changed: strict key {'changed' if s1 != s0 else 'SAME'}, all key {'same' if a1 == a0 else 'CHANGED'}")
print(f"model table changed: strict key {'changed' if s2 != s0 else 'SAME'}, all key {'changed' if a2 != a0 else 'SAME'}")
ok = s1 != s0 and a1 == a0 and s2 != s0 and a2 != a0
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

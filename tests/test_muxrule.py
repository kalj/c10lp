#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#60 static rule (Karl, 2026-12-17): in goal D, a switch listed in out/mux_outliers.json is refused, and the file is
mandatory.  Positive control: a certified switch put on the list is refused with the rule's reason."""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.environ["C10LP_GOALD"] = "1"
import certify                                            # noqa: E402
import switchmodel as S                                   # noqa: E402

st = certify.Strict(S.Model())
out = json.load(open(os.path.join(HERE, "out", "mux_outliers.json")))["outliers"]
assert out and st.mux_out == set(out), "the rule's list isn't loaded"
for h in json.load(open(os.path.join(HERE, "out", "strict_switches_goald.json"))):
    u, v = h.split("->")
    if not st.status(u, v).startswith("not"):
        break
st.mux_out.add(h)
r = st.status(u, v)
assert r == "not: code outside its mux block (mux_outliers.json, #60)", r
print(f"certified {h} on the list: {r} -> PASS")

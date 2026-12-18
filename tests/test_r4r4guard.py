#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#55 (Kepler's condition 1): in goal D a guarded r4r4 switch certifies only through an accepted class code.  The same
switch with its class code taken away must be refused; with it, certified (out/r4r4_guarded.json lists such switches)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.environ["C10LP_GOALD"] = "1"
import certify                                            # noqa: E402
import classsolve as CS                                   # noqa: E402
import muxanalyse as MA                                   # noqa: E402
import switchmodel as S                                   # noqa: E402

st = certify.Strict(S.Model())
g = json.load(open(os.path.join(HERE, "out", "r4r4_guarded.json")))
ok = None
for h in g["equal"]:
    u, v = h.split("->")
    if not st.status(u, v).startswith("not"):
        ok = (u, v)
        break
assert ok, "no guarded r4r4 switch certifies through its class code"
u, v = ok
k = "|".join(map(str, CS.key_of(u, v, st.anc, MA)))
assert st._r4r4_contradicted(u, v), f"{u}->{v} isn't guarded any more: the test needs a guarded switch"
with_code = st.status(u, v)
saved = st.csol.pop(k)
without = st.status(u, v)
st.csol[k] = saved
assert without.startswith("not"), f"guarded switch without a class code certified: {without}"
print(f"guarded {u}->{v}: with its class code '{with_code}', without it '{without}' -> PASS")

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#77 (Kepler, 30 Dec): existence per exact hop. (1) Every switch in the built strict table is in the gate's union
(routed hops, committed existence files, identical-build evidence). (2) Fail closed: with the hop list missing, a goal-D
certificate is refused, never certified through the old (key, position) gate."""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.environ["C10LP_GOALD"] = "1"
import certify as C  # noqa: E402
import switchmodel as S  # noqa: E402

ok = True
ex = C.Strict.exact_exists()
tab = json.load(open(os.path.join(HERE, "out", "strict_switches_goald.json")))
bad = [h for h in (x if isinstance(x, str) else "->".join(x[:2]) for x in tab) if h not in ex]
print(f"strict table: {len(tab)} switches, not shown to exist: {len(bad)} {bad[:3]}")
ok &= not bad
st = C.Strict(S.Model())
good = next(h for h in (x if isinstance(x, str) else "->".join(x[:2]) for x in tab))
assert not st.status(*good.split("->")).startswith("not"), good
C.Strict._EXACT = set()                                          # the list missing: fail closed
r = st.status(*good.split("->"))
print(f"control, list missing: {good} -> {r[:60]}")
ok &= r.startswith("not: this exact hop is not shown to exist")
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

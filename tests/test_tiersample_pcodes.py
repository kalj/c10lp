#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Border probes (benny, 2026-12-30): tiersample --pcodes tests the GIVEN code, not the switch model's, and
--far-seeded's control (seeded_code: first cell moved one row) comes out "code cell not set".
(1) pcode_rel of a switch model code, given as an absolute --pcodes code, equals tiersample's own conversion of the
model code (same form); a different given code converts to a different relative code (the given one is what's tested).
(2) code_verdict: honoured builds showing exactly the true code -> the true code "confirmed", its seeded_code
"code cell not set"; fewer than min_honoured builds -> "too few honoured builds"; none -> "not measured"."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.environ["C10LP_GOALD"] = "1"
import basegen as B                                       # noqa: E402
import classsolve as CS                                   # noqa: E402
import lutpos as LP                                       # noqa: E402
import switchmodel as S                                   # noqa: E402
import tiersample as T                                    # noqa: E402

bad = 0
anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
m = S.Model()
u, v = "LE_BUFFER_X11_Y15_N0_I0", "R4_X12_Y15_N0_I1"     # a busy certified switch (sweep2's seed source)
mc = m.bits(u, v)
pv = CS.parse(v); a0 = CS.vanchor(pv[1], pv[2], anc)
own = [[f - a0[0], i + LP.PLANE_START[p] - a0[1]] for f, i, p in mc]
if T.pcode_rel([list(c) for c in mc], a0) != own:
    print("FAIL: pcode_rel of the model code differs from tiersample's conversion"); bad += 1
other = [[mc[0][0] + 1, mc[0][1], mc[0][2]]] + [list(c) for c in mc[1:]]
if T.pcode_rel(other, a0) == own:
    print("FAIL: a different given code converted to the model's code"); bad += 1
code = {tuple(c) for c in own}
obs = [set(code) | {(99, 99)} for _ in range(8)]
ctl = [[[99, 99]], [[99, 99]]]
v1 = T.code_verdict(obs, code, ctl, 6)[0]
v2 = T.code_verdict(obs, {tuple(c) for c in T.seeded_code(own)}, ctl, 6)[0]
v3 = T.code_verdict(obs[:3], code, ctl, 6)[0]
v4 = T.code_verdict([], code, ctl, 6)[0]
for got, want in ((v1, "confirmed"), (v2, "code cell not set"), (v3, "too few honoured builds"), (v4, "not measured")):
    if got != want:
        print(f"FAIL: verdict {got!r}, expected {want!r}"); bad += 1
if T.seeded_code(own) == own or T.seeded_code(own)[1:] != own[1:]:
    print("FAIL: seeded_code must move only the first cell"); bad += 1
print("PASS" if not bad else f"{bad} FAILED")
sys.exit(1 if bad else 0)

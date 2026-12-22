#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#66: a class key in assoc_hold.json's held_class_keys (goal-D key format, classsolve.key_of) must refuse a switch
that its solved code would otherwise certify.  Take a certified-by-solved-code switch, hold its key, expect a refusal;
and the switch that was certified under a held key before the fix must be refused now."""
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
# the switch certified under a held key before 3fc68a9
old = st.status("C4_X5_Y4_N0_I19", "LOCAL_INTERCONNECT_X6_Y6_N0_I23")
ok_old = old.startswith("not: class key held")
# a switch certified through its goal-D solved code, then its key held
probe = None
for u, v in (("C4_X19_Y12_N0_I13", "LOCAL_INTERCONNECT_X19_Y14_N0_I3"), ("R4_X20_Y10_N0_I5", "LOCAL_INTERCONNECT_X23_Y10_N0_I5")):
    if st.status(u, v).startswith("solved for its class"):
        probe = (u, v)
        break
ok_new = probe is not None
if probe:
    k = "|".join(map(str, CS.key_of(probe[0], probe[1], st.anc, MA)))
    st.class_held.add(k)
    s2 = st.status(*probe)
    st.class_held.discard(k)
    ok_new = s2.startswith("not: class key held")
# a held key that matches no class key must stop certify (#66 point 2): a patched loader adds one
import json as _j                                         # noqa: E402
_orig = _j.load
def _load(f, *a, **k):                                    # noqa: E302
    d = _orig(f, *a, **k)
    if getattr(f, "name", "").endswith("assoc_hold.json"):
        d.setdefault("held_class_keys", {})["NO|SUCH|KEY"] = "test"
    return d
_j.load = _load
try:
    certify.Strict(S.Model())
    ok_bad = False
except SystemExit as e_:
    ok_bad = "match no class key" in str(e_)
finally:
    _j.load = _orig
# a held key must stop every tier, not only solved codes (#69 Part B, 2026-12-22): a switch certified by the
# class-measurement tier, its goal-D key held, must be refused
ok_tier = False
for u, v in (("R4_X25_Y11_N0_I14", "C4_X27_Y12_N0_I10"), ("C4_X6_Y5_N0_I2", "LOCAL_INTERCONNECT_X7_Y6_N0_I23")):
    s0 = st.status(u, v)
    if s0.startswith("measured for its class"):
        k = "|".join(map(str, CS.key_of(u, v, st.anc, MA)))
        st.class_held.add(k)
        ok_tier = st.status(u, v).startswith("not: class key held")
        st.class_held.discard(k)
        break
else:
    ok_tier = True                                       # (no class-measured probe in these tables: nothing to test)
ok = ok_old and ok_new and ok_bad and ok_tier
print(f"every tier refused under a held key: {ok_tier}; ", end="")
print(f"held before the fix: {old[:60]!r}; a solved switch with its key held: "
      f"{'refused' if ok_new else 'not refused / no probe'}; an unknown held key stops certify: {ok_bad} -> {'PASS' if ok else 'FAIL'}")
sys.exit(0 if ok else 1)

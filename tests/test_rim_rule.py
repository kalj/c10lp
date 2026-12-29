#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#102 (Kepler, 2026-12-29): the rim rule is a rule, not a list.  No certified switch may be (a) class-carried
(solved / measured for its class / pooled corner, or the rule tier for R4 / LE buffer -> R4), (b) at the rim (lib/rim.py), and (c) without evidence at its own position (identical-build evidence, a probe pass, or a corpus sweep pass: Karl, 2026-12-29):

  1. in the built strict table (out/strict_switches_goald.json), each switch at the rim without validation evidence:
     its tier (certify.Strict._status, before the rule) is not class-carried;
  2. with each entry flag on (entries listed in the switch model), every entry switch at the rim without validation
     evidence whose tier is class-carried is refused by certify.Strict.status;
  3. control: a class-carried rim switch without validation evidence is refused, and the same switch counted as
     validated is not (the rule is what refuses it)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.environ["C10LP_GOALD"] = "1"

ok = True
import certify as C  # noqa: E402
import rim  # noqa: E402
import switchmodel as S  # noqa: E402

st = C.Strict(S.Model())
val = C.Strict.validated() | C.Strict.position_confirmed() | C.Strict.corpus_swept()
CC = C.Strict._CLASS_CARRIED


def covered(u, v, t):
    """The tiers the rule covers: class-carried, and the rule tier for R4 / LE buffer -> R4 (Kepler, 29 Dec)."""
    return C.Strict._rim_rule_tier(u, t) and (not t.startswith("rule") or v.startswith("R4_"))

# 1. the built table
tab = json.load(open(os.path.join(HERE, "out", "strict_switches_goald.json")))
bad, ctl = [], None
for h in tab:
    u, v = h.split("->")
    if h in val or not rim.at_rim(u, v):
        continue
    t = st._status(u, v)
    if covered(u, v, t):
        bad.append((h, t))
if bad:
    print(f"FAIL: {len(bad)} class-carried rim switches without validation in the strict table, e.g. {bad[:2]}")
    ok = False

# 2. entries, each flag on (codes at the rim, class-carried, not validated: refused)
for nm in ("entry56",):
    p = os.path.join(HERE, "out", f"{nm}_codes.json")
    if not os.path.exists(p):
        continue
    os.environ[f"C10LP_{nm.upper()}"] = "1"
    st_e = C.Strict(S.Model())
    n = 0
    for h in json.load(open(p)):
        if h.startswith("_"):
            continue
        u, v = h.split("->")
        if h in val or not rim.at_rim(u, v):
            continue
        t = st_e._status(u, v)
        if covered(u, v, t):
            n += 1
            if not st_e.status(u, v).startswith("not: rim deferral"):
                print(f"FAIL: {nm} on: {h} ({t}) not refused at the rim")
                ok = False
                break
            ctl = ctl or (st_e, u, v)
    del os.environ[f"C10LP_{nm.upper()}"]
    print(f"{nm} on: {n} class-carried rim switches without validation, all refused")

# 3. control: the same switch counted as validated passes (the rule, not something else, refuses it)
if ctl:
    st_c, u, v = ctl
    saved = C.Strict._VALIDATED
    C.Strict._VALIDATED = set(saved) | {f"{u}->{v}"}
    if st_c.status(u, v).startswith("not"):
        print(f"FAIL: control: {u}->{v} counted as validated is still refused")
        ok = False
    C.Strict._VALIDATED = saved
else:
    print("FAIL: no class-carried rim switch found for the control")
    ok = False

print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

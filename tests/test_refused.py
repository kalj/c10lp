#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#94: lib/refused.py (the shared list the model database and the planners exclude) must equal certify's own two
refusal sets, so the two can't drift; and the switch model must give none of the listed PIPs a code."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
os.environ.setdefault("C10LP_GOALD", "1")
import certify  # noqa: E402
import refused  # noqa: E402
import switchmodel as S  # noqa: E402

m = S.Model()
st = certify.Strict(m)
ok = True
if refused.excluded() != st.absent or refused.crosscheck_refused() != st.refused:
    print(f"shared list != certify's: excluded {len(refused.excluded())} vs {len(st.absent)}, "
          f"cross-check {len(refused.crosscheck_refused())} vs {len(st.refused)}: FAIL")
    ok = False
priced = [h for h in sorted(refused.pips()) if m.bits(*h.split("->")) is not None]
if priced:
    print(f"{len(priced)} listed PIPs still have a model code, e.g. {priced[:3]}: FAIL")
    ok = False
print(f"refused list ({len(refused.pips())} PIPs) = certify's, none priced: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#93 (Kepler on #89): a refusal's "what would unblock it" text comes from certify.unblock_hint(reason), and must
match the reason certify actually gives. Every refusal reason in flow/certify.py's source (its `return "not...`
strings and the f-string forms) maps to the hint of its kind; a reason added later that fits no kind fails here
instead of silently getting the generic "no code yet" hint."""
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
import certify  # noqa: E402

src = open(os.path.join(HERE, "flow", "certify.py")).read()
i = src.index("def unblock_hint")                        # the hints themselves aren't reasons
src = src[:i] + src[src.index("\ndef ", i + 1):]
reasons = sorted(set(re.findall(r'return f?"(not[^"]*)"', src)))
GENERIC = ("not measured", "not priced")                 # genuinely "no code yet": the generic hint is right
KINDS = [("refuse", "refuses"), ("#80", "#80"), ("existence", "seen used"), ("never drives", "seen used"),
         ("never seen used", "seen used"), ("hole", "hole"), ("held", "held"), ("mux block", "held"),
         ("differ", "held")]
ok = True
for r in reasons:
    h = certify.unblock_hint(r)
    want = next((w for k, w in KINDS if k in r), None)
    if want is None and not r.startswith(GENERIC):
        print(f"reason with no hint kind (add one to unblock_hint): {r!r}")
        ok = False
    elif want and want not in h:
        print(f"reason {r!r} -> hint {h!r}, expected a '{want}' hint")
        ok = False
# the model-source case (a hop with no certified code): named, pointing at Coverage
if "#84" not in certify.unblock_hint("solve13"):
    print("model-source reason doesn't point at Coverage (#84)")
    ok = False
print(f"unblock hints for {len(reasons)} certify reasons: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)

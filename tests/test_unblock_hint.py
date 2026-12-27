#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#93 (Kepler on #89 / #93): a refusal's "what would unblock it" text is certify.unblock_hint(reason), looked up by the
reason's exact text (certify.UNBLOCK; the f-string reasons by their fixed prefix). Every refusal reason in
flow/certify.py's source must have an entry, so a new reason can't land on a wrong hint by substring order."""
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
import certify  # noqa: E402

src = open(os.path.join(HERE, "flow", "certify.py")).read()
i = src.index("_H_NOCODE = ")                            # the hint table itself isn't a source of reasons
src = src[:i] + src[src.index("\ndef unblock_hint", i):]
src = src[:src.index("def unblock_hint")] + src[src.index("\ndef ", src.index("def unblock_hint") + 1):]
reasons = sorted(set(re.findall(r'f?"(not(?: measured| priced|: [^"]*))"', src)))
ok = True
for r in reasons:
    covered = r in certify.UNBLOCK or any(r.startswith(p) for p, _h in certify.UNBLOCK_PREFIX)
    if not covered:
        print(f"refusal reason with no hint entry (add it to certify.UNBLOCK): {r!r}")
        ok = False
    elif certify.unblock_hint(r).startswith("(no hint"):
        print(f"reason {r!r} gets no hint")
        ok = False
if "#84" not in certify.unblock_hint("solve13"):
    print("model-source reason doesn't point at Coverage (#84)")
    ok = False
print(f"unblock hints for {len(reasons)} certify reasons, by exact text: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The last gate for keys solved under #51's rule (1-2 switches on the die), before a merge: Kepler's third condition.

A key carrying "die_positions" in the accepted file stays only when mapping/completeness.py found no cell outside its
code that is set with the hop and clear without it, with the positive control passing ("no such cell"), or found only
cells a co-routed hop owns ("candidates all explained by co-routed hops").  Anything else (possibly incomplete, too few
uses, the control failed or missing, not checked) drops the key.  Keys without "die_positions" pass unchanged.  (The
solver's own conditions, varied paths and the reversed owner test, ran when the key was solved.)

  fewaccept.py ACCEPTED.json COMPLETENESS.json [OUT.json]    (default OUT: ACCEPTED.json, rewritten)
"""
from __future__ import annotations

import collections
import json
import sys

# "candidates explained by LE configuration" (b371168) is not accepted until it is tested (Kepler on #51, 2026-12-16:
# the assembler must be shown to write those cells for this use, and the verdict needs a positive control of its own)
OK = ("no such cell", "candidates all explained by co-routed hops")


def main() -> int:
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    acc = json.load(open(sys.argv[1]))
    comp = json.load(open(sys.argv[2]))
    out, st = {}, collections.Counter()
    for k, e in acc.items():
        if "die_positions" not in e:
            out[k] = e
            continue
        v = (comp.get(k) or {}).get("verdict", "not checked")
        if v in OK:
            out[k] = dict(e, completeness=v)
            st["kept: " + v] += 1
        else:
            st["dropped: " + (v if not v.endswith("(< 6)") else "too few uses")] += 1
    json.dump(out, open(sys.argv[3] if len(sys.argv) > 3 else sys.argv[1], "w"), separators=(",", ":"))
    print(f"#51 keys: {dict(st.most_common())}; {len(out)} keys written")
    return 0


if __name__ == "__main__":
    sys.exit(main())

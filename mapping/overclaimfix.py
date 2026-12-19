#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#52: correct the switch model's over-claims (goal D).  At positions where the switch exists (r3-141, the disagreement
list out/disagree52.json) and the accepted class code is a strict subset of the model's cells, the model claims extra
cells.  Measured directly (tiersample --farspan, the model's code checked; r3-161 and its local part, 2026-12-17):
for the rules below the class code's cells are set in every build and no extra cell is; so there the class code's cells
are the code.  Rules where an extra cell was set (c4drv: 38 / 40, oracle: 5 / 40) are left out (their switches stay
refused) and their measured class keys held (assoc_hold.json held_class_keys).

  overclaimfix.py   -> out/overclaim_fix.json {"u->v": [[frame, byte, plane], ...]}  (read by switchmodel, goal D)
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
RULES = ("table99", "corner", "corner+shift", "c4sel", "table2")     # measured: model over-claims, class code right
# under-claims (the model has a strict subset of the class code's cells), measured 2026-12-17 (tiersample --codes, 55
# switches): every class-code cell set in every build for these rules, so the class code is the code there too
UNDER = ("c4sel", "r4drv_right", "r4drv_right+shift")
# and per measured key (2026-12-18: table2 neighbour links, tiersample --at, one switch per key; a key with a doubtful or
# too-thin measurement isn't listed): out/overclaim_under_keys.json
UNDER_KEYS_FILE = "overclaim_under_keys.json"


def main() -> int:
    os.environ["C10LP_GOALD"] = "1"
    p = os.path.join(OUT, "overclaim_fix.json")
    # the model's own cells, not a previous correction: an empty table first (the file is tracked: missing, the model
    # refuses to run)
    json.dump({"_rule": "being regenerated"}, open(p, "w"))
    import certify
    import classsolve as CS
    import lutpos as LP
    import muxanalyse as MA
    import routegraph as G
    import switchmodel as S
    m = S.Model()
    st = certify.Strict(m)
    fix = {}
    uk = os.path.join(OUT, UNDER_KEYS_FILE)
    under_keys = set(json.load(open(uk))["keys"]) if os.path.exists(uk) else set()
    # #55: the guarded r4r4 switches whose class code has the second cell the rule lacks (out/r4r4_guarded.json,
    # measured 54 / 54 judged right, 2026-12-17)
    r4g = os.path.join(OUT, "r4r4_guarded.json")
    extra_r4 = set(json.load(open(r4g)).get("class has more cells", [])) if os.path.exists(r4g) else set()
    # #63 (Kepler agreed, 2026-12-19): refused switches whose cells differ from a measurement, at the 178 keys where the
    # accepted class code was re-measured right (r3-198 own cells; r3-199 / r3-200 far span unless an under-claim):
    # out/differ_fix_candidates.json.  Where the model's cells differ from the class code, the class code's cells
    # (where they're equal, mapping/supersede.py retires the older measurement instead)
    dfp = os.path.join(OUT, "differ_fix_candidates.json")
    differ = set(json.load(open(dfp))["switches"]) if os.path.exists(dfp) else set()
    for h in sorted(set(json.load(open(os.path.join(OUT, "disagree52.json")))) | extra_r4 | differ):
        u, v = h.split("->")
        b = m.bits(u, v)
        w = m.why.get((u, v))
        if not b or (w not in RULES + UNDER and w != "table2" and h not in extra_r4 and h not in differ):
            continue
        k = CS.key_of(u, v, st.anc, MA)
        e = st.csol.get("|".join(map(str, k))) if k else None
        if not e:
            continue
        pv = S.parse(v)
        f0, l0 = CS.vanchor(pv[1], pv[2], st.anc)
        rel = {(f - f0, i + LP.PLANE_START[p_] - l0) for f, i, p_ in b}
        code = {tuple(c) for c in e["code"]}
        if (code < rel and w in RULES) or (rel < code and (w in UNDER or "|".join(map(str, k)) in under_keys or h in extra_r4)) \
                or (h in differ and code != rel):
            cells = [G.cell_of(f0 + f, l0 + r) for f, r in sorted(code)]
            if None not in cells:
                fix[h] = [list(c) for c in cells]
    json.dump({"_rule": "#52: class code measured right where the model over-claims (r3-161; rules " + ", ".join(RULES) + ") or under-claims (rules " + ", ".join(UNDER) + ")", **fix},
              open(p, "w"), indent=0, sort_keys=True)
    print(f"{len(fix)} over-claims corrected -> out/overclaim_fix.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal D acceptance test for solved class codes (external review 2026-12-11, D1 / D2): held-out builds and known errors.

The solver (mapping/classsolve.py) never sees the held-out builds (about 10%, classsolve.held_out: a stable hash of
the build name).  For each held-out build (Quartus corpus and fuzz builds alike, its own bitstream the ground truth) and
each hop u -> v Quartus routed whose class key has a solved code:
  - extra:   a cell of the code that the build doesn't set (the code has a cell that isn't the switch's);
  - missing: a cell the build sets in v's mux that the code doesn't have (the code lacks one of the switch's cells);
    v's mux is the union of every solved code into v's key family (same v kind / index / class): only one input
    drives v, so any of those cells set in the build must come from the routed hop.
Known errors: every switch Quartus corrected in a cross-check (hopfix.json, with cells) whose key is solved: the solved
code must be Quartus's corrected one.
A key with any extra / missing / known-error failure is rejected; the passing keys are written to
out/measured_classsolve_accepted.json (the only solved codes certify may use, with C10LP_GOALD=1).

  holdout.py [--max-builds N]
"""
from __future__ import annotations

import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    import classsolve as CS
    import muxanalyse as MA
    import numpy as np
    a = sys.argv[1:]
    maxb = int(a[a.index("--max-builds") + 1]) if "--max-builds" in a else 10 ** 9
    CS._IX = CS._load()
    ix, anc = CS._IX["ix"], CS._IX["anc"]
    sol = json.load(open(os.path.join(OUT, "measured_classsolve.json")))
    code = {k: {c[0] * CS.ROW + c[1] + CS.ROW // 2 for c in e["code"]} for k, e in sol.items()}
    # v's mux: every solved code into the same (v kind, v index, class)
    fam = collections.defaultdict(set)
    for k, cs in code.items():
        f = k.split("|")
        fam[(f[4], f[5], f[6])] |= cs
    held = [b for b, n in enumerate(ix["names"]) if CS.held_out(n)][:maxb]
    tested, fail = collections.Counter(), collections.defaultdict(collections.Counter)
    for b in held:
        for u, v in ix["hops"][b]:
            k = CS.key_of(u, v, anc, MA)
            ks = "|".join(map(str, k)) if k else None
            if ks not in code:
                continue
            pv = CS.parse(v)
            f0, l0 = anc[(pv[1], pv[2])]
            c = ix["cells"][b]
            have = set()
            for cc in code[ks] | fam[(k[4], str(k[5]), k[6])]:
                fr, row = cc // CS.ROW, cc % CS.ROW - CS.ROW // 2
                t = (f0 + fr) * CS.ROW + (l0 + row)
                i = np.searchsorted(c, t)
                if i < len(c) and c[i] == t:
                    have.add(cc)
            tested[ks] += 1
            if code[ks] - have:
                fail[ks]["extra"] += 1
            # family cells set in the build but not in this code: a missing cell (unless v isn't this mux's only user:
            # the family is per v, and only one hop drives v)
            if (have - code[ks]) & fam[(k[4], str(k[5]), k[6])]:
                fail[ks]["missing"] += 1
    # known errors: hopfix corrections with cells
    hf = json.load(open(os.path.join(OUT, "hopfix.json")))
    known = collections.Counter()
    import switchmodel as S
    import certify
    st = certify.Strict.__new__(certify.Strict)          # only its rel() and anchors
    st.anc, st.lutpos = anc, __import__("lutpos")
    for h, e in hf.items():
        if not isinstance(e, dict) or not e.get("cells"):
            continue
        u, v = h.split("->")
        k = CS.key_of(u, v, anc, MA)
        ks = "|".join(map(str, k)) if k else None
        if ks not in code:
            # not covered: the replay can't test it (outside the solver's switch kinds, next to the hole, or no solved
            # code); this list is the remaining exposure (review: report, don't count as a pass)
            pu_, pv_ = CS.parse(u), CS.parse(v)
            why = ("switch kind outside the solver" if not (pu_ and pv_ and pu_[0] in CS.KINDS and pv_[0] in CS.KINDS)
                   else "no LAB at the target (the hole, an edge)" if not k else "key not solved")
            known["not covered: " + why] += 1
            continue
        pv = CS.parse(v)
        want = {r[0] * CS.ROW + r[1] + CS.ROW // 2 for r in st.rel([tuple(c) for c in e["cells"]], (pv[1], pv[2]))}
        if want == code[ks]:
            known["solver reproduces Quartus's correction"] += 1
        else:
            known["solver differs from Quartus's correction"] += 1
            fail[ks]["known error"] += 1
    acc = {k: sol[k] for k in sol if k in tested and not fail.get(k)}
    json.dump(acc, open(os.path.join(OUT, "measured_classsolve_accepted.json"), "w"), separators=(",", ":"))
    why = collections.Counter(w for k in fail for w in fail[k])
    print(f"held-out builds {len(held)}; solved keys {len(sol)}, tested on held-out builds {len(tested)} "
          f"({sum(tested.values())} uses); failing keys {len(fail)} {dict(why)}; known errors {dict(known)}; "
          f"accepted {len(acc)} -> out/measured_classsolve_accepted.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

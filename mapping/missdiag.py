#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal D: what sets the cells accepted codes miss (external review, PR #1: the missing-second-cell failures).

For each key that failed on mapping/holdout.py's evaluation half (out/<HOLDOUT_REPORT>), over all its held-out uses:
  - owner: in a failing use, is the missing cell (absolute) a cell of another hop the build routes, by that hop's solved
    code (then the family test charged this key with a neighbour's cell), and which hop kinds those are;
  - context: the routed hops near v (v's LAB +-1) whose key is present in every failing use: for each, how often it is
    also present in the passing uses (a key present in all failing uses and few passing ones is the condition under
    which Quartus sets the extra cell: a shared select, or a second path).

  missdiag.py            (reads out/corpus_index.pkl, out/measured_classsolve.json, out/<HOLDOUT_REPORT>)
                         -> out/missdiag_<HOLDOUT_REPORT>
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
    import lutpos
    rn = os.environ.get("HOLDOUT_REPORT", "holdout_report_coordinator.json")
    rep = json.load(open(os.path.join(OUT, rn)))["eval_failures"]
    sol = json.load(open(os.path.join(OUT, "measured_classsolve.json")))
    CS._IX = CS._load()
    ix, anc = CS._IX["ix"], CS._IX["anc"]
    byname = {n: b for b, n in enumerate(ix["names"])}
    keyof = lambda u, v: (lambda k: "|".join(map(str, k)) if k else None)(CS.key_of(u, v, anc, MA))

    def absolute(v, rel):
        pv = CS.parse(v)
        f0, l0 = anc[(pv[1], pv[2])]
        return (f0 + rel[0], l0 + rel[1])

    def code_abs(ks, v):
        return {absolute(v, c) for c in sol[ks]["code"]}

    def isset(b, fr):
        t = fr[0] * CS.ROW + fr[1]
        c = ix["cells"][b]
        i = np.searchsorted(c, t)
        return i < len(c) and c[i] == t

    out, owners = {}, collections.Counter()
    for ks, e in rep.items():
        fails = [(byname[n], v, [tuple(c) for c in cs]) for n, v, w, cs in e["where"] if w == "missing" and n in byname]
        if not fails:
            continue
        miss_rel = sorted({c for _b, _v, cs in fails for c in cs})
        # every held-out use of this key, and whether the missing cell(s) are set there
        uses = []
        for b in CS._IX["held"]:
            for u, v in ix["hops"][b]:
                if keyof(u, v) == ks:
                    on = any(isset(b, absolute(v, c)) for c in miss_rel)
                    near = set()
                    pv = CS.parse(v)
                    for u2, v2 in ix["hops"][b]:
                        p2 = CS.parse(v2)
                        if (u2, v2) != (u, v) and p2 and abs(p2[1] - pv[1]) <= 1 and abs(p2[2] - pv[2]) <= 1:
                            k2 = keyof(u2, v2)
                            if k2:
                                # the neighbour relative to v: its key with its own v's offset from this v
                                near.add(f"{k2}@{p2[1] - pv[1]},{p2[2] - pv[2]}")
                    own, mown = [], []
                    if on:
                        # routed hops whose key isn't solved: the switch model's cells for them (review: the remaining
                        # candidate owner of the missing cell)
                        for u2, v2 in ix["hops"][b]:
                            k2 = keyof(u2, v2)
                            if (u2, v2) == (u, v) or (k2 and k2 in sol):
                                continue
                            try:
                                mc = CS._IX["m"].bits(u2, v2) or ()
                            except Exception:            # noqa: BLE001
                                mc = ()
                            mabs = {(f, i + lutpos.PLANE_START[p_]) for f, i, p_ in mc}
                            if any(absolute(v, c) in mabs for c in miss_rel):
                                mown.append(u2.split("_X")[0] + "->" + v2.split("_X")[0])
                        for u2, v2 in ix["hops"][b]:
                            k2 = keyof(u2, v2)
                            if k2 and k2 in sol and (u2, v2) != (u, v) and any(absolute(v, c) in code_abs(k2, v2) for c in miss_rel):
                                own.append(k2)
                    uses.append((on, near, own, mown))
        on_uses = [x for x in uses if x[0]]
        off_uses = [x for x in uses if not x[0]]
        for _on, _near, own, mown in on_uses:
            owners["the missing cell is another routed hop's code: " + ",".join(sorted({o.split("|")[0] for o in own}))
                   if own else "an unsolved routed hop's model cells: " + ",".join(sorted(set(mown)))
                   if mown else "no other routed hop has it (solved code or model)"] += 1
        common = set.intersection(*(x[1] for x in on_uses)) if on_uses else set()
        ctx = sorted(((sum(c in x[1] for x in off_uses) / max(len(off_uses), 1), c) for c in common))[:3]
        out[ks] = {"missing": miss_rel, "uses": len(uses), "with the cell": len(on_uses),
                   "owned by another routed hop": sum(1 for x in on_uses if x[2]),
                   "context (present in every use with the cell; share of uses without it)": [(c, round(f, 2)) for f, c in ctx]}
    explained = sum(1 for v in out.values() if v["with the cell"] >= 2 and v["context (present in every use with the cell; share of uses without it)"]
                    and v["context (present in every use with the cell; share of uses without it)"][0][1] <= 0.2)
    json.dump({"owners": dict(owners), "keys": out}, open(os.path.join(OUT, "missdiag_" + rn), "w"), indent=0)
    print(f"failing keys {len(out)}; uses with the missing cell: {dict(owners)}; keys with a neighbour present in every "
          f"use with the cell (>= 2 such uses) and in at most 20% without: {explained} -> out/missdiag_{rn}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

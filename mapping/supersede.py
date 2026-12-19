#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#63 (Kepler's review, 2026-12-19): retire the older measurements that the goal-D re-measurement showed wrong.

At the 178 class keys of out/differ_fix_candidates.json (r3-198: every class-code cell set at one switch per key;
r3-199 / r3-200: the far span checked where the model's cells equal or exceed the class code), the accepted goal-D
class code is right and an older measurement that disagrees with it is wrong.  For each candidate switch, find the
older entry certify compares it with (a goal-C class table key, a pooled corner, or a measurement at the position) and
list it as superseded, with the evidence.  certify.py drops these entries in goal D only (goal C stays as released).

  supersede.py   -> out/superseded_goald.json {"_rule", "tables": {table file: [keys or hops]}, "evidence": {...}}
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
    os.environ["C10LP_GOALD"] = "1"
    p = os.path.join(OUT, "superseded_goald.json")
    json.dump({"_rule": "being regenerated", "tables": {}}, open(p, "w"))   # the older entries as they are, first
    import certify
    import classsolve as CS
    import muxanalyse as MA
    import switchmodel as S
    m = S.Model()
    st = certify.Strict(m)
    cand = json.load(open(os.path.join(OUT, "differ_fix_candidates.json")))
    good = set(cand["keys"])
    ev = {}
    for f, tag in (("tiersample198_differ.json", "r3-198 own cells"), ("tiersample199_far.json", "r3-199 far span"),
                   ("tiersample200_far.json", "r3-200 far span (--codes)")):
        for v in json.load(open(os.path.join(OUT, f))).values():
            u_, v_ = v["position"][:2]
            k = CS.key_of(u_, v_, st.anc, MA)
            if k:
                ev.setdefault("|".join(map(str, k)), []).append(f"{tag}: {v['verdict']} at {u_}->{v_}")
    tables = collections.defaultdict(set)
    evidence = {}
    for h in cand["switches"]:
        u, v = h.split("->")
        k = CS.key_of(u, v, st.anc, MA)
        ks = "|".join(map(str, k)) if k else None
        if ks not in good:
            continue
        # only an older entry that still disagrees (after overclaim_fix.json has set the corrected cells): run
        # overclaimfix.py first
        why = st.status(u, v)
        if not why.startswith("not: cells differ"):
            continue
        if h in st.iop:
            src, entry = "measured_iopath.json", h
        elif h in st.meas:
            src, entry = "measured_sel.json", h
        elif h in st.dhere:
            src, entry = "measured_drv_here.json", h
        else:
            key, _lab, table = st.class_key(u, v)
            if key is None:
                continue
            if key in table:
                src = {id(st.cls): "measured_class.json", id(st.dcls): "measured_drv_class.json",
                       id(st.ccls): "measured_corner_class.json"}[id(table)]
                entry = key
            elif table is st.ccls and key.rsplit("|", 1)[0] in st.cpool:
                src, entry = "measured_corner_pooled.json", key.rsplit("|", 1)[0]
            else:
                continue
        tables[src].add(entry)
        evidence.setdefault(f"{src}:{entry}", {"goal-D key": ks, "evidence": ev.get(ks, [])})
    json.dump({"_rule": "#63 (Kepler, 2026-12-19): older measurements that disagree with an accepted goal-D class code "
               "re-measured right at its key (r3-198 own cells; r3-199 / r3-200 far span where the model's cells equal "
               "or exceed the code). certify.py drops these entries in goal D only; goal C stays as released.",
               "tables": {k: sorted(v) for k, v in sorted(tables.items())}, "evidence": evidence},
              open(p, "w"), indent=0, sort_keys=True)
    print({k: len(v) for k, v in tables.items()}, "->", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())

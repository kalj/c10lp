#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#59 step 4: the long-wire codes for goal D (opt-in, C10LP_GOALD_LONG=1).

Inputs: the long-wire class keys the solver accepted and the held-out test passed (r3-163,
docs/goal_d/long163/classsolve_accepted_long.json), checked at the far end (r3-165 and its recheck: 0 confirmed missing
far cells); the R24 / C16 hops Quartus has routed (out/longhops_seen.json).  Left out: the 5 keys the far-end check
couldn't resolve, and the keys of switches with rd106027's shape (a code sharing no cell with its siblings and shorter
than theirs: #60 point 18).

Outputs:
  out/longcodes_goald.json {"u->v": [[frame, byte, plane], ...]}: every routed long-wire hop whose key is accepted, its
      class code placed at its own position (switchmodel reads it under C10LP_GOALD_LONG=1 where it has no code of its
      own).  Only routed hops: existence is shown, hop by hop.
  out/longcodes_goald_keys.json: the accepted long-wire keys used (certify's class table for them) and their positions.

  longcert.py
"""
from __future__ import annotations

import collections
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
D = os.path.join(HERE, "docs", "goal_d", "long163")


def unresolved():
    """Switches of the far-end check with a far flag left unexplained (no control build, regular patterns)."""
    import lutpos as LP
    import sdecode as SD
    dec = SD.Decoder()

    def zone(f, r):
        for pp, st in sorted(LP.PLANE_START.items(), key=lambda t: -t[1]):
            if r >= st:
                return dec.zone((f, r - st, pp))
    out = set()
    d = json.load(open(os.path.join(D, "tiersample_long_recheck.json")))
    for h, e in d.items():
        if not isinstance(e, dict):
            continue
        fb = [set(map(tuple, x)) for x in e.get("far set (builds)", [])]
        if len(fb) < 2:
            continue
        fc = set().union(*[set(map(tuple, x)) for x in e.get("far set (controls)", [])]) if e.get("far set (controls)") else set()
        al = {x for x in set.intersection(*fb) - fc if zone(*x) == "routing"}
        if al and not e.get("far set (controls)"):
            out.add(h)
    return out


def main() -> int:
    import basegen as B
    import classsolve as CS
    import muxanalyse as MA
    import routegraph as G
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    acc = json.load(open(os.path.join(D, "classsolve_accepted_long.json")))
    bad_keys = set()
    for h in unresolved():
        k = CS.key_of(*h.split("->"), anc, MA)
        if k:
            bad_keys.add("|".join(map(str, k)))
    mc = json.load(open(os.path.join(OUT, "muxcheck.json")))["flagged"]
    for h, e in mc.items():
        if (e.get("lonely") and len(e["cells"]) < e["siblings' size"] and h.startswith(("R24", "C16"))):
            k = CS.key_of(*h.split("->"), anc, MA)
            if k:
                bad_keys.add("|".join(map(str, k)))
    codes, pos = {}, collections.defaultdict(list)
    # step 4b (r3-168): positions of these keys Quartus honoured in forced builds (exist) join the routed ones
    shown = list(json.load(open(os.path.join(OUT, "longhops_seen.json"))))
    for ex in ("existence168_long.json", "existence169_long.json"):     # r3-168, r3-169
        if os.path.exists(os.path.join(D, ex)):
            shown += json.load(open(os.path.join(D, ex))).get("exists", [])
    for h in sorted(set(shown)):
        u, v = h.split("->")
        k = CS.key_of(u, v, anc, MA)
        ks = "|".join(map(str, k)) if k else None
        if not ks or ks not in acc or ks in bad_keys:
            continue
        pv = CS.parse(v)
        a0 = CS.vanchor(pv[1], pv[2], anc)
        if not a0:
            continue
        cells = [G.cell_of(a0[0] + f, a0[1] + r) for f, r in acc[ks]["code"]]
        if None in cells:
            continue
        codes[h] = [list(c) for c in cells]
        pos[ks].append([pv[1], pv[2]])
    # Kepler on #59 (2026-12-18, blocking for the default): a one-cell code is rd106027's shape. Left out unless its
    # siblings into the same target show it consistent (mapping: out/longcodes_onecell_suspect.json = siblings share a
    # group cell it lacks; no two-cell siblings known = can't tell), or it has been used in a Quartus-identical design.
    # Also left out: positions certify refuses anyway (mux_outliers.json, assoc_hold.json), so the count is certifiable.
    import glob as glob_
    used = set()
    for f in glob_.glob(os.path.join(OUT, "strictval*.json")):
        for r in json.load(open(f)).values():
            if isinstance(r, dict) and r.get("certified") and r.get("identical"):
                used |= set(r.get("switches") or {})
    sus = set(json.load(open(os.path.join(OUT, "longcodes_onecell_suspect.json")))) if os.path.exists(
        os.path.join(OUT, "longcodes_onecell_suspect.json")) else set()
    unk = set(json.load(open(os.path.join(OUT, "longcodes_onecell_unknown.json")))) if os.path.exists(
        os.path.join(OUT, "longcodes_onecell_unknown.json")) else set()
    refused = set(json.load(open(os.path.join(OUT, "mux_outliers.json")))["outliers"]) | set(
        json.load(open(os.path.join(OUT, "assoc_hold.json")))["held"])
    drop = {h for h, c in codes.items() if (len(c) == 1 and (h in sus or h in unk) and h not in used) or h in refused}
    for h in drop:
        u_, v_ = h.split("->")
        pv_ = CS.parse(v_)
        ks_ = "|".join(map(str, CS.key_of(u_, v_, anc, MA)))
        del codes[h]
        if [pv_[1], pv_[2]] in pos.get(ks_, []):
            pos[ks_].remove([pv_[1], pv_[2]])
    pos = {k: ps for k, ps in pos.items() if ps}
    print(f"left out: {len(drop)} positions (one-cell suspect / unknown and not used end to end; refused anyway)")
    keys = {k: dict(acc[k], die_positions_routed=sorted(map(list, {tuple(p) for p in ps}))) for k, ps in pos.items()}
    json.dump({"_rule": "#59 step 4: routed long-wire hops with an accepted, far-end-checked class key; class code at "
                        "the hop's position (C10LP_GOALD_LONG=1)", **codes},
              open(os.path.join(OUT, "longcodes_goald.json"), "w"), indent=0, sort_keys=True)
    json.dump({"_left_out_keys": sorted(bad_keys), "keys": keys},
              open(os.path.join(OUT, "longcodes_goald_keys.json"), "w"), indent=0, sort_keys=True)
    print(f"{len(acc)} accepted long-wire keys, {len(bad_keys)} left out; {len(keys)} keys at {len(codes)} routed hops "
          f"-> out/longcodes_goald.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

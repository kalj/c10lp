#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#71 entry cut (the rule stated on #71, 2026-12-23): a key is in for a position class only if an aimed probe
confirmed it in that class (near verdict; and not flagged by a far-span run); everything else is out for that class.

Reads every probe result (tiersample --at / --farspan JSON files), takes per (key, class) the best verdict
("confirmed" wins), and keeps
  - in out/entry71_codes.json: the switches whose (key, class of the target's position) is confirmed;
  - in out/entry71_keys.json: each key's routed positions in its confirmed classes (keys left with none are dropped).
A far-span flag ("code lacks a far cell" / "code cell not set") on an entered switch removes its (key, class).

  entry71cut.py RESULT.json [...] [--write]   (dry run without --write: counts only)
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
N = re.compile(r"_X(\d+)_Y(\d+)_")


def main() -> int:
    import basegen as B
    import classsolve as CS
    import muxanalyse as MA
    from indegree import pclass
    a = sys.argv[1:]
    files = [f for f in a if not f.startswith("--")]
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    cls_of = lambda x, y: pclass(x, y).split()[0]
    codes = json.load(open(os.path.join(OUT, "entry71_codes.json")))
    keys = json.load(open(os.path.join(OUT, "entry71_keys.json")))
    best, farbad, contra = {}, set(), set()
    pend, conf_sw = collections.defaultdict(set), collections.defaultdict(set)
    for f in files:
        for k, e in json.load(open(f)).items():
            if not isinstance(e, dict) or not e.get("position"):
                continue
            u, v = e["position"][0], e["position"][1]
            m = N.search(v + "_")
            kc = ("|".join(map(str, CS.key_of(u, v, anc, MA))), cls_of(int(m[1]), int(m[2])))
            if "far cells" in e:                         # a far-span run: only its flags count (its sample is the near-confirmed)
                if e["verdict"] in ("code lacks a far cell", "code cell not set"):   # (any switch: fail-closed, also on a rerun)
                    farbad.add((kc, f"{u}->{v}"))
                continue
            if best.get(kc) != "confirmed":
                best[kc] = e["verdict"]
            # fail-closed (Kepler's condition (a), 2026-12-23): a contradicting verdict in any run removes the pair; a
            # "possible extra cell" counts as one unless the same switch was confirmed in a later run (with controls)
            if e["verdict"] in ("code cell not set", "code lacks a far cell"):
                contra.add(kc)
            elif e["verdict"] == "possible extra cell":
                pend[kc].add(f"{u}->{v}")
            elif e["verdict"] == "confirmed":
                conf_sw[kc].add(f"{u}->{v}")
    contra |= {kc for kc, sw in pend.items() if not sw <= conf_sw[kc]}
    ok = {kc for kc, v in best.items() if v == "confirmed"} - {kc for kc, _h in farbad} - contra
    newc, n = {k: v for k, v in codes.items() if k.startswith("_")}, collections.Counter()
    for h, c in codes.items():
        if h.startswith("_"):
            continue
        u, v = h.split("->")
        m = N.search(v + "_")
        kc = ("|".join(map(str, CS.key_of(u, v, anc, MA))), cls_of(int(m[1]), int(m[2])))
        n["switches in" if kc in ok else "switches out"] += 1
        if kc in ok:
            newc[h] = c
    newk = {"_about": keys.get("_about", ""), "keys": {}}
    for k, e in keys["keys"].items():
        pos = [p for p in e.get("die_positions_routed", []) if (k, cls_of(*p)) in ok]
        if pos:
            newk["keys"][k] = dict(e, die_positions_routed=pos)
    print(f"(key, class) measured {len(best)}, confirmed {len(ok)} (far-span flags on entered switches: {len(farbad)}; "
          f"contradicted in some run: {len(contra)}); "
          f"{dict(n)}; keys {len(keys['keys'])} -> {len(newk['keys'])}")
    if "--write" in a:
        newc["_about"] = (codes.get("_about", "") + " | cut 2026-12-23 to the (key, class) pairs an aimed probe confirmed "
                          "(mapping/entry71cut.py)")
        json.dump(newc, open(os.path.join(OUT, "entry71_codes.json"), "w"))
        json.dump(newk, open(os.path.join(OUT, "entry71_keys.json"), "w"))
        print("written: out/entry71_codes.json, out/entry71_keys.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

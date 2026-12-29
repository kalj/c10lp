#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#71 entry cut (the rule stated on #71, 2026-12-23): a key is in for a position class only if an aimed probe
confirmed it in that class (near verdict; and not flagged by a far-span run); everything else is out for that class.

Reads every probe result (tiersample --at / --farspan JSON files), takes per (key, class) the best verdict
("confirmed" wins), and keeps
  - in out/entry71_codes.json: the switches whose (key, class of the target's position) is confirmed;
  - in out/entry71_keys.json: each key's routed positions in its confirmed classes (keys left with none are dropped).
A far-span flag ("code lacks a far cell" / "code cell not set") on an entered switch removes its (key, class).

  entry71cut.py RESULT.json [...] [--name entry78] [--from DIR] [--key-wide] [--write]   (dry run without --write)
  (--from DIR: the entry files before any cut; --key-wide: a key failing in one class is out in all)

#78 (--name entry78, Kepler on #78): the edge-near columns X4-5 / X36-38 are a class of their own (a key is in there only
if confirmed there, #74); a probe counts only if it tested the entry's own code (where the base model prices the PIP the
probe tests the base code: such pairs are counted as "lost to base-code probes", Kepler's point 4, not confirmed).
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
    import lutpos
    name = a[a.index("--name") + 1] if "--name" in a else "entry71"
    files = [f for f in files if f != name]
    e78 = name != "entry71"
    if e78:
        cls_of = lambda x, y: "edgecol" if x in (4, 5, 36, 37, 38) else pclass(x, y).split()[0]
    else:
        cls_of = lambda x, y: pclass(x, y).split()[0]
    # --from DIR: the entry's files before any cut (a re-cut with more probes starts from the whole entry again)
    src = a[a.index("--from") + 1] if "--from" in a else OUT
    files = [f for f in files if f != src]
    codes = json.load(open(os.path.join(src, f"{name}_codes.json")))
    keys = json.load(open(os.path.join(src, f"{name}_keys.json")))
    best, farbad, contra = {}, set(), set()
    rejudged, rejudged_cls = collections.Counter(), collections.Counter()   # confirmations the far rule blocks
    unknown_code = set()                                 # entered PIPs probed with a code that can't be identified
    basecode = collections.defaultdict(set)              # (key, class) -> PIPs probed with the base model's code

    def own_code(h, e):
        """Did the probe test the entry's own code (relative to the probed position's LAB anchor)?"""
        if h not in codes:
            return True                                  # not an entered PIP (a control, a sibling): as before
        # an entered PIP whose tested code can't be told (no code field, no anchor) does not confirm (Kepler on #78,
        # 2026-12-25, item 1: was fail-open)
        if not e.get("code"):
            unknown_code.add(h)
            return False
        a0 = CS.vanchor(e["position"][2], e["position"][3], anc)
        if a0 is None:
            unknown_code.add(h)
            return False
        f0, l0 = a0
        rel = sorted((f - f0, b + lutpos.PLANE_START[p] - l0) for f, b, p in codes[h])
        return rel == sorted(map(tuple, e["code"]))
    pend, conf_sw = collections.defaultdict(set), collections.defaultdict(set)
    for f in files:
        for k, e in json.load(open(f)).items():
            if not isinstance(e, dict) or not e.get("position"):
                continue
            u, v = e["position"][0], e["position"][1]
            m = N.search(v + "_")
            kc = ("|".join(map(str, CS.key_of(u, v, anc, MA))), cls_of(int(m[1]), int(m[2])))
            if e78 and "far cells" in e and e.get("verdict") == "confirmed":
                # Kepler on #78 (2026-12-25): the stored far sets re-judged under lib/farrule.py (the background is
                # already out of them); a confirmation the rule blocks does not count, a "lacks" is a far flag
                import farrule
                fv = farrule.verdict([set(map(tuple, x)) for x in e.get("far set (builds)", [])],
                                     [set(map(tuple, x)) for x in e.get("far set (controls)", [])], set())
                nb = farrule.blocks_confirmation(fv)
                if nb:
                    rejudged[nb] += 1
                    rejudged_cls[(nb, kc[1])] += 1
                    e = dict(e, verdict=nb, **{"far verdict": fv})
            if "far cells" in e:                         # a far-span run: only its flags count (its sample is the near-confirmed)
                if e["verdict"] in ("code lacks a far cell", "far flag (to replicate)", "code cell not set"):   # (any switch: fail-closed, also on a rerun)
                    farbad.add((kc, f"{u}->{v}"))
                if not e78:
                    continue                             # #78: the far-span probe is the aimed probe (its verdict counts)
            if e78 and not own_code(f"{u}->{v}", e):
                basecode[kc].add(f"{u}->{v}")
                continue
            if best.get(kc) != "confirmed":
                best[kc] = e["verdict"]
            # fail-closed (Kepler's condition (a), 2026-12-23): a contradicting verdict in any run removes the pair; a
            # "possible extra cell" counts as one unless the same switch was confirmed in a later run (with controls)
            if e["verdict"] in ("code cell not set", "code lacks a far cell", "far flag (to replicate)"):
                contra.add(kc)
            elif e["verdict"] == "possible extra cell":
                pend[kc].add(f"{u}->{v}")
            elif e["verdict"] == "confirmed":
                conf_sw[kc].add(f"{u}->{v}")
    contra |= {kc for kc, sw in pend.items() if not sw <= conf_sw[kc]}
    ok = {kc for kc, v in best.items() if v == "confirmed"} - {kc for kc, _h in farbad} - contra
    if "--key-wide" in a:
        # #56 re-cut (2026-12-29): a key contradicted or far-flagged in any class is out in every class (r3-284 /
        # r3-288: the same code failed at positions in several classes)
        badk = {k for k, _c in contra} | {k for (k, _c), _h in farbad}
        dropped = {kc for kc in ok if kc[0] in badk}
        print(f"--key-wide: {len(badk)} failing keys remove {len(dropped)} more confirmed (key, class) pairs")
        contra |= dropped
        ok -= dropped
    newc, n = {k: v for k, v in codes.items() if k.startswith("_")}, collections.Counter()
    why_out = collections.Counter()
    for h, c in codes.items():
        if h.startswith("_"):
            continue
        u, v = h.split("->")
        m = N.search(v + "_")
        kc = ("|".join(map(str, CS.key_of(u, v, anc, MA))), cls_of(int(m[1]), int(m[2])))
        n["switches in" if kc in ok else "switches out"] += 1
        if kc not in ok:
            # why it is out (Kepler on #78, 2026-12-26: the gap between entered and kept fully accounted for)
            why_out[("contradicted" if kc in contra else "far flag" if kc in {k for k, _h in farbad}
                      else "far side blocked (not measured / undecided)" if best.get(kc) in ("far side not measured", "far side undecided")
                      else "measured, not confirmed (" + str(best.get(kc)) + ")" if kc in best
                      else "base-code probes only" if kc in basecode else "not probed / not probeable", kc[1])] += 1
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
    if e78:
        only = {kc for kc in basecode if kc not in best}
        print(f"(key, class) probed only with the base model's code (lost to base-code probes, Kepler's point 4): "
              f"{len(only)}; by class {dict(collections.Counter(c for _k, c in only))}")
        print(f"confirmed by class: {dict(collections.Counter(c for _k, c in ok))}")
        print(f"confirmations blocked by the far rule (lib/farrule.py): {dict(rejudged)}; by class "
              f"{dict(sorted(rejudged_cls.items()))}")
        tot = collections.Counter()
        for (w, c), k in why_out.items():
            tot[w] += k
        print("entered PIPs out, by reason:", dict(tot.most_common()))
        print("  by reason and class:", dict(sorted(why_out.items())))
        print(f"entered PIPs whose tested code can't be identified (no code / no anchor; not counted): {len(unknown_code)}")
    if "--write" in a:
        newc["_about"] = (codes.get("_about", "") + " | cut to the (key, class) pairs an aimed probe confirmed "
                          "(mapping/entry71cut.py)")
        json.dump(newc, open(os.path.join(OUT, f"{name}_codes.json"), "w"))
        json.dump(newk, open(os.path.join(OUT, f"{name}_keys.json"), "w"))
        print(f"written: out/{name}_codes.json, out/{name}_keys.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

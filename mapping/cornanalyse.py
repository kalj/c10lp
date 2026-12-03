#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Corner class table (goal C, R3): turns R4 -> C4, C4 -> R4, C4 -> C4 peeled from Quartus's corpus builds
(mapping/peel.py --drivers -> out/peeled_corner.json).  A turn's code: its cells relative to the leftmost of its
candidate driver LABs (mapping/corner.py keys), in frames that LAB's windows cover.  Accepted for the class of that
LAB when identical at >= 3 positions and every other measurement of the key a superset (a stray).
Output: out/measured_corner_class.json {"<kind>|<corner key>|<class>": {"code": [[f, r]], "positions": [...]}}.

  cornanalyse.py
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import basegen as B  # noqa: E402
import corner as CO  # noqa: E402
import muxanalyse as MA  # noqa: E402

OUT = os.path.join(HERE, "out")


def canon(u: str, v: str, anc: dict):
    """(class key, reference LAB, (anchor frame, anchor line)) of a turn, or None."""
    ks = [(kd, key, lab, fr) for kd, key, lab, fr in CO.keys(u, v) if lab in anc]
    if not ks:
        return None
    kd, key, lab, _fr = min(ks, key=lambda k: k[2])
    return f"{kd}|{key}|{MA.pclass(*lab)}", lab


def main() -> int:
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    pc = json.load(open(os.path.join(OUT, "peeled_corner.json")))
    bycls = collections.defaultdict(list)
    for h, ms in pc.items():
        u, v = h.split("->")
        c = canon(u, v, anc)
        if not c:
            continue
        k, lab = c
        f0, l0 = anc[lab]
        for code, _name in ms:
            cells = set()
            for lab_, (f, r) in code:                    # to the reference LAB's anchor (same physical frames)
                fa, la = anc[tuple(lab_)]
                cells.add((fa + f - f0, la + r - l0))
            bycls[k].append((tuple(sorted(cells)), lab))
    acc, rej = {}, collections.Counter()
    for k, ms in bycls.items():
        ok = None
        for code, _n in collections.Counter(c for c, _p in ms).most_common():
            pos = {p for c2, p in ms if c2 == code}
            if len(pos) >= 3 and all(set(code) <= set(c2) for c2, _p in ms):
                ok = (code, sorted(pos))
                break
        if ok:
            acc[k] = {"code": [list(x) for x in ok[0]], "positions": [list(p) for p in ok[1]]}
        else:
            rej["fewer than 3 positions" if len({p for _c, p in ms}) < 3 else "disagreement"] += 1
    json.dump(acc, open(os.path.join(OUT, "measured_corner_class.json"), "w"), separators=(",", ":"))
    print(f"corner class table: {len(acc)} codes accepted, not yet: {dict(rej)} -> out/measured_corner_class.json")
    pooled(bycls)
    return 0


def regular(cl: str) -> bool:
    """A regular position class (x mod 8, y mod 4): not a special column or edge row."""
    return cl[0] == "x" and "Y" not in cl


def pooled(bycls: dict) -> None:
    """The pooled corner table (the user's decision, 2026-12-03): corner codes don't depend on the position class
    (keys accepted in 2+ classes: 463 of 467 identical everywhere; the 4 exceptions all in column X29, a special
    column), so a turn is accepted for every regular class when its code is identical at >= 3 positions in >= 2
    regular classes and every measurement of the key in any regular class is that code or a superset (a stray).
    Special columns / edge rows stay per class (measured_corner_class.json).  Watched: a key accepted before and now
    contradicted is logged in out/corner_pooled_broken.json (the rule broken) and dropped.
    Output: out/measured_corner_pooled.json {"<kind>|<corner key>": {"code", "positions", "classes"}}."""
    import time
    pp = os.path.join(OUT, "measured_corner_pooled.json")
    prev = json.load(open(pp)) if os.path.exists(pp) else {}
    by = collections.defaultdict(list)
    for k, ms in bycls.items():
        base, cl = k.rsplit("|", 1)
        if regular(cl):
            by[base] += [(c, p, cl) for c, p in ms]
    acc, rej, broken = {}, collections.Counter(), []
    for base, ms in by.items():
        code = collections.Counter(c for c, _p, _cl in ms).most_common(1)[0][0]
        pos = sorted({p for c, p, _cl in ms if c == code})
        cls_ = sorted({cl for c, _p, cl in ms if c == code})
        agree = all(set(code) <= set(c) for c, _p, _cl in ms)
        if len(pos) >= 3 and len(cls_) >= 2 and agree:
            acc[base] = {"code": [list(x) for x in code], "positions": [list(p) for p in pos], "classes": cls_}
            continue
        rej["disagreement" if not agree else "fewer than 3 positions / 2 classes"] += 1
        if base in prev and not agree:
            odd = sorted({(c, p, cl) for c, p, cl in ms if not set(map(tuple, prev[base]["code"])) <= set(c)})
            broken.append({"key": base, "time": time.strftime("%Y-%m-%d %H:%M"), "accepted code": prev[base]["code"],
                           "contradicting": [[list(map(list, c)), list(p), cl] for c, p, cl in odd]})
    json.dump(acc, open(pp, "w"), separators=(",", ":"))
    print(f"corner pooled table: {len(acc)} keys accepted for every regular class, not yet: {dict(rej)} -> "
          f"out/measured_corner_pooled.json")
    if broken:
        bp = os.path.join(OUT, "corner_pooled_broken.json")
        old = json.load(open(bp)) if os.path.exists(bp) else []
        json.dump(old + broken, open(bp, "w"), indent=1)
        print(f"RULE BROKEN: {len(broken)} pooled corner code(s) contradicted by a measurement and dropped "
              f"-> out/corner_pooled_broken.json")


if __name__ == "__main__":
    sys.exit(main())

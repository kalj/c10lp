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
    return 0


if __name__ == "__main__":
    sys.exit(main())

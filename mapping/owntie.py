#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#69 Part B: cells no code owns, tied to the coded hop they come with.

1. Decode N Quartus corpus builds with sdecode's ownership mode (C10LP_OWN=1: every priced switch, candidate and solved
   codes): the unknown cells in a LAB routing area that lie only near hops we have a code for (the select area of the
   hop's target: frames -19..-13 / +12..+15, rows -66..+3 from its anchor).
2. Across the corpus index, for each such cell, the coded hop whose use coincides with it best (Jaccard of the build
   sets).  A cell set exactly with one hop (>= 0.9, >= MINB builds each) may be a cell that hop's code lacks: if the hop
   is certified, it is held until an aimed build decides (tiersample --farspan with controls).  A tie is a prompt for a
   hold and a measurement, not a verdict: of the first three ties (about 10 builds each) two were shared context in
   corpus designs, absent from aimed builds (Kepler on #69, 2026-12-22; docs/goal_d/unowned_cells.json).

  owntie.py [--builds N] [--minb B] [--strict]   -> out/owntie.json and a summary (needs C10LP_GOALD=1 C10LP_OWN=1, the
  own cache; with --strict, C10LP_OWN unset: the strict decode's unknown cells, an upper bound)
"""
from __future__ import annotations

import collections
import glob
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    import basegen as B
    import certify
    import classsolve as CS
    import lutpos
    import sdecode
    import switchmodel as S
    a = sys.argv[1:]
    # --strict (Kepler on #71, 2026-12-22): decode with the strict decoder (certified codes only) instead, so cells that
    # only an uncertified hop's model code explains (r3-253: such codes can be wrong) stay unknown and are tested too;
    # 'coded hops' are still every priced switch (the ownership cache)
    strict_mode = "--strict" in a
    if os.environ.get("C10LP_GOALD") != "1" or (os.environ.get("C10LP_OWN") == "1") == strict_mode:
        raise SystemExit("needs C10LP_GOALD=1 and C10LP_OWN=1 (sdecode's ownership cache), or --strict without C10LP_OWN")
    nb = int(a[a.index("--builds") + 1]) if "--builds" in a else 40
    minb = int(a[a.index("--minb") + 1]) if "--minb" in a else 4
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    own = set(json.load(open(os.path.join(OUT, "own_switches_goald.json"))))
    rbfs = sorted(glob.glob(os.path.join(OUT, "fuzz_corpus", "*.rbf")))
    rbfs = random.Random(69).sample(rbfs, min(nb, len(rbfs)))
    d = sdecode.Decoder()
    cand = collections.defaultdict(set)
    for f in rbfs:
        rj = f.replace(".rbf", ".route.json")
        if not os.path.exists(rj):
            continue
        r = d.decode(open(f, "rb").read())
        hops = set()
        for path in json.load(open(rj)).get("paths", {}).values():
            ns = [x[0] for x in path if isinstance(x, list) and x and isinstance(x[0], str)]
            hops |= set(zip(ns, ns[1:]))
        near = []
        for u, v in hops:
            pv = CS.parse(v)
            an = CS.vanchor(pv[1], pv[2], anc) if pv else None
            if an:
                near.append((an, (u, v), f"{u}->{v}" in own))
        for c in r["unknown"]:
            if isinstance(c[0], str):
                continue
            fr, row = c[0], c[1] + lutpos.PLANE_START[c[2]]
            hs = [(h, ok) for (f0, l0), h, ok in near if (-19 <= fr - f0 <= -13 or 12 <= fr - f0 <= 15) and -66 <= row - l0 <= 3]
            if hs and all(ok for _h, ok in hs):
                cand[fr * CS.ROW + row] |= {h for h, _ok in hs}
    print(f"{len(rbfs)} builds decoded; {len(cand)} distinct unknown cells next to coded hops only", flush=True)
    ix = CS.load_index()
    want = {h for hs in cand.values() for h in hs}
    cin, hin = collections.defaultdict(set), collections.defaultdict(set)
    for b in range(len(ix["cells"])):
        s = set(ix["cells"][b].tolist())
        for c in cand:
            if c in s:
                cin[c].add(b)
        for h in ix["hops"][b]:
            if h in want:
                hin[h].add(b)
    st = certify.Strict(S.Model())
    res, ties = collections.Counter(), []
    for c, hs in cand.items():
        best = max(hs, key=lambda h: len(cin[c] & hin[h]) / max(1, len(cin[c] | hin[h])))
        both, cb, hb = len(cin[c] & hin[best]), len(cin[c]), len(hin[best])
        if hb < minb or cb < minb:
            res["too few builds"] += 1
            continue
        j = both / max(1, len(cin[c] | hin[best]))
        if j < 0.9:
            res["partly with a coded hop" if j >= 0.5 else "not tied to a coded hop"] += 1
            continue
        h = f"{best[0]}->{best[1]}"
        status = st.status(*best)
        res["tied, hop certified" if not status.startswith("not") else "tied, hop not certified"] += 1
        ties.append({"cell": list(divmod(c, CS.ROW)), "hop": h, "status": status, "builds": [both, cb, hb], "jaccard": round(j, 3)})
    json.dump({"summary": dict(res), "ties": ties}, open(os.path.join(OUT, "owntie.json"), "w"), indent=1)
    print(dict(res))
    for t in ties:
        if not t["status"].startswith("not"):
            print("  certified:", t["hop"], t["cell"], t["builds"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""For each missed seeded drop of a corpuscheck run (its "seeded misses"), which hop's code explained the dropped cell
(Kepler on #71, 2026-12-22): in the same builds the check used (deterministic sample, pin-sourced builds skipped), every
hop of the build (index hops and long-wire hops) whose cells contain the dropped cell, with the cells' source (solved
code or the switch model's) and the hop's certify status.

  whyexpl.py CORPUSCHECK.json[.gz] [--narrow]   (--narrow: long hops' cells inside the tested mux's select area don't
                                                 count, as corpuscheck since f0bad29)
      -> out/whyexpl.json and a summary: explaining hops by kind, source and status
"""
from __future__ import annotations

import collections
import gzip
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    os.environ["C10LP_GOALD"] = "1"
    import basegen as B
    import certify
    import classsolve as CS
    import corpuscheck as C
    import lutpos
    import muxanalyse as MA
    import switchmodel as S
    p = sys.argv[1]
    misses = json.load(gzip.open(p) if p.endswith(".gz") else open(p)).get("seeded misses", [])
    narrow = "--narrow" in sys.argv
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    acc = json.load(open(os.path.join(OUT, "measured_classsolve_accepted.json")))
    ix = CS.load_index()
    C._EXPL.update(ix=ix, acc=acc, anc=anc, CS=CS, MA=MA, kof={}, memo={})
    m = S.Model()
    st = certify.Strict(m)
    want = {tuple(x["hop"].split("->")) for x in misses}
    uses = collections.defaultdict(list)
    for b, hs in enumerate(ix["hops"]):
        for h in hs:
            if h in want:
                uses[h].append(b)
    out, summary = [], collections.Counter()
    for x in misses:
        u, v = x["hop"].split("->")
        pv = CS.parse(v)
        f0, l0 = CS.vanchor(pv[1], pv[2], anc)
        cell = tuple(x["dropped"])
        with_ = uses.get((u, v), [])
        if not u.startswith("LE_BUFFER"):
            with_ = [b for b in with_ if any(h[1] == u for h in ix["hops"][b]) or any(h[1] == u for h in C.long_hops(b))]
        if len(with_) > C.WCAP:
            with_ = random.Random(C._seed(u, v, 1)).sample(with_, C.WCAP)
        expl = collections.Counter()
        for b in with_:
            longs = set(C.long_hops(b))
            for h in tuple(ix["hops"][b]) + tuple(longs):
                if h == (u, v):
                    continue
                k = CS.key_of(h[0], h[1], anc, MA)
                ks = "|".join(map(str, k)) if k else None
                c = acc.get(ks)
                if c:
                    pa = CS.parse(h[1])
                    a = CS.vanchor(pa[1], pa[2], anc) if pa else None
                    cells = {(a[0] + fr - f0, a[1] + rr - l0) for fr, rr in c["code"]} if a else set()
                    src = "solved code"
                else:
                    try:
                        mb = m.bits(h[0], h[1]) or ()
                    except Exception:                    # noqa: BLE001
                        mb = ()
                    cells = {(f - f0, i + lutpos.PLANE_START[pl] - l0) for f, i, pl in mb}
                    src = "switch model"
                if cell not in cells:
                    continue
                inside = (-19 <= cell[0] <= -13 or 12 <= cell[0] <= 15) and -66 <= cell[1] <= 3
                if narrow and h in longs and inside:
                    continue
                expl[(f"{h[0]}->{h[1]}", "long" if h in longs else "index", src)] += 1
        rows = []
        for (h, kind, src), n in expl.most_common():
            s_ = st.status(*h.split("->"))
            rows.append({"hop": h, "kind": kind, "source": src, "builds": n, "of": len(with_), "status": s_})
            summary[(kind, src, "certified" if not s_.startswith("not") else "not certified")] += 1
        out.append({"miss": x["hop"], "dropped": list(cell), "explained by": rows})
    json.dump(out, open(os.path.join(OUT, "whyexpl.json"), "w"), indent=1)
    print(f"{len(misses)} misses; explaining hops by (kind, source, certified): {dict(summary)}")
    for r in out[:8]:
        print(" ", r["miss"], r["dropped"], [(e["hop"], e["kind"], e["source"], e["status"][:20]) for e in r["explained by"][:2]])
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#78 step 3: entry candidates for the R4 / C4 driver muxes, by #71's rules (2026-12-21's dry run for lines):
per target wire v (R4 / C4), with the inputs Quartus is seen to use (existence data):
  - every observed input's class key accepted by the sibling-window solve (r3-226, ACCEPTED), none contradicted;
  - the codes (relative to v's anchor) pairwise distinct;
  - the static check (drvcheck.flags, refined rule) flags no input.
Candidates are the muxes passing all three; their new switches are the inputs not in today's strict table.

  drvcand.py ACCEPTED.json[.gz] [--out NAME]   -> out/NAME_candidates.json ({v: {u: code}}; NAME default entry78) and a summary
"""
from __future__ import annotations

import collections
import glob
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    import basegen as B
    import classsolve as CS
    import drvcheck as D
    import muxanalyse as MA
    p = sys.argv[1]
    acc = json.load(gzip.open(p) if p.endswith(".gz") else open(p))
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    obs = set()
    for f in glob.glob(os.path.join(HERE, "docs", "goal_d", "existence*.json*")):
        obs |= set(json.load(gzip.open(f) if f.endswith(".gz") else open(f)).get("exists", []))
    ins = collections.defaultdict(set)
    for h in obs:
        u, v = h.split("->")
        if v.startswith(("R4_", "C4_")):
            ins[v].add(u)
    strict = set(json.load(open(os.path.join(OUT, "strict_switches_goald.json"))))
    held = json.load(open(os.path.join(OUT, "assoc_hold.json")))
    hk, hs = set(held.get("held_class_keys", {})), set(held.get("held", {}))
    why, cand, new = collections.Counter(), {}, 0
    for v, us in sorted(ins.items()):
        code = {}
        for u in us:
            k = CS.key_of(u, v, anc, MA)
            ks = "|".join(map(str, k)) if k else None
            e = acc.get(ks) if ks else None
            if not e or ks in hk or e.get("contradicted"):
                break
            code[u] = frozenset(map(tuple, e["code"]))
        else:
            if len(set(code.values())) < len(code):
                why["codes not distinct"] += 1
                continue
            if D.flags({u: set(c) for u, c in code.items()}, v, True):
                why["static check flags an input"] += 1
                continue
            nn = [u for u in code if f"{u}->{v}" not in strict and f"{u}->{v}" not in hs]
            if not nn:
                why["complete already (every input certified)"] += 1
                continue
            cand[v] = {u: sorted(map(list, c)) for u, c in code.items()}
            new += len(nn)
            why["candidate"] += 1
            continue
        why["an input not accepted (or held / contradicted)"] += 1
    name = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "entry78"   # #56: its own file
    json.dump(cand, open(os.path.join(OUT, f"{name}_candidates.json"), "w"))
    kinds = collections.Counter(f"{u.split('_X')[0]}->{v.split('_X')[0]}" for v, cs in cand.items() for u in cs
                                if f"{u}->{v}" not in strict)
    print(f"{len(ins)} R4 / C4 target wires with observed inputs: {dict(why)}; {len(cand)} candidate muxes, {new} new switches "
          f"{dict(kinds.most_common(8))} -> out/{name}_candidates.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#71 entry (Kepler's conditions, Karl's option B): from the dry run (r3-245: corpuscheck --entry over the candidate
line muxes) to the files behind the C10LP_ENTRY71 flag (off by default).

  - a mux with any input the corpus check flagged ('missing') stays out entirely;
  - of the rest, only inputs the check could check enter (Kepler's condition 2): >= MINWITH builds with the hop that
    aren't pin-sourced, and >= 2 sibling inputs with known codes routed into the target (corpuscheck's rules);
  - only switches the strict table doesn't hold already (the others are certified as they are), and never a held one.

  entry71.py CANDIDATES.json RESULTS_DIR[:DIR...] [--name NAME]   (corpuscheck*_chunk*.json.gz of each run; a flag in any run counts)
      -> out/entry71_codes.json ({u->v: absolute cells}, switchmodel's form) and out/entry71_keys.json
         ({"keys": {class key: {code, die_positions_routed}}}, certify's form) and a summary
"""
from __future__ import annotations

import collections
import glob
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
# --name NAME (#78): write out/NAME_codes.json / NAME_keys.json (default entry71)
NAME = sys.argv[sys.argv.index("--name") + 1] if "--name" in sys.argv else "entry71"


def flagged_inputs(dirs: str) -> tuple[set, int]:
    """The inputs kept out of an entry: every hop flagged ('findings') or undecided ('undecided', the three-way control
    rule's 'set in some controls', Kepler on #95: not passed until a probe decides) in ANY corpus check run of the
    ':'-separated result directories (Karl / Kepler, 2026-12-22: r3-250's check was weaker than r3-245's, so the union
    of their flags is the conservative set).  -> (hops, number of result files)."""
    out, n = set(), 0
    for d in dirs.split(":"):
        for f in glob.glob(os.path.join(d, "corpuscheck*_chunk*.json.gz")):
            n += 1
            r = json.load(gzip.open(f))
            out |= {x["hop"] for x in r["findings"]} | {x["hop"] for x in r.get("undecided", [])}
    return out, n


def main() -> int:
    import basegen as B
    import classsolve as CS
    import corpuscheck as CC
    import lutpos
    import muxanalyse as MA
    import routegraph as G
    cand = json.load(open(sys.argv[1]))
    flagged, nfiles = flagged_inputs(sys.argv[2])
    print(f"{nfiles} result files, {len(flagged)} flagged or undecided inputs (union)", flush=True)
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    strict = set(json.load(open(os.path.join(OUT, "strict_switches_goald.json"))))
    held = set(json.load(open(os.path.join(OUT, "assoc_hold.json"))).get("held", {}))
    ix = CS.load_index()
    want = set(cand)
    inputs = {u for ins in cand.values() for u in ins}
    # one pass (r3-255: per-mux and per-input rescans of the whole table never finished on benny's index):
    # the builds using each candidate hop, the routed sources per target, and the builds where an input wire is driven
    uses = collections.defaultdict(list)
    routed_by_v = collections.defaultdict(set)
    driven = collections.defaultdict(set)
    for b, hs in enumerate(ix["hops"]):
        for h in hs:
            if h[1] in want:
                uses[h].append(b)
                routed_by_v[h[1]].add(h[0])
            if h[1] in inputs:
                driven[h[1]].add(b)
    # long-wire hops count as drivers too, as in corpuscheck: one pass over the long-hop index's arrays collects, per
    # candidate input wire, the builds where a long hop drives it (benny on r3-255: calling long_hops() per input and
    # build rebuilt each build's ~1,440-hop tuple millions of times on its 161,911-build index)
    import numpy as np
    import pickle
    pi = os.path.join(OUT, "long_hops_index.pkl")
    if os.path.exists(pi):
        li = pickle.load(open(pi, "rb"))
        if li.get("fmt") == 2:
            ids = {i: n for i, n in enumerate(li["nodes"]) if n in inputs}
            want_ids = np.array(sorted(ids), dtype=np.int32)
            bidx = {n if n.endswith(".route.json") else n + ".route.json": b for b, n in enumerate(ix["names"])}
            for name, arr in li["hops"].items():
                b = bidx.get(name)
                if b is None or not len(arr):
                    continue
                for i in np.unique(arr[np.isin(arr[:, 1], want_ids), 1]).tolist():
                    driven[ids[i]].add(b)
            del li
    def is_driven(b, u):
        return b in driven[u]
    n = collections.Counter()
    codes, keys = {}, {}
    for v, ins in cand.items():
        hops = [f"{u}->{v}" for u in ins]
        if any(h in flagged for h in hops):
            n["muxes out: an input flagged by the corpus check"] += 1
            continue
        n["muxes in"] += 1
        routed = routed_by_v[v]
        pv = CS.parse(v)
        an = CS.vanchor(pv[1], pv[2], anc)
        for u, code in ins.items():
            h = f"{u}->{v}"
            bs = uses.get((u, v), [])
            if not u.startswith("LE_BUFFER"):
                bs = [b for b in bs if is_driven(b, u)]
            sibs = len((routed & set(ins)) - {u})            # siblings with known codes (the candidate mux's inputs)
            if len(bs) < CC.MINWITH or sibs < 2:
                n["inputs out: not checkable"] += 1
                continue
            if h in strict:
                n["inputs already certified"] += 1
                continue
            if h in held:
                n["inputs out: held"] += 1                # entry never overrides a hold
                continue
            k = CS.key_of(u, v, anc, MA)
            ks = "|".join(map(str, k))
            cells = []
            for fr, rr in code:
                c = G.cell_of(an[0] + fr, an[1] + rr)
                if c is None:
                    break
                cells.append(list(c))
            else:
                codes[h] = cells
                e = keys.setdefault(ks, {"code": code, "die_positions_routed": []})
                e["die_positions_routed"].append([pv[1], pv[2]])
                n["inputs entered (new switches)"] += 1
                continue
            n["inputs out: a cell with no valid byte"] += 1
    json.dump(dict(codes, _about="#71 entry (C10LP_ENTRY71, off by default): mapping/entry71.py"),
              open(os.path.join(OUT, f"{NAME}_codes.json"), "w"), indent=0, sort_keys=True)
    json.dump({"_about": "#71 entry keys (C10LP_ENTRY71): mapping/entry71.py", "keys": keys},
              open(os.path.join(OUT, f"{NAME}_keys.json"), "w"), indent=0, sort_keys=True)
    print(dict(n), "| keys:", len(keys))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Takes single switches out of an entry (out/<name>_codes.json, out/<name>_keys.json): for switches without enough evidence at their own position (#56, Kepler, 1 Jan).

  entrycutpos.py NAME CUT.json[.gz] [--write]     CUT: a list of "u->v", or {"cut": [...]}

A switch leaves the codes file, and its target's position leaves its key, so that neither the router nor the certifier has it from this entry.  A switch of
the keys file that the codes file lacks (the model had its code already) is counted, and stays."""
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    import basegen as B
    import classsolve as CS
    import muxanalyse as MA
    name, f = sys.argv[1:3]
    cut = json.load(gzip.open(f) if f.endswith(".gz") else open(f))
    cut = set(cut["cut"] if isinstance(cut, dict) else cut)
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    codes, keys = (json.load(open(os.path.join(OUT, f"{name}_{w}.json"))) for w in ("codes", "keys"))
    if cut - set(codes):
        raise SystemExit(f"{len(cut - set(codes))} switches to cut aren't in the entry, e.g. {sorted(cut - set(codes))[:3]}")
    at = lambda h: ("|".join(map(str, CS.key_of(*h.split("->"), anc, MA))), *map(int, re.search(r"_X(\d+)_Y(\d+)_", h.split("->")[1]).groups()))  # noqa: E731
    gone, stay = {at(h) for h in cut}, {at(h) for h in codes if not h.startswith("_") and h not in cut}
    if len(gone) != len(cut) or gone & stay:
        raise SystemExit("a key and a position don't name one switch: nothing can be cut by position")
    new, n, model = {}, 0, 0
    for k, e in keys["keys"].items():
        pos = [p for p in e["die_positions_routed"] if (k, *p) not in gone]
        n += len(e["die_positions_routed"]) - len(pos)
        model += sum((k, *p) not in stay for p in pos)
        if pos:
            new[k] = dict(e, die_positions_routed=pos)
    if n != len(cut):
        raise SystemExit(f"{len(cut)} switches to cut, {n} positions found in the keys")
    left = {h: c for h, c in codes.items() if h not in cut}
    print(f"{name}: {len(codes) - 1} switches -> {len(left) - 1} ({len(cut)} cut); keys {len(keys['keys'])} -> {len(new)}; positions in the keys file only: {model}")
    if "--write" in sys.argv:
        json.dump(left, open(os.path.join(OUT, f"{name}_codes.json"), "w"))
        json.dump(dict(keys, keys=new), open(os.path.join(OUT, f"{name}_keys.json"), "w"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

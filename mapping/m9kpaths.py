#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M8: path library for the M9K, as iopaths.json is for the pins: complete corpus routes (m9kcorpus.py, Quartus's .rcf)
whose every hop is priced, so nextpnr can use them as pseudo-paths and the assembler knows their cells:
  address: LE_BUFFER of a LAB -> R4/C4/... -> LOCAL_INTERCONNECT line of the M9K (then the address mux, m9k_addr.json)
  data:    M4K_BUFFER of the M9K -> R4/C4/... -> LOCAL_INTERCONNECT line of a LAB
Pricing: hops into the M9K's local interconnect from m9k_taps.json, M4K_BUFFER -> R4/C4 from m9k_hops.json (keys
with >= 3 uses and no cell change: the driver mux's default selects the M9K output), everything else from the switch
model.  Keys: "X13_Y10|<start node>|<end node>" -> nodes.

  m9kpaths.py       -> out/m9kpaths.json {"address": {...}, "data": {...}}
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import switchmodel as S  # noqa: E402

OUT = os.path.join(HERE, "out")
N = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")


def pricer():
    m = S.Model()
    taps = json.load(open(os.path.join(OUT, "m9k_taps.json")))["taps"]
    hops = json.load(open(os.path.join(OUT, "m9k_hops.json")))["hops"]

    def priced(u, v, sx, sy) -> bool:
        mu, mv = N.match(u), N.match(v)
        if not mu or not mv:
            return False
        if mv[1] == "LOCAL_INTERCONNECT" and (int(mv[2]), int(mv[3])) == (sx, sy):
            return f"{int(mv[4])}|{mu[1]}|{int(mu[4])}|{int(mu[2]) - sx}|{int(mu[3]) - sy}" in taps
        if mu[1] == "M4K_BUFFER":
            e = hops.get("|".join(map(str, (mu[1], int(mu[4]), 0, 0, mv[1], int(mv[4]), int(mv[2]) - sx,
                                             int(mv[3]) - sy))))
            return bool(e) and e[1] >= 3 and not e[0]
        try:
            return m.bits(u, v) is not None
        except Exception:
            return False
    return priced


def main() -> int:
    priced = pricer()
    lib = {"address": {}, "data": {}}
    st = collections.Counter()
    for f in sorted(glob.glob(os.path.join(OUT, "c10_016__romx-*.rcfroutes.json"))):
        sx, sy = map(int, re.search(r"romx-X(\d+)_Y(\d+)", f).groups())
        site = f"X{sx}_Y{sy}"
        for sig, bl in json.load(open(f))["nets"].items():
            for b in bl:
                p, d = b["path"], b["dest"][1]
                if d.startswith("PORTAADDR"):
                    kind = "address"
                    i = next((j for j, x in enumerate(p) if x.startswith("LE_BUFFER")), None)
                    if i is None:
                        continue
                    p = p[i:]
                elif sig.startswith("altsyncram") and p and p[0].startswith("M4K_BUFFER") and \
                        p[-1].startswith("LOCAL_INTERCONNECT"):
                    kind = "data"
                else:
                    continue
                ok = len(p) >= 2 and all(priced(u, v, sx, sy) for u, v in zip(p, p[1:]))
                st[(kind, ok)] += 1
                if ok:
                    lib[kind].setdefault(f"{site}|{p[0]}|{p[-1]}", p)
    json.dump(lib, open(os.path.join(OUT, "m9kpaths.json"), "w"), indent=0)
    sites = collections.Counter(k.split("|")[0] for k in lib["address"])
    print(f"address paths {len(lib['address'])}, data paths {len(lib['data'])}, over {len(sites)} sites; "
          f"branches {dict(st)} -> out/m9kpaths.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

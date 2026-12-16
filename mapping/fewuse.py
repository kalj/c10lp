#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""How much a validation batch exercised the keys with 1-2 switches on the die (#51, Kepler): certified designs with at
least one switch certified by such a key (status "solved for its class" and its solved key carrying "die_positions" in
the accepted table), and the distinct such keys.

  fewuse.py BATCH.json [BATCH.json ...]
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    acc = json.load(open(os.path.join(HERE, "out", "measured_classsolve_accepted.json")))
    few = {k for k, e in acc.items() if "die_positions" in e}
    for f in sys.argv[1:]:
        d = json.load(open(f))
        cert = [r for r in d.values() if r.get("certified")]
        used, keys, ident = 0, set(), 0
        for r in cert:
            ks = {e.get("solved key") for e in (r.get("switches") or {}).values()
                  if isinstance(e, dict) and str(e.get("status", "")).startswith("solved for its class")}
            ks &= few
            if ks:
                used += 1
                keys |= ks
                ident += bool(r.get("identical"))
        print(f"{os.path.basename(f)}: {len(cert)} certified, {used} use a 1-2-position key ({ident} of them Quartus-identical), "
              f"{len(keys)} distinct such keys")
    return 0


if __name__ == "__main__":
    sys.exit(main())

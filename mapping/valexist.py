#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Existence from validation (#72): every switch used in a certified design whose Quartus cross-check (our routing
forced) was byte-identical: Quartus honoured each hop of it.  Reads the committed (git-tracked) validation records
out/strictval*.json only, so anyone can reproduce the file from the repository (Kepler on #72, 2026-12-21: the first
version, written ad hoc, read uncommitted local records too).

  valexist.py          -> docs/goal_d/existence_validation.json.gz and a summary
  valexist.py --check  -> exit 1 if the committed file differs from what the committed records give
"""
from __future__ import annotations

import gzip
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DST = os.path.join(HERE, "docs", "goal_d", "existence_validation.json.gz")


def records() -> list[str]:
    out = subprocess.run(["git", "ls-files", "out/strictval*.json"], cwd=HERE, capture_output=True, text=True).stdout
    return [os.path.join(HERE, p) for p in out.split() if p]


def collect() -> tuple[set, int, int]:
    """-> (switches, records read, certified identical designs)."""
    sw, ndes = set(), 0
    files = records()
    for f in files:
        try:
            d = json.load(open(f))
        except (OSError, ValueError):
            continue
        for _k, e in (d.items() if isinstance(d, dict) else ()):
            if not isinstance(e, dict) or str(e.get("certified")) != "True" or str(e.get("identical")) != "True":
                continue
            s = e.get("switches")
            if isinstance(s, dict):
                hs = list(s)
            elif isinstance(s, list):
                hs = [h if isinstance(h, str) else h[0] for h in s]
            else:
                continue
            ndes += 1
            sw |= {h for h in hs if isinstance(h, str) and h.count("->") == 1}
    return sw, len(files), ndes


def main() -> int:
    sw, nf, nd = collect()
    if "--check" in sys.argv:
        have = set(json.load(gzip.open(DST))["exists"]) if os.path.exists(DST) else set()
        ok = have == sw
        print(f"existence_validation: {len(have)} in the file, {len(sw)} from {nd} identical certified designs in {nf} "
              f"committed records; only in the file {len(have - sw)}, missing {len(sw - have)} -> {'PASS' if ok else 'FAIL'}")
        return 0 if ok else 1
    json.dump({"_what": "switches used in certified designs whose Quartus cross-check (our routing forced) was "
                        "byte-identical: Quartus honoured every hop (mapping/valexist.py, committed out/strictval*.json)",
               "exists": sorted(sw), "refused": {}}, gzip.open(DST, "wt"))
    print(f"{len(sw)} switches from {nd} identical certified designs in {nf} committed records -> {DST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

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

import collections
import gzip
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DST = os.path.join(HERE, "docs", "goal_d", "existence_validation.json.gz")


def records() -> list[str]:
    # (records over ~40 MB are committed gzipped, out/strictval*.json.gz: GitHub's 100 MB limit, r3-303 at 97 MB)
    out = subprocess.run(["git", "ls-files", "out/strictval*.json", "out/strictval*.json.gz"], cwd=HERE,
                         capture_output=True, text=True).stdout
    return [os.path.join(HERE, p) for p in out.split() if p]


SKIPPED = {}                                             # why designs were left out (printed with the summary)


WIRE = ("R4_", "C4_", "R24_", "C16_")


def leads_on(hs: list) -> set:
    """The switches of one design that are evidence.  The lists come from decoded files, so a cell pair the model gives to
    two switches is read as both (#74, 2026-12-31: LE_BUFFER_X5_Y4 I31 -> C4_X5_Y0 I45, and a ghost -> I23).  A wire that
    nothing leaves isn't used, so a switch into it isn't shown to exist."""
    left = {h.split("->")[0] for h in hs}
    into = collections.Counter(h.split("->")[1] for h in hs)

    def real(h):
        u, v = h.split("->")
        # Kepler's two further guards (#74 comment 8239410722; neither case occurs in the records up to 2026-12-31): a
        # wire read with two drivers is evidence for neither, and a source wire must itself be driven
        return (not v.startswith(WIRE) or v in left) and into[v] == 1 and (not u.startswith(WIRE) or u in into)
    return {h for h in hs if real(h)}


def collect() -> tuple[set, int, int]:
    """-> (switches, records read, certified identical designs)."""
    sw, ndes = set(), 0
    SKIPPED.clear()
    sk = collections.Counter()
    files = records()
    for f in files:
        try:
            d = json.load(gzip.open(f, "rt") if f.endswith(".gz") else open(f))
        except (OSError, ValueError):
            sk["records not readable"] += 1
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
                # Kepler counts 27,048 identical certified designs, this 15,331: older records keep no switch list
                sk["identical certified designs without a switch list (older record format)"] += 1
                continue
            ndes += 1
            hs = [h for h in hs if isinstance(h, str) and h.count("->") == 1]
            hs = leads_on(hs)
            if e.get("routed switches"):                  # records since 2026-12-31 carry the route forced on Quartus
                got = hs & set(e["routed switches"])
                sk["switches decoded but not in the design's own route (left out)"] += len(hs) - len(got)
                hs = got
            sw |= hs
    SKIPPED.update(sk)
    return sw, len(files), ndes


def main() -> int:
    sw, nf, nd = collect()
    if "--check" in sys.argv:
        have = set(json.load(gzip.open(DST))["exists"]) if os.path.exists(DST) else set()
        ok = have == sw
        print(f"existence_validation: {len(have)} in the file, {len(sw)} from {nd} identical certified designs in {nf} "
              f"committed records (skipped: {dict(SKIPPED)}); only in the file {len(have - sw)}, missing {len(sw - have)} "
              f"-> {'PASS' if ok else 'FAIL'}")
        return 0 if ok else 1
    json.dump({"_what": "switches used in certified designs whose Quartus cross-check (our routing forced) was "
                        "byte-identical: Quartus honoured every hop (mapping/valexist.py, committed out/strictval*.json)",
               "exists": sorted(sw), "refused": {}}, gzip.open(DST, "wt"))
    print(f"{len(sw)} switches from {nd} identical certified designs in {nf} committed records -> {DST}; skipped: {dict(SKIPPED)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The sensitivity of iopcheck's criterion, measured (issue #26): drop one cell at a time from codes that were measured
directly, and see whether iopcheck reports the dropped cell as a candidate.

For each directly measured two-cell code in out/measured_iopath.json (listed in out/issue26_verdicts.json, plus the
corrected C16 and R24 codes), two runs of mapping/iopcheck.py over the corpus: one with every code's first cell
dropped, one with its second.  Detected = the dropped cell is among the reported candidates.  (The criterion also
reports cells of the target's use, set with every source; those are counted separately, not as misses.)

  iopcheck_dropone.py [--wide]        -> out/iopcheck_dropone.json (--wide: out/iopcheck_dropone_wide.json)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")


WIDE = "--wide" in sys.argv                              # iopcheck's +-12 frame / +-40 row window


def main() -> int:
    v = json.load(open(os.path.join(OUT, "issue26_verdicts.json")))
    t = json.load(open(os.path.join(OUT, "measured_iopath.json")))
    meas = [k for k, e in v.items() if e["strict"] and ("measured directly" in e["status"] or "lock build" in e["status"])]
    meas += ["C16_X3_Y1_N0_I7->C16_X3_Y12_N0_I0", "R24_X5_Y22_N0_I0->C4_X19_Y23_N0_I9"]
    hops = sorted({k for k in meas if k in t and len(t[k]["cells"]) == 2})
    cases, det = [], 0
    with tempfile.TemporaryDirectory() as d:
        json.dump(hops, open(os.path.join(d, "hops.json"), "w"))
        for drop in (0, 1):
            tab = dict(t)
            for k in hops:
                cs = sorted(t[k]["cells"])
                tab[k] = {"cells": [c for i, c in enumerate(cs) if i != drop]}
            json.dump(tab, open(os.path.join(d, "table.json"), "w"))
            out = os.path.join(d, f"res{drop}.json")
            subprocess.run([sys.executable, os.path.join(HERE, "mapping", "iopcheck.py"), os.path.join(d, "hops.json"),
                            "--out", out] + (["--wide"] if WIDE else []), cwd=HERE, env=dict(os.environ, C10LP_IOPATH=os.path.join(d, "table.json")),
                           check=True, capture_output=True)
            r = json.load(open(out))
            for k in hops:
                dropped = sorted(t[k]["cells"])[drop]
                cand = [tuple(c) for c in r[k]["candidate missing cells"]]
                hit = tuple(dropped) in cand
                det += hit
                cases.append({"hop": k, "dropped": dropped, "detected": hit, "verdict": r[k]["verdict"],
                              "other candidates": len(cand) - hit, "positives": r[k]["positives"],
                              "negatives": r[k]["negatives"]})
    rate = det / max(len(cases), 1)
    dst = os.path.join(OUT, "iopcheck_dropone_wide.json" if WIDE else "iopcheck_dropone.json")
    json.dump({"window": "wide" if WIDE else "standard", "cases": cases, "detected": det, "total": len(cases), "rate": rate},
              open(dst, "w"), indent=1)
    print(f"{len(hops)} measured two-cell codes, {len(cases)} drop-one cases: dropped cell detected in {det} "
          f"({100 * rate:.1f}%) -> {os.path.relpath(dst, HERE)}")
    for c in cases:
        if not c["detected"]:
            print(f"  missed: {c['hop']} dropped {c['dropped']} ({c['positives']} positives, {c['negatives']} negatives)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

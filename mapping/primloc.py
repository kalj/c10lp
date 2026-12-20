#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#65: where does Quartus place the configuration logic's hard blocks?  (Hypothesis from Karl's Gemini session:
in the LAB grid's hole, X1-9 / Y15-19, beside the JTAG pins; out/ioe.json has the JTAG slots at X0 / Y15-18.)

One xdev "prim:KIND" design per block (oscillator, CRC check, remote update, JTAG), its output through a LUT to Q.  From
the back-annotated RCF (a derived fact): each signal's first route nodes, whose coordinates show where the driver sits.
A design that fails keeps Quartus's error lines (a wrong port name fails analysis).

  primloc.py [osc crc rub jtag]     -> out/primloc.json {kind: {"signals": {name: [first nodes]}} or {"error": ...}}
"""
from __future__ import annotations

import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def one(kind: str) -> dict:
    import fzreduce as R
    import rcfforce as F
    import xdev
    job = xdev.Job("c10_016", kind if ":" in kind else f"prim:{kind}", (10, 10, 0))
    try:
        pr = F.Project(job, R.ROOT)
    except (SystemExit, Exception) as e:                 # noqa: BLE001
        errs = []
        for rpt in glob.glob(os.path.join(R.ROOT, "work", job.name, "**", "*.rpt"), recursive=True):
            errs += [ln.strip()[:240] for ln in open(rpt, errors="replace") if "Error" in ln][:8]
        return {"error": str(e)[:200], "quartus errors": errs}
    sig = {}
    for name, bl in F.branches(pr.base_rcf).items():
        sig[name] = [b[0][:4] for b in bl][:3]
    return {"signals": sig}


def main() -> int:
    kinds = sys.argv[1:] or ["osc", "crc", "rub", "jtag"]      # also "plllock:1".."plllock:4" (#65, Kepler)
    res = {k: one(k) for k in kinds}
    json.dump(res, open(os.path.join(OUT, "primloc.json"), "w"), indent=1)
    for k, r in res.items():
        if "error" in r:
            print(f"{k}: FAILED {r['error'][:100]} | {r['quartus errors'][:2]}")
        else:
            print(f"{k}: " + "; ".join(f"{n}: {v[0][:3] if v else '-'}" for n, v in r["signals"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())

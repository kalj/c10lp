#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#65: score iomux.py's refusals by what was written.  "rcf error at hop K" counts the lines of the forced RCF block;
that block starts with the I/O block's line (IO_DATAIN) for some pins and not others (force_batch keeps the base
route's line where it has one), so the I/O block -> wire hop is K = 1 or K = 0.  Reads each probe's fuzz.rcf.written in
fzreduce's work root and adds "refused at" to every refused record.

  iomuxscore.py FILE        (an iomux.py output in out/; rewritten in place, counts on stdout)
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    import fzreduce as R
    p = os.path.join(OUT, sys.argv[1])
    blk = {}
    for f in glob.glob(os.path.join(R.ROOT, "work", "*vidor+D-*", "fuzz.rcf.written")):
        pin = f.split("vidor+D-")[1].split(os.sep)[0]
        m = re.search(r"signal_name = D~input \{\n(.*?)\n\}", open(f).read(), re.S)
        if not m:
            continue
        res = [ln.strip().rstrip(";") for ln in m[1].splitlines() if ":" in ln and not ln.strip().startswith("dest")]
        io = res[0].startswith("IO_DATAIN")
        k, x, y, s, i = re.match(r"(\w+):X(\d+)Y(\d+)S(\d+)I(\d+)", res[1 if io else 0]).groups()
        blk[(pin, f"{k}_X{x}_Y{y}_N{s}_I{i}")] = 1 if io else 0
    d = json.load(open(p))
    c = collections.Counter()
    for r in d.values():
        if "error" in r:
            c[(r.get("control"), "not run")] += 1
            continue
        if r.get("honoured"):
            c[(r.get("control"), "honoured")] += 1
            continue
        wi = r.get("wire hop", blk.get((r["pin"], r["wire"])))
        km = re.search(r"hop (\d+)", r.get("message", ""))
        if wi is None or not km:
            r["refused at"] = "unknown"
        else:
            k_ = int(km[1])
            r["refused at"] = ("the I/O block -> wire hop" if k_ == wi else "before the wire" if k_ < wi
                               else "after the wire (inconclusive)")
        c[(r.get("control"), r["refused at"])] += 1
    json.dump(d, open(p, "w"), indent=0)
    for (ctl, what), n in sorted(c.items(), key=str):
        print(f"{n:5} {'control' if ctl else 'real'}: {what}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

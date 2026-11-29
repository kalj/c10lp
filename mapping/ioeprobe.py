#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Which IOPAD slots have an I/O element (M7, the baseline's I/O rule; fitter messages approved by the user
2026-11-29 for this one fact).  Input A of the iopin: design is assigned to IOPAD_X_Y_N directly; per location only
the outcome is kept: "bonded" (fits), "unbonded" (error 171060, the I/O cell has no pin), "special:<what>" (a JTAG /
config location, error 176309) or "none:<code>" (any other refusal: no I/O element there).  Bonded pins are known
from padmap.json and not rebuilt.

  ioeprobe.py [NPAR]           -> out/ioe.json {"X0_Y2_N0": "unbonded", ...}
"""
from __future__ import annotations

import concurrent.futures as cf
import glob
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import xdev  # noqa: E402

OUT = os.path.join(HERE, "out")
ROOT = os.path.join(OUT, "ioework")


def sites():
    for y in range(1, 29):
        for x in (0, 41):
            for n in (0, 7, 14, 21):
                yield x, y, n
    for x in range(1, 41):
        for y in (0, 29):
            for n in (0, 7, 14, 21, 28):
                yield x, y, n


def one(site):
    x, y, n = site
    job = xdev.Job("c10_016", f"iopin:IOPAD_X{x}_Y{y}_N{n}:0", (10, 10, 0))
    m = xdev.build_one(job, ROOT, True)
    work = os.path.join(ROOT, "work", job.name)
    log = "".join(open(f, errors="replace").read() for f in glob.glob(f"{work}/**/*.rpt", recursive=True)
                  + glob.glob(f"{work}/*.log"))
    shutil.rmtree(work, ignore_errors=True)
    for ext in (".rbf", ".json"):
        if os.path.exists(os.path.join(ROOT, job.name + ext)):
            os.remove(os.path.join(ROOT, job.name + ext))
    if m.get("ok"):
        return site, "bonded"
    codes = re.findall(r"Error \((\d+)\): (.*)", log)
    first = next(((c, t) for c, t in codes if c != "171000"), None)
    if not first:
        return site, "none:?"
    c, t = first
    if c == "171060":
        return site, "unbonded"
    if c == "176309":
        w = re.search(r"location is (\w+) pin location", t)
        return site, f"special:{w[1] if w else c}"
    return site, f"none:{c}"


def main() -> int:
    npar = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    p = os.path.join(OUT, "ioe.json")
    res = json.load(open(p)) if os.path.exists(p) else {}
    bonded = {tuple(v) for v in json.load(open(os.path.join(OUT, "padmap.json"))).values()}
    for s in bonded:
        res[f"X{s[0]}_Y{s[1]}_N{s[2]}"] = "bonded"
    todo = [s for s in sites() if f"X{s[0]}_Y{s[1]}_N{s[2]}" not in res]
    with cf.ThreadPoolExecutor(npar) as ex:
        for (x, y, n), r in ex.map(one, todo):
            res[f"X{x}_Y{y}_N{n}"] = r
            json.dump(res, open(p, "w"), indent=0)
    import collections
    print(collections.Counter(v.split(":")[0] for v in res.values()), "-> out/ioe.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

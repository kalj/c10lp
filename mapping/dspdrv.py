#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M10 (dspdrv.py, from dsptaps.py's loading): the multiplier's output selects, DSP_BUFFER k -> R4 / C4, per (column,
row phase, k, target): the cells (a wider window: the column and its LAB neighbours) set in every build using the hop,
under half of the others, 1-2 cells.  Learnt on 80%, checked on 20%.

  dspdrv.py         -> out/dsp_drv.json {"col|phase|k|type|index|dx|dy": [[f, r], ...]}

(dsptaps:) M10: taps into the embedded multiplier's local lines (R4 / C4 -> the multiplier column's LOCAL_INTERCONNECT), from
the mulx: corpus, as m9ktaps.py does for the M9K: per line its cells found by lift (set when the line is used, almost
never otherwise; minus the always-set cells and the port-mux cells of dsp_port.json), then per (column, row phase,
line, source) the code read off each build.  Learnt on 80% of the builds, checked on the other 20%.

  dsptaps.py        -> out/dsp_taps.json {"taps": {"col|phase|line|type|index|dx|dy": [[f, r], ...]}}
"""
from __future__ import annotations

import collections
import glob
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
os.chdir(HERE)
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import basegen as B  # noqa: E402
import lutpos  # noqa: E402
import m9kaddr as MA  # noqa: E402
import numpy as np  # noqa: E402
import routemap as R  # noqa: E402
import xdev  # noqa: E402

N = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
MA.BANKS = {"A": (-1, range(-8, -1)), "B": (0, range(-8, 0))}
MA.bank_of = lambda port: "B" if port % 100 % 3 == 2 else "A"


def main() -> int:
    anc = {y: l0 for (_x, y), _f, l0 in B.labs()}
    col = {x: R._col_frame(x) for x in range(42)}
    f0s = {18: col[19] - 28, 34: col[35] - 28}
    base = open("out/lo_quartus_0000.rbf", "rb").read()
    bz = np.unpackbits(np.frombuffer(base[32:], dtype=np.uint8), bitorder="little")
    pm = json.load(open("out/dsp_port.json"))
    data = []
    for f in sorted(xdev.bglob("out", "c10_016__mulx-*.rcfroutes.json")):
        name = os.path.basename(f)[:-len(".rcfroutes.json")]
        buf = xdev.load("out", name)
        if buf is None:
            continue
        sx, sy = map(int, re.search(r"-X(\d+)_Y(\d+)-", name).groups())
        bb = np.unpackbits(np.frombuffer(buf[32:], dtype=np.uint8), bitorder="little")
        rel = set()
        for i in np.nonzero(bb != bz)[0]:
            byte, bt = divmod(int(i), 8)
            fr, by = divmod(byte, 255)
            if fr < 37 or by >= 253:
                continue
            r_ = (fr - f0s[sx], by + lutpos.PLANE_START[bt] - anc[sy])
            if -45 <= r_[0] <= 45 and -80 <= r_[1] <= 10 and bb[i]:
                rel.add(r_)
        taps, ports, outs = {}, [], set()
        for bl in json.load(open(f))["nets"].values():
            for b in bl:
                p = b["path"]
                m = re.match(r"DATA([AB])\[(\d+)\]", b["dest"][1])
                if p and m:
                    ln = int(p[-1].rsplit("_I", 1)[1])
                    ports.append(((0 if m[1] == "A" else 100) + int(m[2]), ln))
                    mu = N.match(p[-2]) if len(p) > 1 else None
                    if mu and mu[1] in ("R4", "C4"):
                        taps[ln] = (mu[1], int(mu[4]), int(mu[2]) - sx, int(mu[3]) - sy)
                if len(p) > 1 and p[0].startswith("DSP_BUFFER"):
                    mv = N.match(p[1])
                    if mv:
                        outs.add((int(p[0].rsplit("_I", 1)[1]), mv[1], int(mv[4]), int(mv[2]) - sx, int(mv[3]) - sy))
        data.append((name, sx, sy, rel, taps, ports, outs))
    common = set.intersection(*(d[3] for d in data))
    resid = {}
    for name, sx, sy, rel, taps, ports, _o in data:
        pc = set()
        for port, ln in ports:
            c = MA.cells(pm, port, ln)
            if c:
                pc |= set(c)
        resid[name] = rel - common - pc
    rnd = random.Random(5)
    test = set(rnd.sample(sorted(resid), len(resid) // 5))
    freq = collections.Counter(c for r in resid.values() for c in r)

    def learn(names):
        uses = collections.defaultdict(list)
        for name, sx, sy, _rel, _t, _p, outs in data:
            if name in names:
                for o in outs:
                    uses[(sx, sy % 4) + o].append(name)
        model = {}
        for k, ns in uses.items():
            if len(ns) < 3:
                continue
            com = set.intersection(*(resid[n] for n in ns))
            sel = sorted(c for c in com if (freq[c] - len(ns)) / max(len(resid) - len(ns), 1) < 0.5)
            if 1 <= len(sel) <= 2:
                model[k] = sel
        return model
    model = learn(set(resid) - test)
    ok = bad = unk = 0
    for name, sx, sy, _rel, _t, _p, outs in data:
        if name in test:
            for o in outs:
                k = (sx, sy % 4) + o
                if k not in model:
                    unk += 1
                elif set(model[k]) <= resid[name]:
                    ok += 1
                else:
                    bad += 1
    print(f"{len(data)} builds; held out output selects: right {ok}, wrong {bad}, unknown {unk}")
    model = learn(set(resid))
    # keys sorted: the model's order came from iterating a set of tuples, which varied run to run (issue #41)
    json.dump({"|".join(map(str, k)): [list(c) for c in v] for k, v in model.items()}, open("out/dsp_drv.json", "w"),
              indent=0, sort_keys=True)
    print(f"{len(model)} keys -> out/dsp_drv.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

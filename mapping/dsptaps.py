#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M10: taps into the embedded multiplier's local lines (R4 / C4 -> the multiplier column's LOCAL_INTERCONNECT), from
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
    for f in sorted(glob.glob("out/c10_016__mulx-*.rcfroutes.json")):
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
            if -30 <= r_[0] <= 30 and -80 <= r_[1] <= 10 and bb[i]:
                rel.add(r_)
        taps, ports = {}, []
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
        data.append((name, sx, sy, rel, taps, ports))
    common = set.intersection(*(d[3] for d in data))
    resid = {}
    for name, sx, sy, rel, taps, ports in data:
        pc = set()
        for port, ln in ports:
            c = MA.cells(pm, port, ln)
            if c:
                pc |= set(c)
        resid[name] = rel - common - pc
    # per line its cells by lift
    used = collections.defaultdict(set)
    for name, *_r, taps, _p in data:
        for ln in taps:
            used[ln].add(name)
    region = {}
    for ln, names in used.items():
        cu = collections.Counter(c for n in names for c in resid[n])
        cn = collections.Counter(c for n in resid if n not in names for c in resid[n])
        region[ln] = {c for c, k in cu.items() if k / len(names) > 0.25 and cn[c] / max(len(resid) - len(names), 1) < 0.02}
    rnd = random.Random(5)
    test = set(rnd.sample(sorted(resid), len(resid) // 5))

    def learn(names):
        codes = collections.defaultdict(collections.Counter)
        for name, sx, sy, rel, taps, _p in data:
            if name not in names:
                continue
            for ln, src in taps.items():
                codes[(sx, sy % 4, ln) + src][frozenset(resid[name] & region.get(ln, set()))] += 1
        return {k: c.most_common(1)[0][0] for k, c in codes.items()
                if c.most_common(1)[0][1] >= 2 and c.most_common(1)[0][1] >= 0.8 * sum(c.values())
                and c.most_common(1)[0][0]}
    model = learn(set(resid) - test)
    ok = bad = unk = 0
    for name, sx, sy, rel, taps, _p in data:
        if name not in test:
            continue
        for ln, src in taps.items():
            k = (sx, sy % 4, ln) + src
            if k not in model:
                unk += 1
            elif model[k] == frozenset(resid[name] & region.get(ln, set())):
                ok += 1
            else:
                bad += 1
    print(f"{len(data)} builds, {len(region)} lines; held out taps: right {ok}, wrong {bad}, unknown {unk}")
    model = learn(set(resid))
    json.dump({"about": "M10 taps into the multiplier's lines (dsptaps.py); cells relative to the column start "
                        "(f0(next LAB column) - 28) and the row anchor",
               "taps": {"|".join(map(str, k)): sorted(map(list, v)) for k, v in model.items()}},
              open("out/dsp_taps.json", "w"), indent=0)
    print(f"{len(model)} keys -> out/dsp_taps.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

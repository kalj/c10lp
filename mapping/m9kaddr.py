#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M8: the M9K address-port muxes, learned from the m9kcorpus.py builds (Quartus's .rcf: LOCAL_INTERCONNECT line ->
PORTAADDR[k] of the M9K at the same row).

Like a LUT input mux, a port picks one of its lines with two cells: (group frame of the line, row a or b of the port)
and (the bank's enable frame, row a or b); the line's sub-index (0..3) says which rows.  Two banks, frames relative
to the M9K column's first frame (f0 of the next LAB column - 300), rows to the row anchor (lutpos):
  port 0:     enable frame 9,   group frames -1..3 (lines 15..84)
  ports 1..8: enable frame 275, group frames 270..274 (lines 0..14, 38..47)
Learned: per port its two rows (and their order), per line its group frame and sub-index; a fit is accepted only
without a conflict over the corpus.  Then every observed (port, line) is checked against all its builds.

  m9kaddr.py        -> out/m9k_addr.json
"""
from __future__ import annotations

import collections
import glob
import itertools
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import basegen as B  # noqa: E402
import routegraph as G  # noqa: E402
import routemap as R  # noqa: E402
import xdev  # noqa: E402

OUT = os.path.join(HERE, "out")
BANKS = {"A": (9, range(-1, 4)), "B": (275, range(270, 275))}
bank_of = lambda port: "A" if port == 0 else "B"  # noqa: E731


def corpus():
    L = list(B.labs())
    anc = {y: l0 for (_x, y), _f, l0 in L}
    col = {x: R._col_frame(x) for x in range(42)}
    f0s = {13: col[14] - 300, 25: col[26] - 300}
    base = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    bit = lambda b, c: b[32 + c[0] * 255 + c[1]] >> c[2] & 1  # noqa: E731
    uses = collections.defaultdict(list)
    for f in glob.glob(os.path.join(OUT, "c10_016__romx-*.rcfroutes.json")):
        name = os.path.basename(f)[:-len(".rcfroutes.json")]
        buf = xdev.load(OUT, name)
        if buf is None:
            continue
        sx, sy = map(int, re.search(r"romx-X(\d+)_Y(\d+)", name).groups())
        f0, l0 = f0s[sx], anc[sy]
        on = set()
        for fr in [*range(-2, 11), *range(268, 277)]:
            for r in range(-40, 1):
                c = G.cell_of(f0 + fr, l0 + r)
                if c and bit(buf, c) and not bit(base, c):
                    on.add((fr, r))
        for bl in json.load(open(f))["nets"].values():
            for b in bl:
                m = re.match(r"PORTAADDR\[(\d+)\]", b["dest"][1])
                if b["path"] and m:
                    uses[(int(m[1]), int(b["path"][-1].split("_I")[-1]))].append(on)
    return uses


def fit(uses):
    # clean observations: exactly one cell in the bank's enable frame and one in a group frame, same rows family
    obs = []
    for (port, line), lst in uses.items():
        ef, gfs = BANKS[bank_of(port)]
        com = set.intersection(*lst)
        en = [c for c in com if c[0] == ef]
        gr = [c for c in com if c[0] in gfs]
        if len(lst) >= 3 and len(en) == 1 and len(gr) == 1:
            obs.append((port, line, gr[0][0], gr[0][1], en[0][1]))
    # a port's two rows: the two most frequent (a co-occurring hop's cell can pass the filter now and then)
    rc = collections.defaultdict(collections.Counter)
    for port, _l, _g, rg, re_ in obs:
        rc[port].update((rg, re_))
    rows = {p: tuple(sorted((r for r, _n in c.most_common(2)), reverse=True)) for p, c in rc.items() if len(c) >= 2}
    obs = [o for o in obs if o[0] in rows and {o[3], o[4]} <= set(rows[o[0]])]
    model = {"ports": {}, "lines": {}}
    for bank in BANKS:
        ports = sorted(p for p in rows if bank_of(p) == bank)
        best = None
        for flips in itertools.product((0, 1), repeat=len(ports)):
            orient = {p: rows[p][::-1] if fl else rows[p] for p, fl in zip(ports, flips)}
            sub, grp = collections.defaultdict(set), collections.defaultdict(set)
            for port, line, gf, rg, re_ in obs:
                if port in orient:
                    ra, _rb = orient[port]
                    sub[line].add((0 if rg == ra else 2) + (0 if re_ == ra else 1))
                    grp[line].add(gf)
            bad = sum(len(s) - 1 for s in sub.values()) + sum(len(g) - 1 for g in grp.values())
            if best is None or bad < best[0]:
                best = (bad, orient, sub, grp)
        bad, orient, sub, grp = best
        if bad:
            raise SystemExit(f"bank {bank}: {bad} conflicts")
        model["ports"].update({str(p): list(r) for p, r in orient.items()})
        model["lines"][bank] = {str(ln): [min(grp[ln]), min(sub[ln])] for ln in sub}
    return model


def cells(model, port, line):
    """(frame, row) cells relative to the M9K column's first frame and the row anchor, or None if unknown."""
    b = bank_of(port)
    lm = model["lines"][b].get(str(line))
    pr = model["ports"].get(str(port))
    if lm is None or pr is None:
        return None
    gf, s = lm
    ra, rb = pr
    return sorted({(gf, ra if s < 2 else rb), (BANKS[b][0], ra if s % 2 == 0 else rb)})


def main() -> int:
    uses = corpus()
    model = fit(uses)
    ok = bad = unk = 0
    for (port, line), lst in uses.items():
        c = cells(model, port, line)
        if c is None:
            unk += 1
            continue
        if all(set(c) <= s for s in lst):
            ok += 1
        else:
            bad += 1
            print("  wrong:", port, line, c)
    json.dump(model, open(os.path.join(OUT, "m9k_addr.json"), "w"), indent=0)
    print(f"{len(uses)} (port, line) pairs in the corpus: {ok} predicted right in every build, {bad} wrong, {unk} "
          f"unknown; ports {len(model['ports'])}, lines A {len(model['lines']['A'])} B {len(model['lines']['B'])}"
          " -> out/m9k_addr.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Peeling decoder (goal C, R3 / R5): codes of unmeasured line selects, read from Quartus builds with known routes.

In a build, a LAB's line-select area (frames -19..-13 and +12..+15 of the LAB; the LE frames -12..+8 left out) holds
the cells of: every select into that LAB's lines, the LAB's own R4 / C4 drivers (right band) and its left neighbour's
drivers (left band), and the R4 -> R4 continuation cells driven there.  When all of those hops are known except one
select (known: a code accepted for its class (out/measured_class.json, out/measured_drv_class.json), or a die-wide
rule: r4r4, r4drv, lfb), that select's code is the area's cells minus the known codes.  Only peeled when its line's
select rows are 5+ rows from every other select into the LAB (muxanalyse.bands_apart: no shared mux cell can be
subtracted with a known code).  Each peeled code is a measurement at its position; muxanalyse's class acceptance
(identical at >= 3 positions, no contradiction) decides.  Checked against codes already accepted.

Sources: Quartus's corpus builds (out/*.route.json with the build's .rbf).
Output: out/peeled.json {absolute hop: [[code relative to the LAB], build]}.

  peel.py [--jobs J] [--limit N]
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
OUT = os.path.join(HERE, "out")
# the corpus builds (RBF + route.json): a local copy when C10LP_CORPUS names one (e.g. ~/.cache/c10lp-corpus on the
# local SSD; out/ is on NFS), else out/
CORPUS = os.path.expanduser(os.environ.get("C10LP_CORPUS", OUT))
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
FRAMES = list(range(-19, -12)) + list(range(12, 16))
ROWS = (-66, 3)
RULES = ("r4r4", "r4drv", "lfb")
VALIDATE = "--validate" in sys.argv
DRIVERS = "--drivers" in sys.argv
DFRAMES = list(range(-22, -12)) + list(range(13, 27))


def parse(n):
    m = NODE.match(n)
    return (m[1], int(m[2]), int(m[3]), int(m[4])) if m else None


def work(names):
    import basegen as B
    import lutpos
    import muxanalyse as MA
    import routegraph as G
    import routes
    import switchmodel as S
    m = S.Model()
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    cls = json.load(open(os.path.join(OUT, "measured_class.json")))
    dcls = json.load(open(os.path.join(OUT, "measured_drv_class.json")))
    band = MA.line_bands(m, anc)

    def rel(cells, lab):
        f0, l0 = anc[lab]
        return {(f - f0, i + lutpos.PLANE_START[p] - l0) for f, i, p in cells}

    def known(u, v):
        """The hop's cells (absolute) if known by a measured class code or a die-wide rule, else None."""
        pu, pv = parse(u), parse(v)
        if not pu or not pv:
            return None
        if pv[0] == "LOCAL_INTERCONNECT" and (pu[0] in ("R4", "C4") or (pu[0] == "LE_BUFFER" and abs(pu[1] - pv[1]) == 1)):
            ce = cls.get(f"{MA.relkey(u, v)}|{MA.pclass(pv[1], pv[2])}")
            if ce and (pv[1], pv[2]) in anc:
                f0, l0 = anc[(pv[1], pv[2])]
                out = [G.cell_of(f0 + f, l0 + r) for f, r in ce["code"]]
                return None if None in out else out
            return None
        if pu[0] == "LE_BUFFER" and pv[0] in ("R4", "C4"):
            ce = dcls.get(f"{pu[3]}|{pv[0]}|{pv[3]}|{pv[1] - pu[1]}|{pv[2] - pu[2]}|{MA.pclass(pu[1], pu[2])}")
            if ce and (pu[1], pu[2]) in anc:
                f0, l0 = anc[(pu[1], pu[2])]
                out = [G.cell_of(f0 + f, l0 + r) for f, r in ce["code"]]
                return None if None in out else out
        b = m.bits(u, v)
        if b is not None and str(m.why.get((u, v))).replace("+shift", "") in RULES:
            return b
        return None

    out = collections.defaultdict(list)
    outd = collections.defaultdict(list)                 # drivers (DRIVERS)
    outc = collections.defaultdict(list)                 # corners (DRIVERS)
    stats = collections.Counter()
    for path in names:
        name = os.path.basename(path)[:-len(".route.json")]
        rbfp = os.path.join(CORPUS, name + ".rbf")
        if not os.path.exists(rbfp):
            continue
        buf = open(rbfp, "rb").read()
        try:
            hops = routes.pips(json.load(open(path)))
        except Exception:                               # noqa: BLE001
            continue
        hops = sorted(set(hops))
        # per LAB: the selects into it, and the hops whose cells can lie in its area (all hops' known cells checked)
        sel = collections.defaultdict(list)
        for u, v in hops:
            pv, pu = parse(v), parse(u)
            # selects into the LAB: from R4 / C4 wires, and neighbour links (an LE buffer in the LAB beside it)
            if pv and pv[0] == "LOCAL_INTERCONNECT" and pu and (pv[1], pv[2]) in anc and (
                    pu[0] in ("R4", "C4") or (pu[0] == "LE_BUFFER" and abs(pu[1] - pv[1]) == 1 and pu[2] == pv[2])):
                sel[(pv[1], pv[2])].append((u, v))
        kc = {}
        for u, v in hops:
            kc[(u, v)] = known(u, v)
        for lab, ss in sel.items():
            unknown = [h for h in ss if kc[h] is None]
            vcheck = []
            if VALIDATE and len(ss) >= 2 and len(unknown) <= 1:
                # leave-two-out: peel known selects as if unknown, compare with their accepted codes
                vcheck = [h for h in ss if kc[h] is not None][:2 - len(unknown)]
                unknown = unknown + vcheck
            if not unknown or len(unknown) > 3:
                stats["LAB: no / too many unknown selects"] += 1
                continue
            lines_ = {h: int(h[1].rsplit("_I", 1)[1]) for h in ss}
            # every unknown select's line 5+ select rows from every other select's: each leftover cell then lies in
            # exactly one unknown line's row band (attributed below), and no shared cell is subtracted
            if not all(MA.bands_apart(band, lines_[a], lines_[b]) for a in unknown for b in ss if b != a):
                stats["LAB: selects too close"] += 1
                continue
            u, v = unknown[0]
            f0, l0 = anc[lab]
            area = set()
            for f in FRAMES:
                for r in range(ROWS[0], ROWS[1] + 1):
                    c = G.cell_of(f0 + f, l0 + r)
                    if c and buf[32 + c[0] * 255 + c[1]] >> c[2] & 1:
                        area.add((f, r))
            # every other hop's known cells inside the area are subtracted; a hop with unknown cells that could reach
            # the area (a driver from this LAB or its left neighbour, a continuation) makes the LAB ambiguous
            ambiguous = False
            for h in hops:
                if h == (u, v):
                    continue
                ph, pv2 = parse(h[0]), parse(h[1])
                near = ph and pv2 and ph[0] in ("LE_BUFFER", "R4", "C4") and pv2[0] in ("R4", "C4") and (
                    (ph[1], ph[2]) in (lab, (lab[0] - 1, lab[1])) or (pv2[1] in (lab[0], lab[0] + 1) and pv2[2] == lab[1]))
                if h in unknown:
                    continue
                if kc[h] is None:
                    if near:
                        # an unknown driver / continuation: harmless unless the model places its cells within 3 rows
                        # of an unknown select's band in this area (the model only locates; values stay measured)
                        mb = m.bits(*h)
                        if mb is None:
                            ambiguous = True
                            break
                        rc = {c for c in rel(mb, lab) if c[0] in FRAMES and ROWS[0] <= c[1] <= ROWS[1]}
                        if any(min((abs(c[1] - r) for r in band[lines_[x]]), default=99) <= 3 for c in rc for x in unknown):
                            ambiguous = True
                            break
                        area -= rc                       # its (model-located) cells aren't the select's
                    continue
                area -= rel(kc[h], lab)
            if ambiguous:
                stats["LAB: an unknown driver / continuation nearby"] += 1
                continue
            # attribute each leftover cell to the unknown select whose line's row band is nearest (within 3 rows)
            got = {h: set() for h in unknown}
            stray = False
            for c in area:
                d = {h: min((abs(c[1] - r) for r in band[lines_[h]]), default=99) for h in unknown}
                h0 = min(d, key=d.get)
                if d[h0] > 3 or sum(1 for x in d.values() if x <= 3) > 1:
                    stray = True
                    continue
                got[h0].add(c)
            for h in unknown:
                code = got[h]
                if not code:
                    stats["select: nothing attributed"] += 1
                    continue
                if h in vcheck:
                    ok_ = code == rel(kc[h], lab)
                    stats["validate: equal" if ok_ else "validate: differs"] += 1
                    if not ok_ and stats["validate: differs"] <= 5:
                        print("  validate differs:", h, "peeled", sorted(code), "known", sorted(rel(kc[h], lab)), name,
                              flush=True)
                    continue
                out[f"{h[0]}->{h[1]}"].append([sorted(code), name])
                stats["peeled"] += 1
            if stray:
                stats["LAB: leftover cells outside any unknown's band"] += 1
        if DRIVERS:
            # drivers: per source LAB, its driver area (frames -22..-13, +13..+26; rows -90..+3); exactly one unknown
            # driver from it; every other hop's known cells there subtracted, unknown ones located by the model and
            # required to stay 4+ rows away from the unknown driver's model rows (values stay measured)
            drv = collections.defaultdict(list)
            for h in hops:
                pu_, pv_ = parse(h[0]), parse(h[1])
                if pu_ and pv_ and pu_[0] == "LE_BUFFER" and pv_[0] in ("R4", "C4") and (pu_[1], pu_[2]) in anc:
                    drv[(pu_[1], pu_[2])].append(h)
            for lab, ds_ in drv.items():
                unk = [h for h in ds_ if kc[h] is None]
                if len(unk) != 1:
                    stats["drivers: LAB not exactly one unknown driver"] += 1
                    continue
                h0 = unk[0]
                m0 = m.bits(*h0)
                if not m0:
                    stats["drivers: no model location"] += 1
                    continue
                f0, l0 = anc[lab]
                r0 = {c[1] for c in rel(m0, lab)}
                area = set()
                for f in DFRAMES:
                    for r in range(-90, 4):
                        c = G.cell_of(f0 + f, l0 + r)
                        if c and buf[32 + c[0] * 255 + c[1]] >> c[2] & 1:
                            area.add((f, r))
                bad = False
                for h in hops:
                    if h == h0:
                        continue
                    cells = kc[h] if kc[h] is not None else m.bits(*h)
                    if not cells:
                        continue
                    rc = {c for c in rel(cells, lab) if c[0] in DFRAMES and -90 <= c[1] <= 3}
                    if kc[h] is None and any(min(abs(c[1] - r) for r in r0) <= 3 for c in rc):
                        bad = True                       # an unknown hop's cells could be the driver's
                        break
                    area -= rc
                if bad:
                    stats["drivers: an unknown hop near the driver's rows"] += 1
                    continue
                code = {c for c in area if min(abs(c[1] - r) for r in r0) <= 3}
                if not code:
                    stats["drivers: nothing left"] += 1
                    continue
                outd[f"{h0[0]}->{h0[1]}"].append([sorted(code), name])
                stats["drivers: peeled"] += 1
        if DRIVERS:
            # corners (R4 -> C4, C4 -> R4, C4 -> C4): cells in the turn's candidate driver windows (mapping/corner.py
            # keys: driver LAB, frames); peeled when it's the only unknown hop whose model cells reach those windows
            import corner as CO
            for h0 in hops:
                k0 = (h0[0].split("_X")[0], h0[1].split("_X")[0])
                if k0 not in (("R4", "C4"), ("C4", "R4"), ("C4", "C4")) or kc[h0] is not None:
                    continue
                wins = [(lab_, fr_) for _k, _key, lab_, fr_ in CO.keys(*h0) if lab_ in anc]
                if not wins:
                    continue
                m0 = m.bits(*h0)
                if not m0:
                    stats["corners: no model location"] += 1
                    continue
                code, bad = set(), False
                for lab_, fr_ in wins:
                    f0, l0 = anc[lab_]
                    area = set()
                    for f in fr_:
                        for r in range(-69, 4):
                            c = G.cell_of(f0 + f, l0 + r)
                            if c and buf[32 + c[0] * 255 + c[1]] >> c[2] & 1:
                                area.add((f, r))
                    r0 = {c[1] for c in rel(m0, lab_)}
                    for h in hops:
                        if h == h0:
                            continue
                        cells = kc[h] if kc[h] is not None else m.bits(*h)
                        if not cells:
                            continue
                        rc = {c for c in rel(cells, lab_) if c[0] in fr_ and -69 <= c[1] <= 3}
                        if kc[h] is None and r0 and any(min(abs(c[1] - r) for r in r0) <= 3 for c in rc):
                            bad = True
                            break
                        area -= rc
                    if bad:
                        break
                    code |= {(lab_, c) for c in area if r0 and min(abs(c[1] - r) for r in r0) <= 3}
                if bad:
                    stats["corners: an unknown hop near"] += 1
                    continue
                if not code:
                    stats["corners: nothing left"] += 1
                    continue
                outc[f"{h0[0]}->{h0[1]}"].append([sorted([list(lab_), list(c)] for lab_, c in code), name])
                stats["corners: peeled"] += 1
    return out, stats, outd, outc


def main() -> int:
    import concurrent.futures as cf
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 6
    files = sorted(glob.glob(os.path.join(CORPUS, "*.route.json")))
    if "--limit" in a:
        files = files[:int(a[a.index("--limit") + 1])]
    chunks = [files[i::jobs * 4] for i in range(jobs * 4)]
    res, st = collections.defaultdict(list), collections.Counter()
    with cf.ProcessPoolExecutor(jobs) as ex:
        resd = collections.defaultdict(list)
        resc = collections.defaultdict(list)
        for part, s, partd, partc in ex.map(work, chunks):
            for k, v in partc.items():
                resc[k] += v
            for k, v in part.items():
                res[k] += v
            for k, v in partd.items():
                resd[k] += v
            st.update(s)
    if DRIVERS:
        pd = os.path.join(OUT, "peeled_drv.json")        # accumulate over passes, as peeled.json
        oldd = json.load(open(pd)) if os.path.exists(pd) and "--fresh" not in a else {}
        for k, v in resd.items():
            seen = {b for _c, b in oldd.get(k, [])}
            oldd.setdefault(k, []).extend(x for x in v if x[1] not in seen)
        resd = oldd
        json.dump(resd, open(pd, "w"), separators=(",", ":"))
        pc = os.path.join(OUT, "peeled_corner.json")
        oldc = json.load(open(pc)) if os.path.exists(pc) and "--fresh" not in a else {}
        for k, v in resc.items():
            seen = {b for _c, b in oldc.get(k, [])}
            oldc.setdefault(k, []).extend(x for x in v if x[1] not in seen)
        json.dump(oldc, open(pc, "w"), separators=(",", ":"))
        print(f"{len(oldc)} corners peeled -> out/peeled_corner.json")
        print(f"{len(resd)} drivers peeled -> out/peeled_drv.json")
    pp = os.path.join(OUT, "peeled.json")                # accumulate over passes (a build peels the same each time)
    old = json.load(open(pp)) if os.path.exists(pp) and "--fresh" not in a else {}
    for k, v in res.items():
        seen = {b for _c, b in old.get(k, [])}
        old.setdefault(k, []).extend(x for x in v if x[1] not in seen)
    res = old
    json.dump(res, open(pp, "w"), separators=(",", ":"))
    print(f"{len(files)} builds: {dict(st)}; {len(res)} hops peeled -> out/peeled.json")
    # check against codes already accepted for their class
    import muxanalyse as MA
    cls = json.load(open(os.path.join(OUT, "measured_class.json")))
    agree = collections.Counter()
    for h, ms in res.items():
        u, v = h.split("->")
        pv = parse(v)
        ce = cls.get(f"{MA.relkey(u, v)}|{MA.pclass(pv[1], pv[2])}")
        if ce:
            for code, _b in ms:
                agree["equals the class code" if sorted(map(tuple, code)) == sorted(map(tuple, ce["code"]))
                      else "differs from the class code"] += 1
    print("check against accepted class codes:", dict(agree))
    return 0


if __name__ == "__main__":
    sys.exit(main())

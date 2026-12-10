#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""R2 analysis of out/muxenum.json (goal C): measured LAB-line select codes.

A probe's cells in the target LAB's area are: the target LE's own cells (configuration and input mux: its rows,
frames >= -12; removed by geometry), the select code of the probed (wire, line), and background (other nets of the
base, fixed by the .rcf, hence the same in every probe of that base and target).  Background = select-zone cells
common to all honoured probes of the target in the base, when they span at least 2 lines; code = the rest.
Checks: equal to the switch model's code; equal across bases, LE slots and target LABs of the same class.
Output: out/muxcodes.json {"(wire kind, index, dx, dy)|line|Y mod 4|X mod 8": [codes seen]}.

  muxanalyse.py
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import basegen as B  # noqa: E402
import lutpos  # noqa: E402
import switchmodel as S  # noqa: E402

OUT = os.path.join(HERE, "out")
# position classes (goal C, accepted per class): column class X mod 8, row phase Y mod 4; special columns (beside the
# M9K columns X13 / X25, the multiplier columns X18 / X34, and X12 / X29 before the clock spine) and the edges are
# classes of their own
SPECIAL_X = {1, 2, 12, 14, 17, 19, 24, 26, 29, 33, 35, 39, 40}
SPECIAL_Y = {1, 2, 27, 28}


def pclass(x: int, y: int) -> str:
    return f"{'X%d' % x if x in SPECIAL_X else 'x%d' % (x % 8)}{'Y%d' % y if y in SPECIAL_Y else 'y%d' % (y % 4)}"


def relkey(w: str, L: str) -> str:
    """(wire kind, index, dx, dy) relative to the target LAB, and the line: the code's name within a class."""
    tx, ty = int(L.split("_X")[1].split("_")[0]), int(L.split("_Y")[1].split("_")[0])
    return (f"{w.split('_X')[0]}|{int(w.rsplit('_I', 1)[1])}|{int(w.split('_X')[1].split('_')[0]) - tx}|"
            f"{int(w.split('_Y')[1].split('_')[0]) - ty}|{int(L.rsplit('_I', 1)[1])}")


def line_bands(m, anc) -> dict:
    """Each LAB line's select rows (from the switch model's codes into LAB lines at any position, relative to the LAB):
    two lines whose row bands are 5+ rows apart can't share a select cell, so each can be the other's background."""
    band = collections.defaultdict(set)
    for h, e_ in json.load(open(os.path.join(OUT, "corpus_hops.json"))).items():
        u, v = h.split("->")
        if not v.startswith("LOCAL_INTERCONNECT") or e_["bad"] or not e_["ok"]:
            continue
        t_ = (int(v.split("_X")[1].split("_")[0]), int(v.split("_Y")[1].split("_")[0]))
        b_ = m.bits(u, v) if t_ in anc else None
        if b_:
            band[int(v.rsplit("_I", 1)[1])] |= {i + lutpos.PLANE_START[p_] - anc[t_][1] for _f, i, p_ in b_}
    return band


def bands_apart(band: dict, l1: int, l2: int) -> bool:
    return l1 != l2 and bool(band[l1]) and bool(band[l2]) and min(abs(a - b) for a in band[l1] for b in band[l2]) >= 5


def main() -> int:
    m = S.Model()
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}

    def le_zone(t, n):
        c = lutpos._predict_phys(t[0], t[1], n)
        rows = {ci[1] + lutpos.PLANE_START[ci[2]] - anc[t][1] for ci in c}
        # the LUT's rows; an odd LE's input-mux cells sit 2 rows lower (flow/asm.py lut_input: col - 2 if odd)
        return min(rows) - (2 if (n // 2) % 2 else 0), max(rows)

    band = line_bands(m, anc)

    def apart(l1, l2):
        return bands_apart(band, l1, l2)

    import time
    for _try in range(30):                               # a campaign may be mid-write (older, non-atomic writers)
        try:
            r = json.load(open(os.path.join(OUT, "muxenum.json")))
            break
        except json.JSONDecodeError:
            time.sleep(2)
    import glob                                          # results from other machines (the queue worker): merged
    for f in sorted(glob.glob(os.path.join(OUT, "muxenum_*.json"))):
        for k, v in json.load(open(f)).items():
            r.setdefault(k, v)
    pp = os.path.join(OUT, "measured_sel.json")
    prev = json.load(open(pp)) if os.path.exists(pp) else {}   # the previous strict table (exact backgrounds)
    pc_ = os.path.join(OUT, "measured_class.json")
    prevc = json.load(open(pc_)) if os.path.exists(pc_) else {}  # ... and the previous class table
    res, codes, ex = collections.Counter(), collections.defaultdict(list), []
    absm = collections.defaultdict(list)                 # absolute hop -> [(code relative to the LAB, source LAB)]
    for e in r.values():
        ds = e.get("dslot", 0)
        src_of = {(en[3], en[4]): (en[0], en[1]) for en in e.get("entries", [])}
        per_t = collections.defaultdict(list)
        for k, v in e.get("probes", {}).items():
            if v.get("honoured") and v.get("cells") is not None:   # (driver-mode records have none)
                w, L = k.split("->")
                t = (int(L.split("_X")[1].split("_")[0]), int(L.split("_Y")[1].split("_")[0]))
                lo, hi = le_zone(t, ds)
                s = frozenset(tuple(c) for c in v["cells"] if not (lo <= c[1] <= hi and -12 <= c[0] <= 8))
                per_t[t].append((w, L, s))
        for t, ps in per_t.items():
            lo, hi = le_zone(t, ds)
            smp = [(int(L.rsplit("_I", 1)[1]), s) for _w, L, s in ps]
            bs = e.get("base", {}).get(f"{t[0]},{t[1]}")
            if bs and bs["path"]:
                smp.append((int(bs["path"][-1].rsplit("_I", 1)[1]),
                            frozenset(tuple(c) for c in bs["cells"] if not (lo <= c[1] <= hi and -12 <= c[0] <= 8))))
            f0, l0 = anc[t]
            # an exact background: the base build when its own route for this target is a hop already accepted in the
            # strict table (base area - that hop's measured code; codes shared with a probe stay in the probe's code)
            exact_bg = None
            an_ = e.get("anchor", {}).get(f"{t[0]},{t[1]}")
            ak_ = None
            if an_:                                       # the anchor's code: accepted here, or for the class
                if prev.get(an_["hop"]):
                    ak_ = {(f - f0, i + lutpos.PLANE_START[p_] - l0) for f, i, p_ in prev[an_["hop"]]["cells"]}
                else:
                    wa_, La_ = an_["hop"].split("->")
                    ce_ = prevc.get(f"{relkey(wa_, La_)}|{pclass(*t)}")
                    if ce_:
                        ak_ = {tuple(c) for c in ce_["code"]}
            if an_ and ak_ is not None:                   # the base's anchor fit (muxenum.py): an accepted hop
                kc = ak_
                exact_bg = frozenset(tuple(c) for c in an_["cells"] if not (lo <= c[1] <= hi and -12 <= c[0] <= 8)) - frozenset(kc)
            elif bs and bs["path"] and len(bs["path"]) >= 2:
                # the base build itself as the anchor: its own route's last hop accepted here or for its class
                bh_ = f"{bs['path'][-2]}->{bs['path'][-1]}"
                kc = None
                if prev.get(bh_):
                    kc = {(f - f0, i + lutpos.PLANE_START[p_] - l0) for f, i, p_ in prev[bh_]["cells"]}
                elif bs["path"][-2].startswith(("R4", "C4")):
                    ce_ = prevc.get(f"{relkey(bs['path'][-2], bs['path'][-1])}|{pclass(*t)}")
                    if ce_:
                        kc = {tuple(c) for c in ce_["code"]}
                if kc is not None:
                    exact_bg = smp[-1][1] - frozenset(kc)
            for w, L, s in ps:
                ln = int(L.rsplit("_I", 1)[1])
                others = [s2 for l2, s2 in smp if apart(ln, l2)]
                if exact_bg is not None:
                    bgc = s & exact_bg                       # exact: nothing of this probe's code can be in it
                    res["background exact (accepted base route)"] += 1
                    code = s - bgc
                    b = m.bits(w, L)
                    pred = frozenset((f - f0, i + lutpos.PLANE_START[p] - l0) for f, i, p in b) if b else None
                    res["no model code" if pred is None else "exactly the model" if pred == code else "differs"] += 1
                    absm[f"{w}->{L}"].append((sorted(code), src_of.get(t), True, ds))
                    continue
                if not others:
                    res["no sample on a distant line (no background)"] += 1
                    continue
                bgc = frozenset.intersection(s, *others)
                res["background empty" if not bgc else "background subtracted"] += 1
                code = s - bgc
                b = m.bits(w, L)
                pred = frozenset((f - f0, i + lutpos.PLANE_START[p] - l0) for f, i, p in b) if b else None
                res["no model code" if pred is None else "exactly the model" if pred == code else "differs"] += 1
                if pred is not None and pred != code and len(ex) < 6:
                    ex.append((f"{w}->{L}"[:64], "extra", sorted(code - pred), "missing", sorted(pred - code)))
                pw = (w.split("_X")[0], int(w.rsplit("_I", 1)[1]), int(w.split("_X")[1].split("_")[0]) - t[0],
                      int(w.split("_Y")[1].split("_")[0]) - t[1])
                codes[f"{pw}|{int(L.rsplit('_I', 1)[1])}|{t[1] % 4}|{t[0] % 8}"].append(sorted(code))
                absm[f"{w}->{L}"].append((sorted(code), src_of.get(t), not bgc, ds))
    print(dict(res))
    many = {k: v for k, v in codes.items() if len(v) > 1}
    same = sum(1 for v in many.values() if all(x == v[0] for x in v))
    print(f"codes measured more than once: {len(many)}, identical every time: {same}")
    for x in ex:
        print("  ", x)
    json.dump(codes, open(os.path.join(OUT, "muxcodes.json"), "w"), separators=(",", ":"))
    # peeled codes (mapping/peel.py: read from Quartus's corpus builds, every other hop in the LAB's area known) are
    # clean measurements at their positions; the LE frames are left out by geometry and corpus LABs use their LEs in
    # many ways, so they count for the both-slots condition ("p")
    pp_ = os.path.join(OUT, "peeled.json")
    for h, ms in (json.load(open(pp_)).items() if os.path.exists(pp_) else []):
        for code, _b in ms:
            absm[h].append((sorted(map(list, code)), None, True, "p"))
    # the strict table: a code accepted at this very position when two measurements in different bases agree, at
    # least one of them with an empty background (nothing subtracted: no cell can be missing), the other ruling out a
    # stray extra pair (it never repeats); every other measurement must be a superset
    acc, rej = {}, collections.Counter()
    WHY = {}                                             # per refused hop (MUXANALYSE_WHY=FILE writes it)
    for h, ms in absm.items():
        ok = None
        for c, _n in collections.Counter(tuple(map(tuple, c)) for c, _s, _e, _d in ms).most_common():
            same = [(s_, e_, d_) for c2, s_, e_, d_ in ms if tuple(map(tuple, c2)) == c]
            # identical with both target-LE slots (N0, N14): the LE's own input-mux cells move with it, so a code
            # that holds in both contains none of them (R4 I20 -> line 31: frames 13-15 next to N0's rows)
            if (len(same) >= 2 and any(e_ for _s, e_, _d in same) and len({d_ for *_x, d_ in same}) >= 2
                    and all(set(c) <= set(map(tuple, c2)) for c2, _s, _e, _d in ms)):
                ok = c
                break
        if ok is None:
            why_ = ("measured once" if len(ms) < 2 else "no empty-background measurement" if not any(e_ for _c, _s, e_, _d in ms)
                    else "not with both LE slots" if len({d_ for *_x, d_ in ms}) < 2 else "disagreement")
            rej[why_] += 1
            WHY[h] = why_
            continue
        t = (int(h.split("->")[1].split("_X")[1].split("_")[0]), int(h.split("->")[1].split("_Y")[1].split("_")[0]))
        f0, l0 = anc[t]
        import routegraph as G
        cells = [G.cell_of(f0 + f, l0 + r_) for f, r_ in ok]
        if None in cells:
            rej["outside the grid"] += 1
            continue
        acc[h] = {"cells": [list(c) for c in cells], "n": len(ms)}
    json.dump(acc, open(os.path.join(OUT, "measured_sel.json"), "w"), separators=(",", ":"))
    # per class: a code measured identically at >= 3 distinct positions of the class (at least one with nothing
    # subtracted), every other measurement of that key in the class a superset (a stray pair)
    bycls = collections.defaultdict(list)                # (relkey, class) -> [(code, position hop, clean)]
    for h, ms in absm.items():
        w, L = h.split("->")
        tx, ty = int(L.split("_X")[1].split("_")[0]), int(L.split("_Y")[1].split("_")[0])
        for c, _s, clean, ds_ in ms:
            bycls[f"{relkey(w, L)}|{pclass(tx, ty)}"].append((tuple(map(tuple, c)), h, clean, ds_))
    cacc, crej, cdis, crejk = {}, collections.Counter(), {}, {}
    for k, ms in bycls.items():
        ok = None
        for c, _n in collections.Counter(c for c, _h, _cl, _d in ms).most_common():
            pos = {h for c2, h, _cl, _d in ms if c2 == c}
            if (len(pos) >= 3 and any(cl for c2, _h, cl, _d in ms if c2 == c)
                    and (len({d_ for c2, _h, _cl, d_ in ms if c2 == c}) >= 2          # both LE slots (see above),
                         or "p" in {d_ for c2, _h, _cl, d_ in ms if c2 == c})       # or peeled
                    and all(set(c) <= set(c2) for c2, _h, _cl, _d in ms)):
                ok = (c, sorted(pos))
                break
        if ok:
            cacc[k] = {"code": [list(x) for x in ok[0]], "positions": ok[1]}
        else:
            codes_ = {c for c, _h, _cl, _d in ms}
            mins = [c for c in codes_ if all(set(c) <= set(c2) for c2 in codes_)]   # one code inside all others
            k_ = ("fewer than 3 positions" if len({h for _c, h, _cl, _d in ms}) < 3 else
                  "not with both LE slots" if len({d_ for *_x, d_ in ms}) < 2 else
                  "no subtraction-free measurement" if not any(cl for *_x, cl, _d in ms) else
                  "strays only (one code inside all others)" if mins else "disagreement")
            crej[k_] += 1
            if k_ == "disagreement":
                cdis[k] = sorted({(c, h.split("->")[1].split("_N0")[0][-8:] + f" N{d_}") for c, h, _cl, d_ in ms})
            crejk[k] = k_
    json.dump(cacc, open(os.path.join(OUT, "measured_class.json"), "w"), separators=(",", ":"))
    json.dump(crejk, open(os.path.join(OUT, "measured_class_rejected.json"), "w"), separators=(",", ":"))
    json.dump({k: [[list(map(list, c)), p_] for c, p_ in v] for k, v in cdis.items()},
              open(os.path.join(OUT, "measured_class_disagree.json"), "w"), indent=0)
    print(f"class table: {len(cacc)} codes accepted for their class, not yet: {dict(crej)} -> out/measured_class.json")
    print(f"strict table: {len(acc)} hops accepted at their position, not yet: {dict(rej)} -> out/measured_sel.json")
    if os.environ.get("MUXANALYSE_WHY"):
        json.dump(WHY, open(os.environ["MUXANALYSE_WHY"], "w"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#71 (Kepler, point 2 condition 3): the corpus half of the mux check, for codes that lack a cell (#60's kind, which no
static shape rule can see for a class code: it lacks the cell at every position).

For an input u of the mux at target v, with code C (cells relative to v's anchor), over the corpus index:
  with   = builds that route u -> v                         (the cells set in all of them: always set when u -> v is used)
  others = builds that route another input w -> v, not u -> v, from at least two distinct w
  ctl    = builds that route u to another target, not to v  (u's own driver mux and context: set with u, not the hop's)
  missing = (cells set in every 'with' build) - (cells set in any 'others' build) - (cells set in any 'ctl' build) - C
A non-empty 'missing' says the code lacks a cell.  Needs >= 4 'with' builds, >= 2 distinct w, >= 1 control; otherwise
"not checkable".  The window is wide (frames -30..34, rows -400..400 around v's anchor), because #60's missing cell lay
278 rows away; findings are reported inside / outside the mux's 4 x 2 block separately.

Calibration (Kepler, 2026-12-21): (1) on certified line muxes with their real codes the check must flag nothing (or
what it flags is listed as findings); (2) class-level seeding: a cell dropped from the code at every position must be
flagged, rate stated inside and outside the block.

  corpuscheck.py [--muxes N] [--seed S] [--out FILE[.gz]]   -> out/corpuscheck.json (or FILE) and a summary (local corpus index)
"""
from __future__ import annotations

import collections
import gzip
import json
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
ROW = 1 << 16
WF, WR = (-30, 34), (-400, 400)
MINWITH = 4
CAP = 300
WCAP = 40
SEEDKIND = os.environ.get("C10LP_CC_SEED", "drop")
TRACE = os.environ.get("C10LP_CC_TRACE") == "1"
NOCTL = os.environ.get("C10LP_CC_NOCTL") == "1"


def _seed(u: str, v: str, k: int) -> int:
    """A per-hop seed that is the same in every run (Kepler on #71: the same chunk gave 6, 7 and 5 flags; Python's
    hash() of a str is randomised per process, so the build samples differed between runs)."""
    import zlib
    return zlib.crc32(f"{u}->{v}#{k}".encode())


_LUT = None


def lut_cells() -> np.ndarray:
    """Every LUT-mask cell of every LAB on the die, as absolute cell codes (data, never routing: tiersample and
    classsolve leave them out; the fuzz designs' fixed masks are set in every build and read as 'always set')."""
    global _LUT
    if _LUT is None:
        import basegen as B
        import lutpos
        out = set()
        for (x, y), _f0, _l0 in B.labs():
            for n_ in range(0, 32, 2):
                try:
                    out |= {ff * ROW + ii + lutpos.PLANE_START[pp] for ff, ii, pp in lutpos._predict_phys(x, y, n_)}
                except (ValueError, KeyError):
                    pass
        _LUT = np.array(sorted(out), dtype=np.int64)
    return _LUT


_WIN = {}                                                # per mux: (build, f0, l0, frames) -> window (cleared per mux)
_FR = {}                                                 # the current hop's frame range (set in check_one)
_LAST = {}                                               # side results of the last check_one call (unowned cells)


def lut_rel(f0: int, l0: int) -> frozenset:
    """The LUT cells inside the window around (f0, l0), relative to it (once per mux: np.isin against the die's ~250,000
    LUT cells on every window made r3-238 CPU-bound)."""
    lc = lut_cells()
    lo, hi = np.searchsorted(lc, [(f0 - 1000) * ROW, (f0 + 1000) * ROW])
    w = lc[lo:hi]
    f, r = w // ROW, w % ROW
    sel = (r >= l0 + WR[0]) & (r <= l0 + WR[1])
    return frozenset(zip((f[sel] - f0).tolist(), (r[sel] - l0).tolist()))


def window(cells: np.ndarray, f0: int, l0: int, b: int = None, fr=None) -> frozenset:
    fr = fr or _FR.get("cur") or WF
    if b is not None and (b, f0, l0, fr) in _WIN:
        return _WIN[(b, f0, l0, fr)]
    lo, hi = np.searchsorted(cells, [(f0 + fr[0]) * ROW, (f0 + fr[1] + 1) * ROW])
    w = cells[lo:hi]
    f, r = w // ROW, w % ROW
    sel = (r >= l0 + WR[0]) & (r <= l0 + WR[1])
    out = frozenset(zip((f[sel] - f0).tolist(), (r[sel] - l0).tolist())) - _WIN.get(("lut", f0, l0), frozenset())
    if b is not None:
        _WIN[(b, f0, l0, fr)] = out
    return out


_LONG = {}                                               # build -> its R24 / C16 hops (from the route records)
_PATHS = None
_LONG_MISS = set()                                       # builds with no long-hop record (no index entry, no route file):
                                                         # their R24 / C16 cells would go unsubtracted, so the check stops


def long_hops(b: int) -> tuple:
    """The long-wire hops (onto / off R24 and C16) of corpus build b, read from its route record: the corpus index leaves
    them out, so their cells were never subtracted and a wire they drive looked 'pin-sourced' (Kepler on #71: the
    C4_X37_Y23_I11 case was a C16 hop)."""
    global _PATHS
    if b in _LONG:
        return _LONG[b]
    if "_index" not in _LONG:
        # the precomputed index (mapping/longindex.py): no JSON parsed here (r3-250: ~3.5 h per chunk on benny's large
        # fuzz route records otherwise); used only if it was built from this corpus index (same build names)
        import pickle
        pi = os.path.join(OUT, "long_hops_index.pkl")
        d = pickle.load(open(pi, "rb")) if os.path.exists(pi) else None
        if d and d.get("fmt") != 3:
            # fmt 2 left out records without long hops, so 'absent' was ambiguous (r3-276 ctlall chunk01: one such build
            # stopped the check); fmt 3 lists every indexed record
            raise SystemExit(f"{pi}: format {d.get('fmt')}, rebuild it with mapping/longindex.py (format 3)")
        if d:
            d["_names"] = set(d["names"])
        _LONG["_index"] = d                                  # v3: keyed by route-file basename, int32 node ids
    if _LONG["_index"] is not None:
        nm = _EXPL["ix"]["names"][b]
        arr = _LONG["_index"]["hops"].get(nm if nm.endswith(".route.json") else nm + ".route.json")
        if arr is None:
            if (nm if nm.endswith(".route.json") else nm + ".route.json") not in _LONG["_index"]["_names"]:
                _LONG_MISS.add(b)                        # not indexed (or unreadable): unknown, not 'none'
            return ()
        nodes = _LONG["_index"]["nodes"]
        return tuple((nodes[i], nodes[j]) for i, j in arr.tolist())
    if _PATHS is None:
        import classsolve as CS_
        dirs = [CS_.CORPUS, os.environ.get("C10LP_FUZZ", os.path.join(OUT, "fuzz_corpus"))]
        dirs += [d for d in os.environ.get("C10LP_FUZZ_EXTRA", "").split(":") if d]
        _PATHS = {f: os.path.join(d, f) for d in dirs if os.path.isdir(d) for f in os.listdir(d) if f.endswith(".route.json")}
    name = _EXPL["ix"]["names"][b]
    out = []
    p = _PATHS.get(name if name.endswith(".route.json") else name + ".route.json")
    if not p:
        _LONG_MISS.add(b)
    if p:
        try:
            for path in json.load(open(p)).get("paths", {}).values():
                ns = [x[0] for x in path if isinstance(x, list) and x and isinstance(x[0], str)]
                out += [(sys.intern(a_), sys.intern(b_)) for a_, b_ in zip(ns, ns[1:])
                        if a_.startswith(("R24", "C16")) or b_.startswith(("R24", "C16"))]
        except (OSError, ValueError):
            _LONG_MISS.add(b)
    res = tuple(out)
    if len(_LONG) >= 50_000:                             # (r3-250 chunk01: MemoryError at 20 GB with 400,000 kept)
        idx = _LONG.get("_index")
        _LONG.clear()
        _LONG["_index"] = idx                                    # (cleared before storing: clearing after it and then
    _LONG[b] = res                                       # returning _LONG[b] raised KeyError in r3-250's second run)
    return res


_EXPL = {}


def explained(b, skip, f0, l0):
    """The cells build b's other routes explain, relative to (f0, l0): every other hop of b with an accepted code, its
    code moved from its own target's anchor to this one (tiersample's far-span reading subtracts the same).  Set by
    main(): _EXPL["ix"], ["acc"], ["anc"], ["CS"], ["MA"]."""
    E = _EXPL
    blk = _FR.get("blk")
    key = (b, f0, l0, blk)
    if key in E.setdefault("memo", {}):
        return E["memo"][key]
    CS, out = E["CS"], set()
    longs = set(long_hops(b)) if os.environ.get("C10LP_CC_LONG", "1") == "1" else set()
    lcells = set()                                       # cells only long hops explain (narrowed below)
    for h in tuple(E["ix"]["hops"][b]) + tuple(longs):
        if h == skip:
            continue
        tgt = lcells if h in longs else out
        k = E["kof"].get(h)
        if k is None:
            k = E["kof"][h] = (lambda k_: "|".join(map(str, k_)) if k_ else "")(CS.key_of(h[0], h[1], E["anc"], E["MA"]))
        c = E["acc"].get(k)
        if not c:
            # no solved code: the cells the assembler writes for it (the switch model's), so that 'unowned' means
            # written by no code at all (with solved codes only, 123 of 142 certified hops had 'unowned' cells nearby).
            # An UNCERTIFIED hop's model cells are unverified: like long hops they may explain cells only outside the
            # tested mux's select area (r3-253 / whyexpl: all 55 missed seeded drops of r3-251 / r3-252 were explained
            # away by uncertified hops' model cells, two long hops and some hops into neighbouring lines; 2026-12-22)
            if E.get("strict") is None:
                import certify as CF_
                import switchmodel as SM_
                E["strict"] = CF_.Strict(SM_.Model())
            okc = E.setdefault("certok", {})
            if h not in okc:
                okc[h] = not E["strict"].status(h[0], h[1]).startswith("not")
            if not okc[h]:
                tgt = lcells                             # (only outside the tested mux's select area, as long hops;
            if E.get("model") is None:                   #  certified-only made 35 of 84 certified codes 'missing' here)
                import switchmodel as S_
                E["model"] = S_.Model()
            mb = E["mcache"].get(h) if "mcache" in E else None
            if mb is None:
                E.setdefault("mcache", {})
                try:
                    mb = E["model"].bits(h[0], h[1]) or ()
                except Exception:                        # noqa: BLE001
                    mb = ()
                import lutpos as lp_
                mb = E["mcache"][h] = tuple((f, i + lp_.PLANE_START[p_]) for f, i, p_ in mb)
            for f, r in mb:
                tgt.add((f - f0, r - l0))
            continue
        pv = CS.parse(h[1])
        a = CS.vanchor(pv[1], pv[2], E["anc"]) if pv else None
        if not a:
            continue
        for fr, rr in c["code"]:
            tgt.add((a[0] + fr - f0, a[1] + rr - l0))
    # Kepler on #71 (2026-12-22): a long hop may explain a cell only outside the select area of the mux under test
    # (frames -19..-13 / +12..+15, rows -66..+3 from its anchor): unnarrowed, long hops' model cells explained away
    # dropped cells of the tested code (r3-250: 60 of 12,461 seeded drops missed; r3-245, without them, 0 of 28,792)
    # #78 (r3-266 / r3-267): the select area is the line mux's for lines; for other targets (driver muxes) the tested
    # code's own block (+-3 frames, +-1 row): there, uncertified model cells explained away 18 of 3,750 C4 seeded drops
    inside = lambda c: (((-19 <= c[0] <= -13 or 12 <= c[0] <= 15) and -66 <= c[1] <= 3)
                        or (blk is not None and blk[0] <= c[0] <= blk[1] and blk[2] <= c[1] <= blk[3]))
    out |= {c for c in lcells if not inside(c)}
    E["memo"][key] = frozenset(out)
    return E["memo"][key]


def why_gone(c, u, v, uses, ix, f0, l0, sib):
    """For a seeded drop the check missed: which step removed cell c (diagnostics, C10LP_CC_TRACE=1)."""
    with_ = uses.get((u, v), [])
    if len(with_) > WCAP:
        with_ = random.Random(_seed(u, v, 1)).sample(with_, WCAP)
    if not all(c in window(ix["cells"][b], f0, l0, b) for b in with_):
        return "not set in every build with the hop"
    if any(c in explained(b, (u, v), f0, l0) for b in with_):
        return "explained by the builds' other routes"
    wb = set(with_)
    for (a, t), bs in uses.items():
        if t == v and a != u and (sib or {}).get(a) and c not in sib[a]:
            if any(x not in wb and c in window(ix["cells"][x], f0, l0, x) for x in bs[:CAP]):
                return "set in a known sibling's build, not in its code"
    import re
    xy = lambda n: re.search(r"_X(\d+)_Y(\d+)_", n + "_").groups()
    hit = collections.Counter()
    for (a, t), bs in uses.items():
        if a == u and t != v and xy(t) != xy(v):
            if any(x not in wb and c in window(ix["cells"][x], f0, l0, x) for x in bs[:CAP]):
                px, pv_ = xy(t), xy(v)
                hit[f"control into {t.split('_X')[0]} dx {int(px[0]) - int(pv_[0])} dy {int(px[1]) - int(pv_[1])}"] += 1
    if hit:
        return "other-LAB control: " + hit.most_common(1)[0][0]
    return "other"


_UPM = {}


def _upstream_cells(b, u, f0, l0) -> set:
    """The switch model's cells, relative to (f0, l0), of every hop into u in build b (corpus index and long hops)."""
    import lutpos
    if "m" not in _UPM:
        import switchmodel as S_
        _UPM["m"] = S_.Model()
    out = set()
    if "strict" not in _UPM:
        _UPM["strict"] = set(json.load(open(os.path.join(OUT, "strict_switches_goald.json"))))
    for h in list(_EXPL["ix"]["hops"][b]) + list(long_hops(b)):
        if h[1] != u or f"{h[0]}->{h[1]}" not in _UPM["strict"]:
            continue                                     # Kepler's guard: only a certified driver explains cells
        k = (h[0], h[1])
        if k not in _UPM:
            try:
                _UPM[k] = [(f, i + lutpos.PLANE_START[p]) for f, i, p in (_UPM["m"].bits(h[0], h[1]) or [])]
            except Exception:                            # a hop the model can't place: nothing subtracted (stricter)
                _UPM[k] = []
        out |= {(f - f0, r - l0) for f, r in _UPM[k]}
    return out


def check_one(u, v, code, uses, ix, f0, l0, sib=None):
    """-> ("not checkable", reason) or ("ok", set()) or ("missing", cells)."""
    # the window covers the source's position too (fixed member LE_BUFFER_X30_Y11_I1 -> R4_X26_Y11_I20, #60: its
    # missing cell lies 118 frames from v, in the source's LAB; frames -30..34 around v never saw it)
    E_ = _EXPL
    pu = E_["CS"].parse(u) if E_.get("CS") else None
    au = (E_["CS"].vanchor(pu[1], pu[2], E_["anc"]) or E_["CS"].vanchor(pu[1], max(pu[2], 1), E_["anc"])) if pu else None
    _FR["cur"] = (min(WF[0], au[0] - f0 + WF[0]), max(WF[1], au[0] - f0 + WF[1])) if au else WF
    # ... and the code's own cells (r3-266: 7,499 C4 inputs, e.g. into C4_X13_Y2_I1 next to the M9K column, have their
    # whole code at frames +277..+284 from the target's anchor; a drop there was invisible: 82 of 100 missed drops)
    _FR["blk"] = ((min(c[0] for c in code) - 3, max(c[0] for c in code) + 3, min(c[1] for c in code) - 1,
                   max(c[1] for c in code) + 1) if code and not v.startswith("LOCAL_INTERCONNECT") else None)
    if code:
        cf = [c[0] for c in code]
        _FR["cur"] = (min(_FR["cur"][0], min(cf) - 3), max(_FR["cur"][1], max(cf) + 3))
    with_ = uses.get((u, v), [])
    # builds where u is pin-sourced (no hop into u: the route reader drops the I/O block's hop) carry the I/O switch's
    # own cells, which no code here can explain (r3-243: C4_X28_Y25_I19's far cell, set in all 6 pin-sourced builds
    # whatever the target); they say nothing about this hop's code
    if not u.startswith("LE_BUFFER") and _EXPL.get("ix") is not None:
        with_ = [b for b in with_ if any(h[1] == u for h in _EXPL["ix"]["hops"][b])
                 or any(h[1] == u for h in long_hops(b))]
    if len(with_) < MINWITH:
        return "not checkable", "fewer than 4 builds with the hop"
    mf = int(os.environ.get("C10LP_CC_MINFLAG", "0") or 0)
    if mf and len(with_) < mf:
        # experiment (#95, 2026-12-28): the intersection's false flags sat at 4-6 builds with the hop (chunk median 40)
        return "not checkable", f"fewer than {mf} builds with the hop (C10LP_CC_MINFLAG)"
    # at most WCAP builds with the hop, random: each costs a walk over all of its hops in explained(); a common hop has
    # hundreds on the full index (r3-238 restart: chunk 1 past 28 min). 40 is plenty for an 'always set' intersection
    if len(with_) > WCAP:
        with_ = random.Random(_seed(u, v, 1)).sample(with_, WCAP)
    wb = set(with_)
    oth, ws = [], set()
    sib_ = sib or {}
    for (a, b), bs in uses.items():
        # only siblings with a known code: an unknown input's build explains none of its cells, so every cell it sets
        # (its own group cells too) was counted against the code, and on the full index (many uncertified inputs routed)
        # seeded drops were caught 152 / 1,351 (r3-238 chunk 1)
        if b == v and a != u and sib_.get(a):
            for x in bs:
                if x not in wb:
                    oth.append((x, a)); ws.add(a)
    if len(ws) < 2:
        return "not checkable", "fewer than 2 other inputs with known codes routed"
    # controls: u feeding a target in another LAB only. r3-238's trace: 1,063 of 1,064 missed seeded drops were removed
    # by controls in which u fed another line of the same LAB: u's entry cells into a LAB are shared by the lines it can
    # feed there, set whenever u feeds any of them, and needed by this hop all the same
    import re
    xy = lambda n: re.search(r"_X(\d+)_Y(\d+)_", n + "_").groups()
    lab = xy(v)
    ctl = [x for (a, b), bs in uses.items() if a == u and b != v and xy(b) != lab for x in bs if x not in wb]
    # at most CAP sibling and CAP control builds, drawn at random (a common input has thousands; r3-238 CPU-bound)
    rs = random.Random(_seed(u, v, 0))
    if len(oth) > CAP:
        oth = rs.sample(oth, CAP)
    if len(ctl) > CAP:
        ctl = rs.sample(ctl, CAP)
    if NOCTL:
        # C10LP_CC_NOCTL=1 (2026-12-21): no controls. A cell set when u feeds another line of the same LAB may still be
        # needed by this hop (shared selection cells); u's driver cells are already removed by explained()
        ctl = []
    elif not ctl:
        return "not checkable", "no control (u routed elsewhere)"
    always = None
    # C10LP_CC_UPSTREAM (an experiment, NOT for use; Kepler on #95): subtracting the cells of the hop driving u let a
    # seeded drop through on benny's full index (a dropped code cell that is also a certified driver-into-u cell), even
    # with the certified-drivers-only guard, and removed no false flag; the three-way rule needs no such subtraction
    up = os.environ.get("C10LP_CC_UPSTREAM") == "1"
    for b in with_:
        w = window(ix["cells"][b], f0, l0, b) - explained(b, (u, v), f0, l0)
        if up:
            # experiment (#95): the model's cells of the hop driving u in this build (u's own mux), certified or not:
            # with few builds all using one driver into u, its cells looked always set with the hop (7 of 14 validated
            # false flags under the intersection)
            w = w - _upstream_cells(b, u, f0, l0)
        always = w if always is None else always & w
    # a cell set in a build routing another input w counts against it only where w's own code doesn't explain it: a group
    # cell shared with w is set whenever w is used, and dropping it from u's code must still be seen (v1 subtracted every
    # cell set in another input's build and missed 39 of 52 seeded drops, all group cells); an input without a known code
    # explains nothing
    sib = sib or {}
    pre = always - code                                  # always set with the hop, explained by no other route there
    seen_oth = {}                                        # cell -> explained in every sibling build where it is set?
    for b, w_ in oth:
        wb_ = window(ix["cells"][b], f0, l0, b)
        for c_ in (pre & wb_) - sib.get(w_, frozenset()):
            if seen_oth.get(c_, True):
                seen_oth[c_] = c_ in explained(b, (w_, v), f0, l0)
        always = always - (wb_ - sib.get(w_, frozenset()))
    # 'unowned' (Kepler: a cell no code writes, whichever hop it belongs to; #69 Part B in small): always set with the
    # hop, removed by the sibling step (so not this hop's), and explained by no code in the sibling builds either.  An
    # upstream hop's missing cell shows up here (r3-248: 369 of 456 missed upstream drops were removed by siblings)
    _LAST["unowned"] = {c_ for c_, ok_ in seen_oth.items() if not ok_ and c_ not in always}
    if os.environ.get("C10LP_CC_CTL", "three") == "three":
        # THE DEFAULT since 2026-12-28 (C10LP_CC_CTL=union / all select the older rules, for comparison).  Method control
        # (benny r3-276 mid D, full index, chunk02): seeded drops 4,316 / 4,316 not passed, 1,534 of them flagged (their
        # cell in no control), 2,782 undecided (= exactly the union rule's misses); 0 flags on correct codes.
        # Kepler on #95 (2026-12-28), as lib/farrule.py: a cell set with the hop and in EVERY control is u's (removed); in
        # NO control it counts against the code (a flag); in SOME controls it is undecided: neither removed (the union's
        # error) nor a flag (the intersection's), and the code goes to a probe
        sets = [window(ix["cells"][b], f0, l0, b) for b in ctl]
        cand = always - code
        inall = {c for c in cand if all(c in w for w in sets)} if sets else set()
        some = {c for c in cand - inall if any(c in w for w in sets)}
        always = always - inall
        _LAST["undecided"] = some
        miss = always - code - some
    elif os.environ.get("C10LP_CC_CTL") == "all":
        # experiment (#95 / r3-276, 2026-12-28): remove only the cells set in EVERY control build (u's own entry cells,
        # set whenever u feeds another LAB). The union (below) removes any cell set in any of up to CAP controls, so it
        # weakens with corpus density: seeded drops caught 85% on a 2,695-build slice, 24% on the full index
        inter = None
        for b in ctl:
            wc = window(ix["cells"][b], f0, l0, b)
            inter = wc if inter is None else inter & wc
        always = always - (inter or set())
    else:
        for b in ctl:
            always = always - window(ix["cells"][b], f0, l0, b)
            if not always - code:
                break
    if os.environ.get("C10LP_CC_CTL", "three") != "three":
        miss = always - code
        _LAST["undecided"] = set()
    if miss and u.startswith("LE_BUFFER") and os.environ.get("C10LP_CC_NOLEBAND") != "1":
        # the source LE's own configuration (switchmodel.LE_BAND, frames -12..+9 of the LE, its rows): output selects
        # are written with the LE, not by the hop's code. r3-241: 16 of 17 flags were exactly that (eastward links: the
        # second-path select at +8; westward: frame -1 of the LE, the direct select's row)
        import lutpos
        import re as _re
        m_ = _re.match(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)", u)
        x_, y_, i_ = int(m_[1]), int(m_[2]), int(m_[3])
        fb, lo, pl = lutpos.le_base(lutpos._predict_phys(x_, y_, i_ - i_ % 2))
        rb = lo + lutpos.PLANE_START[pl]
        miss = {c for c in miss if not (fb - 12 <= c[0] + f0 <= fb + 9 and rb - 2 <= c[1] + l0 <= rb + 3)}
    if miss:
        return "missing", miss
    if _LAST.get("undecided"):
        return "undecided", set(_LAST["undecided"])     # three-way: neither ok nor a flag; probe it
    return "ok", set()


def fixed_members(path, anc, acc, CS, MA, L) -> int:
    """--hops FILE (Kepler on #71: #60's three and #58's two as fixed members): each named switch checked with the
    model's cells as its code (the code that failed), its siblings with their accepted codes.  Caught = flagged with a
    cell the model's code lacks."""
    import lutpos
    import switchmodel as S
    m_ = S.Model()
    import certify
    st_ = certify.Strict(m_)
    hops = json.load(open(path))
    ix = CS.load_index(lazy=os.environ.get("C10LP_INDEX_LAZY") == "1")   # #103: opt-in until measured on the full index
    _EXPL.update(ix=ix, acc=acc, anc=anc, CS=CS, MA=MA, kof={}, memo={})
    want = {h.split("->")[1] for h in hops}
    srcs = {h.split("->")[0] for h in hops}
    uses = collections.defaultdict(list)
    for b, hs in enumerate(ix["hops"]):
        for h in hs:
            if h[1] in want or h[0] in srcs:
                uses[h].append(b)
    out = {}
    for h in hops:
        u, v = h.split("->")
        pv = CS.parse(v)
        # row 0 (the I/O row) has no anchor of its own; any fixed point serves for relative codes: the LAB row above
        an = CS.vanchor(pv[1], pv[2], anc) or (CS.vanchor(pv[1], 1, anc) if pv[2] == 0 else None)
        cells = m_.bits(u, v)
        if not (an and cells):
            out[h] = "no anchor or no model cells"; continue
        f0, l0 = an
        code = frozenset((f - f0, i + lutpos.PLANE_START[p_] - l0) for f, i, p_ in cells)
        sib = {}
        for (a_, b_), _bs in uses.items():
            if b_ == v and a_ != u:
                k = CS.key_of(a_, v, anc, MA)
                ks = "|".join(map(str, k)) if k else None
                if ks in acc:
                    sib[a_] = frozenset(map(tuple, acc[ks]["code"]))
                elif st_.status(a_, v).startswith(("rule", "measured", "solved")):
                    # no solved key (row 0: #58's targets): the cells certify writes for a certified sibling
                    c_ = m_.bits(a_, v)
                    if c_:
                        sib[a_] = frozenset((f - f0, i + lutpos.PLANE_START[p_] - l0) for f, i, p_ in c_)
        _WIN.clear(); _EXPL["memo"] = {}; _WIN[("lut", f0, l0)] = lut_rel(f0, l0)
        st, info = check_one(u, v, code, uses, ix, f0, l0, sib)
        out[h] = {"verdict": st, "detail": sorted(info) if isinstance(info, (set, frozenset)) else info,
                  "model code": sorted(code), "builds with the hop": len(uses.get((u, v), []))}
        print(h, "->", st, out[h]["detail"] if st != "ok" else "", f"({out[h]['builds with the hop']} builds)", flush=True)
    json.dump(out, open(os.path.join(OUT, "corpuscheck_fixed.json"), "w"), indent=0)
    return 0


def main() -> int:
    import basegen as B
    import classsolve as CS
    import linecheck as L
    import muxanalyse as MA
    a = sys.argv[1:]
    nmux = int(a[a.index("--muxes") + 1]) if "--muxes" in a else 200
    rnd = random.Random(int(a[a.index("--seed") + 1]) if "--seed" in a else 71)
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    acc = json.load(open(os.path.join(OUT, "measured_classsolve_accepted.json")))
    if "--hops" in a:
        return fixed_members(a[a.index("--hops") + 1], anc, acc, CS, MA, L)
    tkind = a[a.index("--target") + 1] if "--target" in a else "LOCAL_INTERCONNECT"
    far = "--far" in a
    if "--entry" in a:
        # #71 entry dry run: candidate muxes with the codes they would enter with ({v: {u: code}}), all checked
        M = {v: {u: frozenset(map(tuple, c)) for u, c in cs.items()} for v, cs in json.load(open(a[a.index("--entry") + 1])).items()}
    else:
        M = L.muxes(os.path.join(OUT, "measured_classsolve_accepted.json"), tkind)
    if far:
        # long-wire inputs aren't solved keys (certified by correlation): add them with the cells certify writes for
        # them, the model's, relative to the target's anchor
        import lutpos
        import switchmodel as S
        m_ = S.Model()
        for h in json.load(open(os.path.join(OUT, "strict_switches_goald.json"))):
            u_, v_ = h.split("->")
            if v_.startswith(tkind) and u_.startswith(("R24", "C16")):
                pv_ = CS.parse(v_)
                an_ = CS.vanchor(pv_[1], pv_[2], anc) if pv_ else None
                cells = m_.bits(u_, v_) if an_ else None
                if cells:
                    M.setdefault(v_, {})[u_] = frozenset((f - an_[0], i + lutpos.PLANE_START[p] - an_[1]) for f, i, p in cells)
    pool = sorted(v for v, c in M.items() if (tkind != "LOCAL_INTERCONNECT" or not L.check(c))
                  and (not far or any(u.startswith(("R24", "C16")) for u in c)))
    sample = rnd.sample(pool, min(nmux, len(pool))) if "--entry" not in a else pool
    want = set(sample)
    ix = CS.load_index(lazy=os.environ.get("C10LP_INDEX_LAZY") == "1")   # #103: opt-in until measured on the full index
    _EXPL.update(ix=ix, acc=acc, anc=anc, CS=CS, MA=MA, kof={})
    # uses: (u, v) -> builds, for the sampled targets and for every hop out of their inputs (the controls)
    ins = {u for v in sample for u in M[v]}
    uses = collections.defaultdict(list)
    for b, hs in enumerate(ix["hops"]):
        for h in hs:
            if h[1] in want or h[0] in ins or (SEEDKIND == "upstream" and h[1] in ins):
                uses[h].append(b)                    # (upstream seeding: also the hops into each input, #78)
    print(f"{len(sample)} certified line muxes sampled; {len(ix['hops'])} builds in the local index", flush=True)
    by_v, by_u = collections.defaultdict(list), collections.defaultdict(list)
    for k in uses:
        by_v[k[1]].append(k)
        by_u[k[0]].append(k)
    res = collections.Counter(); seeded = collections.Counter(); finds = []; misses = []; undec = []; verd = {}
    import time
    t0 = time.time()
    for i_, v in enumerate(sample):
        if i_ % 25 == 0:
            print(f"  {i_} / {len(sample)} muxes, {time.time() - t0:.0f} s", flush=True)
        pv = CS.parse(v)
        an = CS.vanchor(pv[1], pv[2], anc)
        if not an:
            continue
        f0, l0 = an
        _WIN[("lut", f0, l0)] = lut_rel(f0, l0)
        # (by_v / by_u: was a scan of all of 'uses' per mux, quadratic: r3-237 ran > 3 h)
        _EXPL["memo"] = {}                               # per mux: the memo grew without bound (r3-237: 45 GB)
        _WIN.clear()
        if len(_EXPL["kof"]) > 2_000_000:
            _EXPL["kof"].clear()
        if len(_EXPL.get("mcache", ())) > 2_000_000:
            _EXPL["mcache"].clear()
        sub = {k: uses[k] for k in by_v.get(v, ())}
        for u_ in M[v]:
            for k in by_u.get(u_, ()):
                sub[k] = uses[k]
        for u, code in M[v].items():
            sib = {w: c for w, c in M[v].items() if w != u}
            st, info = check_one(u, v, code, sub, ix, f0, l0, sib)
            res[st if st != "not checkable" else f"not checkable: {info}"] += 1
            verd[f"{u}->{v}"] = st if st != "not checkable" else f"not checkable: {info}"     # --verdicts (Kepler on #102)
            if st != "not checkable" and _LAST.get("unowned"):
                res["(also: unowned cells seen next to the hop)"] += 1
            if st == "missing":
                finds.append({"hop": f"{u}->{v}", "code": sorted(code), "always set, not explained": sorted(info)})
            elif st == "undecided":
                undec.append({"hop": f"{u}->{v}", "code": sorted(code), "set in some controls": sorted(info)})
            if st == "not checkable" or len(code) < 2:
                continue
            if far and not u.startswith(("R24", "C16")):
                continue
            # class-level seeding: the code without one of its cells (as it would be at every position); --far: the
            # long-wire input's cell farthest from its other cells (13 / 24 rows away by design: an out-of-block drop,
            # the kind #60's real cases were; Kepler on #71, 2026-12-21)
            c = max(sorted(code), key=lambda x: sum(abs(x[1] - y[1]) for y in code)) if far else rnd.choice(sorted(code))
            if SEEDKIND == "swap":
                # Kepler (#71): two inputs' codes exchanged; the check should see the swapped-in cells unset
                others = [w for w in sorted(M[v]) if w != u and M[v][w] != code]
                if others:
                    w = rnd.choice(others)
                    st2, info2 = check_one(u, v, M[v][w], sub, ix, f0, l0, sib)
                    seeded[("swap", "caught" if st2 == "missing" else "missed")] += 1
                continue
            if SEEDKIND == "upstream":
                # Kepler (#71): a cell dropped from the code of the hop that drives u (as if that class code lacked it):
                # in the builds using u -> v, the cell is then explained by nothing and must be reported as unowned
                drv = collections.Counter(h for b in uses.get((u, v), [])[:WCAP] for h in ix["hops"][b] if h[1] == u)
                if not drv:
                    continue
                dh = drv.most_common(1)[0][0]
                k = _EXPL["kof"].get(dh) or "|".join(map(str, CS.key_of(dh[0], dh[1], anc, MA) or ()))
                if not acc.get(k):
                    continue
                dpv = CS.parse(dh[1]); da = CS.vanchor(dpv[1], dpv[2], anc)
                if not da:
                    continue
                dc = rnd.choice(sorted(map(tuple, acc[k]["code"])))
                cell = (da[0] + dc[0] - f0, da[1] + dc[1] - l0)
                saved = acc[k]
                acc[k] = dict(saved, code=[x for x in saved["code"] if tuple(x) != dc])
                _EXPL["memo"] = {}
                # only the builds where dh drives u (Kepler: 'unowned for the builds that use it')
                sub2 = dict(sub)
                sub2[(u, v)] = [b for b in sub.get((u, v), []) if dh in ix["hops"][b]]
                st2, info2 = check_one(u, v, code, sub2, ix, f0, l0, sib)
                acc[k] = saved
                _EXPL["memo"] = {}
                if cell in _LAST.get("unowned", ()):
                    seeded[("upstream", "caught as unowned")] += 1
                    acc[k] = saved; _EXPL["memo"] = {}
                    continue
                v2 = ("caught" if st2 == "missing" and cell in info2 else
                      "not checkable (too few builds with that driver)" if st2 == "not checkable" else "missed")
                if v2 != "caught":
                    # Kepler (#78): the driver hop dh -> u is itself an input of u's own mux; is the dropped cell caught
                    # when dh is checked as a member there (same builds, its code without the cell, anchored at u)?
                    dcode = frozenset(tuple(x) for x in saved["code"] if tuple(x) != dc)
                    acc[k] = dict(saved, code=[list(x) for x in dcode]); _EXPL["memo"] = {}   # the fault in place
                    # u's own mux: the other inputs into u with known codes (accepted keys), as check_one's siblings
                    # (r3-269: without them every driver check was 'not checkable', 124 / 124)
                    sib3 = {}
                    for (a3, b3) in uses:
                        if b3 == dh[1] and a3 != dh[0]:
                            k3 = _EXPL["kof"].get((a3, b3)) or "|".join(map(str, CS.key_of(a3, b3, anc, MA) or ()))
                            if acc.get(k3):
                                sib3[a3] = frozenset(map(tuple, acc[k3]["code"]))
                    st3, info3 = check_one(dh[0], dh[1], dcode, uses, ix, da[0], da[1], sib3)
                    acc[k] = saved; _EXPL["memo"] = {}
                    seeded[("driver's own check gave", (st3 + ": " + str(info3)[:60]) if st3 == "not checkable" else
                            st3 if st3 != "missing" else ("missing, with the dropped cell" if dc in info3 else "missing, other cells"))] += 1
                    if os.environ.get("C10LP_CC_DBG"):
                        print("DBG", dh, dc, st3, sorted(info3)[:4] if isinstance(info3, (set, frozenset, list)) else info3, len(uses.get(dh, [])), flush=True)
                    if st3 == "missing" and dc in info3:
                        v2 = "caught by the driver's own mux check" if v2 == "missed" else v2 + " (but caught by the driver's own mux check)"
                seeded[("upstream", v2)] += 1
                if TRACE and st2 != "not checkable" and not (st2 == "missing" and cell in info2):
                    acc[k] = dict(saved, code=[x for x in saved["code"] if tuple(x) != dc]); _EXPL["memo"] = {}
                    seeded[("upstream missed because", why_gone(cell, u, v, sub2, ix, f0, l0, sib))] += 1
                    acc[k] = saved; _EXPL["memo"] = {}
                continue
            st2, info2 = check_one(u, v, code - {c}, sub, ix, f0, l0, sib)
            rest = [x for x in code if x != c]
            inb = all(abs(c[1] - y[1]) <= 1 and abs(c[0] - y[0]) <= 3 for y in rest)
            # (three-way: an undecided drop isn't passed, Kepler on #95)
            seeded[("in block" if inb else "outside", "caught" if st2 in ("missing", "undecided") and c in info2
                    else "missed")] += 1
            if not (st2 == "missing" and c in info2):
                # every missed seeded drop by name (r3-250 chunk01 had one and no record of which: 2026-12-22)
                misses.append({"hop": f"{u}->{v}", "code": sorted(code), "dropped": list(c), "verdict": st2})
            if TRACE and not (st2 == "missing" and c in info2):
                seeded[("missed because", why_gone(c, u, v, sub, ix, f0, l0, sib))] += 1
    print("certified codes:", dict(res))
    print("seeded drops:", dict(seeded))
    if _LONG_MISS:
        # r3-276: a worktree without fuzz_corpus / long_hops_index.pkl read its fuzz builds as having no long-wire hops,
        # silently (and caught 33% of seeded drops instead of ~90%, suspected cause); fail closed unless explicitly allowed
        print(f"STOP: {len(_LONG_MISS)} builds had no long-hop record (no long_hops_index.pkl entry and no route file "
              f"under the corpus / C10LP_FUZZ); their R24 / C16 cells were not subtracted", flush=True)
        if os.environ.get("C10LP_CC_ALLOW_NOLONG") != "1":
            return 3
    if "--verdicts" in a:
        # per checked hop its verdict (ok / missing / undecided / not checkable: reason), so a later step can split what
        # the check did not judge by its other evidence (Kepler on #102: the 6,114 not checkable of r3-278)
        json.dump(verd, gzip.open(a[a.index("--verdicts") + 1], "wt"))
    json.dump({"certified": dict(res), "seeded": {f"{a}|{b}": n for (a, b), n in seeded.items()}, "findings": finds,
               "undecided": undec, "seeded misses": misses},
              gzip.open(a[a.index("--out") + 1], "wt") if "--out" in a and a[a.index("--out") + 1].endswith(".gz")
              else open(a[a.index("--out") + 1] if "--out" in a else os.path.join(OUT, "corpuscheck.json"), "w"), indent=0)
    return 0


if __name__ == "__main__":
    sys.exit(main())

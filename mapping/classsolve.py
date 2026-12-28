#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal D (D-R1): routing switch codes solved from the corpus per position class, Project X-Ray's segmatch pooled the
way X-Ray and Prjtrellis pool over a tile type (the user's decision, 2026-12-11; docs/DECISIONS.md).

A switch u -> v is keyed relative to its target wire v: (u's kind, index and offset from v; v's kind and index; the
position class of the LAB at v's coordinates).  Its specimens are every corpus build that routes the switch at any
position of that class (at least 6 builds at at least 3 positions).  Its code, relative to that LAB's anchor (frame,
row), is the set of cells set in every sampled positive, minus the background: cells set in at least 20% of the
random negatives (builds where v receives nothing, at the positives' positions), and each frequent companion's cells
(set in at least half of the builds that route that companion but not v); a companion never seen without v makes the
key inseparable.  The search window is centred where the switch model locates the mux.  The positives are split in
two halves whose codes must agree; the code must be non-empty, lie within one LAB's area and be set at every corpus
use of the key.  Seeds are stable.  Codes go to out/measured_classsolve.json; certify.Strict uses them only with
C10LP_GOALD=1, until goal D's acceptance test (held-out reassembly, replay of known errors) is in place.

  classsolve.py index [--jobs J]          corpus index (local cache, out/corpus_index.pkl): hops and set cells per build
  classsolve.py solve [--jobs J] [--min-pos N] [--keys FILE]   -> out/measured_classsolve.json
  classsolve.py validate                  solved codes against every directly measured code of the same switch
"""
from __future__ import annotations

import collections
import json
import os
import pickle
import random
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
CORPUS = os.path.expanduser(os.environ.get("C10LP_CORPUS", "~/.cache/c10lp-corpus"))
INDEX = os.environ.get("C10LP_INDEX", os.path.join(OUT, "corpus_index.pkl"))
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N(\d+)_I(\d+)$")
KINDS = ("LE_BUFFER", "R4", "C4", "LOCAL_INTERCONNECT")
# #59 (opt-in until the long-wire solve is checked): C10LP_CS_LONG=1 indexes and solves hops onto / off the long wires
# too; with it, use a separate C10LP_INDEX, and C10LP_FUZZ_EXTRA=DIR[:DIR] adds corpus directories (out/fuzz_long)
if os.environ.get("C10LP_CS_LONG") == "1":
    KINDS = KINDS + ("R24", "C16")
ROW = 1 << 16                                            # cell code = frame * ROW + row
FR, RR = (-30, 34), (-170, 10)                          # the window around v's anchor (frames, rows)


def parse(n):
    m = NODE.match(n)
    return (m[1], int(m[2]), int(m[3]), int(m[5])) if m else None


# ---------------------------------------------------------------- index
def _one(rp):
    import lutpos
    try:
        route = json.load(open(rp))
        a = np.frombuffer(open(rp.replace(".route.json", ".rbf"), "rb").read(), dtype=np.uint8)
    except (OSError, ValueError):
        return None
    zero = _ZERO
    if len(a) != len(zero):
        return None
    d = a & ~zero
    cells = []
    for o in np.nonzero(d)[0]:
        if o < 32:
            continue
        f, i = divmod(int(o) - 32, 255)
        if i >= 253:
            # the frame's CRC-16 (bytes 253-254), not configuration: planes start 251-252 rows apart, so a CRC byte
            # has the row number of a real cell of the next plane (bytes 1-3); counted as cells, checksum bits posed as
            # "missing" mux cells (120 of benny's 134 failing keys, 2026-12-11; sdecode.cells always skipped them)
            continue
        for p in range(8):
            if d[o] >> p & 1 and p in lutpos.PLANE_START:
                cells.append(f * ROW + i + lutpos.PLANE_START[p])
    hops, intos = set(), set()
    for path in route.get("paths", {}).values():
        nodes = [n[0] for n in path if isinstance(n, list) and n and isinstance(n[0], str)]
        for u, v in zip(nodes, nodes[1:]):
            pu, pv = parse(u), parse(v)
            if pv:
                intos.add(v)                             # anything into v, from any kind of source (C16, R24, I/O)
            if pu and pv and pu[0] in KINDS and pv[0] in KINDS:
                hops.add((u, v))
    return os.path.basename(rp), np.array(sorted(cells), dtype=np.int64), sorted(hops), sorted(intos)


_ZERO = None


def _init():
    global _ZERO
    _ZERO = np.frombuffer(open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read(), dtype=np.uint8)


def index(jobs: int):
    # the Quartus corpus and the fuzz corpus (mapping/rcffuzz.py: builds with routes forced through rare switches)
    dirs = [CORPUS, os.environ.get("C10LP_FUZZ", os.path.join(OUT, "fuzz_corpus"))]
    dirs += [d for d in os.environ.get("C10LP_FUZZ_EXTRA", "").split(":") if d]
    files = sorted(os.path.join(d, f) for d in dirs if os.path.isdir(d) for f in os.listdir(d) if f.endswith(".route.json"))
    # format 2 (#50): node names stored once ("nodes"), each build's hops an int32 (n, 2) array of node ids and its
    # "into" nodes an int32 array: the parent no longer holds ~80 million unshared string tuples. load_index() returns
    # the old shape (lists of (str, str) tuples, one object per distinct name and hop), so results are unchanged.
    names, cells, hops, intos = [], [], [], []
    nid = {}
    ids = lambda xs: np.fromiter((nid.setdefault(x, len(nid)) for x in xs), dtype=np.int32, count=len(xs))
    with ProcessPoolExecutor(jobs, initializer=_init) as ex:
        for r in ex.map(_one, files, chunksize=64):
            if r:
                names.append(r[0]); cells.append(r[1])
                hops.append(ids([x for h in r[2] for x in h]).reshape(-1, 2)); intos.append(ids(r[3]))
    nodes = [None] * len(nid)
    for x, i in nid.items():
        nodes[i] = x
    del nid
    pickle.dump({"fmt": 2, "nodes": nodes, "names": names, "cells": cells, "hops": hops, "intos": intos},
                open(INDEX + ".tmp", "wb"), protocol=5)
    os.replace(INDEX + ".tmp", INDEX)
    print(f"{len(names)} builds indexed ({sum(len(h) for h in hops)} routed hops, "
          f"{sum(len(c) for c in cells)} set cells) -> {INDEX}")


MM_KEYS = ("cells", "hops", "intos")                   # per-build arrays of a format-2 index


def load_raw(path: str) -> dict:
    """A format-2 index as stored: a pickle, or (#103) a memory-mapped directory written by mapping/mmindex.py, whose
    per-build arrays are read-only views into one file per key, so every process on the machine shares one copy of the
    data (the page cache) instead of holding its own (~9.9 GB per process on benny's full index)."""
    if os.path.isdir(path):
        import json
        meta = json.load(open(os.path.join(path, "meta.json")))
        ix = {"fmt": meta["fmt"], "nodes": json.load(open(os.path.join(path, "nodes.json"))),
              "names": json.load(open(os.path.join(path, "names.json")))}
        for k in MM_KEYS:
            a = np.load(os.path.join(path, f"{k}.npy"), mmap_mode="r")
            o = np.load(os.path.join(path, f"{k}_off.npy"))
            ix[k] = [a[o[b]:o[b + 1]] for b in range(len(o) - 1)]
        if any(len(ix[k]) != len(ix["names"]) for k in MM_KEYS):
            raise SystemExit(f"{path}: per-build lists of different lengths (damaged index directory)")
        return ix
    return pickle.load(open(path, "rb"))


class _LazyBuilds:
    """#103: a format-2 index's per-build arrays seen as the old per-build lists, built on access from the (possibly
    memory-mapped, shared) arrays instead of all at load: ix["hops"][b] -> [(u, v), ...] with one tuple object per
    distinct hop, ix["intos"][b] -> [name, ...].  Values and order are those of the eager form; the last CACHE builds
    are kept.  Iteration yields every build's list without keeping it."""
    CACHE = 20000

    def __init__(self, arrays, nodes, pairs: bool):
        self.a, self.nodes, self.pairs, self.ht, self.cache = arrays, nodes, pairs, {}, {}

    def __len__(self):
        return len(self.a)

    def _make(self, a):
        nodes = self.nodes
        if not self.pairs:
            return [nodes[i] for i in a.tolist()]
        ht = self.ht
        ks = ((a[:, 0].astype(np.int64) << 32) | a[:, 1]).tolist() if len(a) else []
        return [ht.get(k) or ht.setdefault(k, (nodes[k >> 32], nodes[k & 0xFFFFFFFF])) for k in ks]

    def __getitem__(self, b):
        if isinstance(b, slice):
            return [self[i] for i in range(*b.indices(len(self)))]
        r = self.cache.get(b)
        if r is None:
            if len(self.cache) >= self.CACHE:
                self.cache.clear()
            r = self.cache[b] = self._make(self.a[b])
        return r

    def __iter__(self):
        for a in self.a:
            yield self._make(a)


def load_index(path: str = None, lazy: bool = False) -> dict:
    """The corpus index in its old shape: ix["hops"][b] a list of (u, v) node-name tuples, ix["intos"][b] a list of
    names; one object per distinct name and per distinct hop. Reads format 2 (#50) and the old format.
    lazy=True (#103, format 2 only): the same lists, built per build on access (_LazyBuilds), so a process holds only
    the arrays (shared when memory-mapped) instead of ~200 million list entries."""
    ix = load_raw(path or INDEX)
    if ix.get("fmt") == 2 and lazy:
        nodes = ix.pop("nodes")
        ix["hops"] = _LazyBuilds(ix["hops"], nodes, True)
        ix["intos"] = _LazyBuilds(ix["intos"], nodes, False)
        return ix
    if ix.get("fmt") == 2:
        nodes = ix.pop("nodes")
        ht = {}
        for b, a in enumerate(ix["hops"]):
            ks = ((a[:, 0].astype(np.int64) << 32) | a[:, 1]).tolist() if len(a) else []
            ix["hops"][b] = [ht.get(k) or ht.setdefault(k, (nodes[k >> 32], nodes[k & 0xFFFFFFFF])) for k in ks]
        for b, a in enumerate(ix["intos"]):
            ix["intos"][b] = [nodes[i] for i in a.tolist()]
        return ix
    # old format: one object per distinct node name and per distinct hop (memory, the worker's solve: unpickling makes
    # a new string pair and tuple for each of ~80 million routed hops; values and types unchanged)
    names_, hops_ = {}, {}
    nm = lambda s_: names_.setdefault(s_, s_)
    for b, hs in enumerate(ix["hops"]):
        ix["hops"][b] = [hops_.get(h) or hops_.setdefault(h, (nm(h[0]), nm(h[1]))) for h in hs]
    for b, vs in enumerate(ix["intos"]):
        ix["intos"][b] = [nm(v) for v in vs]
    return ix


# ---------------------------------------------------------------- solve
_IX = None                                               # the index and derived tables, shared by forked workers


class _CSR:
    """id -> builds, as one sorted int32 array with offsets (#50: the solver's tables were dicts of Python lists / sets,
    tens of GB at 100,000 builds). Rows keep the order the builds were added in (ascending)."""
    def __init__(self, rows, vals, n):
        rows = np.frombuffer(rows, dtype=np.int32) if not isinstance(rows, np.ndarray) else rows
        vals = np.frombuffer(vals, dtype=np.int32) if not isinstance(vals, np.ndarray) else vals
        o = np.argsort(rows, kind="stable")
        self.v = vals[o].copy()
        self.p = np.zeros(n + 1, dtype=np.int64)
        np.cumsum(np.bincount(rows, minlength=n), out=self.p[1:])

    def row(self, i):
        return self.v[self.p[i]:self.p[i + 1]]


class _Every:                                            # hop -> builds routing it (non-held), as before: .get(h, [])
    def __init__(self, hid, csr):
        self.hid, self.c = hid, csr

    def get(self, h, d=None):
        i = self.hid.get(h)
        return d if i is None or self.c.p[i] == self.c.p[i + 1] else self.c.row(i).tolist()


class _Into:                                             # v -> builds routing anything into it: "b in into[v]"
    class _Row:
        def __init__(self, a):
            self.a = a

        def __contains__(self, b):
            j = np.searchsorted(self.a, b)
            return j < len(self.a) and self.a[j] == b

    def __init__(self, nid, csr):
        self.nid, self.c = nid, csr

    def __getitem__(self, v):
        i = self.nid.get(v)
        return self._Row(self.c.row(i) if i is not None else np.zeros(0, dtype=np.int32))


class _Keyed:                                            # key -> [(build, v)] in the old order (build, then hop order)
    def __init__(self, kid, hv, kcsr, hcsr):
        self.kid, self.hv, self.kc, self.hc = kid, hv, kcsr, hcsr

    def __getitem__(self, k):
        i = self.kid.get(k)                              # (a missing key: [], as the old defaultdict)
        if i is None:
            return []
        return [(b, self.hv[h]) for b, h in zip(self.kc.row(i).tolist(), self.hc.row(i).tolist())]

    def get(self, k, d=None):
        return self[k] if k in self.kid else d

    def __contains__(self, k):
        return k in self.kid

    def __iter__(self):
        return iter(self.kid)

    def __len__(self):
        return len(self.kid)


def _load():
    import array
    import basegen as B
    import muxanalyse as MA
    import switchmodel as S
    ix = load_index()
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    held = {b for b, n in enumerate(ix["names"]) if held_out(n) or not from_source(n)}   # (and other sources: out)
    # compact tables (#50), same content as the dicts of lists / sets they replace (checked
    # against them on the full local corpus, RESEARCH_LOG 2026-12-15)
    nid, ib, iv = {}, array.array("i"), array.array("i")
    for b, vs in enumerate(ix["intos"]):
        for v in vs:
            iv.append(nid.setdefault(v, len(nid))); ib.append(b)
    into = _Into(nid, _CSR(iv, ib, len(nid)))
    del ib, iv
    hid, hv, hkey = {}, [], []                           # distinct hop -> id; its v; its key id (-1: none)
    kid = {}
    eb, eh, kb, kh, kk = (array.array("i") for _ in range(5))
    for b, hs in enumerate(ix["hops"]):
        if b in held:                                    # held-out builds: never specimens (mapping/holdout.py)
            continue
        for h in hs:
            i = hid.get(h)
            if i is None:
                i = hid[h] = len(hv)
                hv.append(h[1])
                k = key_of(h[0], h[1], anc, MA)
                hkey.append(kid.setdefault(k, len(kid)) if k else -1)
            eb.append(b); eh.append(i)
            if hkey[i] >= 0:
                kk.append(hkey[i]); kb.append(b); kh.append(i)
    every = _Every(hid, _CSR(eh, eb, len(hv)))
    del eb, eh
    kka = np.frombuffer(kk, dtype=np.int32)
    keyed = _Keyed(kid, hv, _CSR(kka, kb, len(kid)), _CSR(kka, kh, len(kid)))
    del kk, kb, kh, kka
    return dict(ix=ix, anc=anc, every=every, into=into, keyed=keyed, m=S.Model(), held=held)


def from_source(name: str) -> bool:
    """C10LP_SOLVE_SOURCE=corpus: only Quartus's own corpus builds (not fuzz builds, "__fz" in the name) are specimens,
    background or evaluation builds, so a code two machines accept rests on two data sources (the coordinator's
    Quartus corpus, the worker's fuzz builds), not just two machines (the user's decision, 2026-12-13)."""
    return not (os.environ.get("C10LP_SOLVE_SOURCE") == "corpus" and "__fz" in name)


def held_out(name: str) -> bool:
    """The acceptance test's held-out set (mapping/holdout.py), about 10%; the solver never sees it.  Quartus corpus
    builds by their template's position (builds of one template with other LUT masks share its routes, so a split by
    build would leave the same routes on both sides: review D1 / D2); fuzz builds, each with its own routes, by build."""
    import re
    import zlib
    m = re.search(r"_X(\d+)Y(\d+)(?:N\d+)?__", name)
    key = name if ("__fz" in name or not m) else f"X{m[1]}Y{m[2]}"
    return zlib.crc32(key.encode()) % 10 == 0


_GRID = None


def vanchor(x: int, y: int, anc):
    """v's anchor (frame, row) for a solved code: its LAB's, or for a wire starting where there is no LAB (the M9K / DSP
    columns, column 0, the grid's hole) the LAB grid's lines there: anchors form a grid (one frame per LAB column, one
    row per LAB row), and a column without LABs takes the frames right after the LAB column before it (column 0: the
    35 before column 1).  Any fixed choice serves, as such keys carry the column in their class.  None outside rows
    1-28 (the I/O rows)."""
    global _GRID
    a = anc.get((x, y))
    if a:
        return a
    if _GRID is None:
        fx, ly = {}, {}
        for (xx, yy), (f0, l0) in anc.items():
            fx[xx], ly[yy] = f0, l0
        _GRID = (fx, ly)
    fx, ly = _GRID
    if y not in ly:
        return None
    f = fx.get(x)
    if f is None:
        f = fx[x - 1] + 35 if x - 1 in fx else fx[1] - 35 if x == 0 and 1 in fx else None
    return (f, ly[y]) if f is not None else None


ROWPOOL = os.environ.get("C10LP_KEY_ROWPOOL") == "1"


_MAXX = {}                                               # id(anchor table) -> its largest column


def key_of(u, v, anc, MA):
    pu, pv = parse(u), parse(v)
    if not (pu and pv):
        return None
    lab = (pv[1], pv[2]) in anc
    if not lab and vanchor(pv[1], pv[2], anc) is None:
        return None
    # a source that can't exist names no switch (issue #29: enumerating a key over its class reached LE buffers at
    # column 41, beyond the LAB grid): an LE buffer outside a LAB, or a source beyond the die's columns (wires in
    # column 0 and in the M9K / DSP columns, which hold no LABs, are real and stay)
    mx = _MAXX.get((id(anc), len(anc)))
    if mx is None:                                       # (#61: was recomputed over 963 anchors on every call)
        mx = _MAXX[(id(anc), len(anc))] = max(x for x, _y in anc)
    if (pu[0] == "LE_BUFFER" and (pu[1], pu[2]) not in anc) or not 0 <= pu[1] <= mx:
        return None
    # a switch whose ends straddle a clock spine (between X12 / X13 and X29 / X30) is its own class: the frame layout
    # shifts there, so a code relative to v's anchor differs from its column class's (the evaluation half's two
    # "extra" failures, LE X31 -> R4 X28, 2026-12-11; goal C's r4r4 spine rule is the same exception)
    lo_, hi_ = sorted((pu[1], pv[1]))
    cross = any(lo_ <= s_ < hi_ for s_ in (12, 29))
    # a wire starting where there is no LAB (an M9K / DSP column, column 0, the hole): its own class, N<column> and the
    # row class, never merged with a LAB column's (goal D: 38,606 switches had no key, 2026-12-12)
    cls = (MA.pclass(pv[1], pv[2]) if lab
           else f"N{pv[1]}" + (f"Y{pv[2]}" if pv[2] in MA.SPECIAL_Y else f"y{pv[2] % 4}"))
    # positions with their own structure get their own classes (the user's OK, 2026-12-13): a switch with an end next to
    # the LAB grid's hole (X1-X9, Y14-Y20: goal C's hole rule keeps class codes out there) is "+hole"; an R4 -> R4 into an
    # R4 starting at the clock-spine columns (X11-X14, X28-X31: the r4r4 rule's guard) is "+sp".  A code solved for
    # such a class comes from those positions only
    hole = any(1 <= p_[1] <= 9 and 14 <= p_[2] <= 20 for p_ in (pu, pv))
    sp = pu[0] == pv[0] == "R4" and pv[1] in (11, 12, 13, 14, 28, 29, 30, 31)
    # C10LP_KEY_ROWPOOL=1 (plan step 1b, 2026-12-13; default off until a pooled solve is compared key by key): the key
    # loses its row class, so the specimens of every row of a column class pool, as the tile-type projects key by tile
    # type.  Measured on the r3-113 table: with the same column class, codes agree across row classes in 98.6% of
    # comparisons and the special rows Y1 / Y2 / Y27 / Y28 in 6,928 of 6,929; kept per row: LE_BUFFER -> R4 (its R4
    # driver is row-dependent: 437 of the 505 exceptions) and keys straddling a clock spine (+spine differs in 4%).
    # r3-115 (pooled solve, held-out test): all 31 evaluation-half failures and 854 of 888 selection-half failures were
    # hops into R4 from any source, so no hop into an R4 pools (its driver select depends on the row)
    if ROWPOOL and not cross and pv[0] != "R4":
        cls = re.sub(r"[yY]\d+$", "", cls) + "*"
    return (pu[0], pu[3], pu[1] - pv[1], pu[2] - pv[2], pv[0], pv[3],
            cls + ("+spine" if cross else "") + ("+hole" if hole else "") + ("+sp" if sp else ""))


_SIB = None


def _siblings():
    """target wire -> the model's sources into it (strict switches and the unverified list), for C10LP_SIBLING_WINDOW."""
    global _SIB
    if _SIB is None:
        import collections as _c
        _SIB = _c.defaultdict(list)
        hs = set(json.load(open(os.path.join(OUT, "strict_switches_goald.json"))))
        p_ = os.path.join(OUT, "coverage_unverified.json")
        if os.path.exists(p_):
            hs |= {h for v_ in json.load(open(p_)).values() for h in v_}
        for h in hs:
            a_, b_ = h.split("->")
            _SIB[b_].append(a_)
    return _SIB


def model_window(k, v):
    """The window (frames, rows relative to v's anchor) around where the switch model puts this switch's mux: the
    model locates every mux, even where its bit codes aren't trusted.  None: the model has no cells for it."""
    import lutpos
    pv = parse(v)
    u = f"{k[0]}_X{pv[1] + k[2]}_Y{pv[2] + k[3]}_N0_I{k[1]}"
    try:
        cells = _IX["m"].bits(u, v)
    except Exception:                                    # noqa: BLE001
        cells = None
    if not cells and os.environ.get("C10LP_SIBLING_WINDOW") == "1":
        # #71 (analysis): a switch the model lacks (about half of the hops Quartus uses) has no cells of its own, but its
        # mux is located by the target v: take the cells of a model switch into the same v.  Off by default: the
        # solver's acceptance (hold-out, gate) applies as usual; certifying such switches is a separate decision
        for u2 in _siblings().get(v, ()):
            try:
                cells = _IX["m"].bits(u2, v)
            except Exception:                            # noqa: BLE001
                cells = None
            if cells:
                break
    if not cells:
        return None
    fa, la = vanchor(pv[1], pv[2], _IX["anc"])
    fs = [f - fa for f, _i, _p in cells]
    rs = [i + lutpos.PLANE_START[p] - la for _f, i, p in cells]
    return (min(fs) - 12, max(fs) + 12), (min(rs) - 40, max(rs) + 40)


def rel_window(b, v, win=None):
    """Build b's set cells in the window around v's anchor (FR / RR, or win), relative to the anchor, as codes."""
    pv = parse(v)
    f0, l0 = vanchor(pv[1], pv[2], _IX["anc"])
    fr, rr = win or (FR, RR)
    c = _IX["ix"]["cells"][b]
    lo, hi = np.searchsorted(c, [(f0 + fr[0]) * ROW, (f0 + fr[1] + 1) * ROW])
    w = c[lo:hi]
    f, r = w // ROW, w % ROW
    sel = (r >= l0 + rr[0]) & (r <= l0 + rr[1])
    return frozenset(((f[sel] - f0) * ROW + (r[sel] - l0) + ROW // 2).tolist())     # row offset kept positive


def translate(h, v_from, v_to):
    """Hop h (absolute, near v_from) moved by the offset v_from -> v_to."""
    a, b = parse(v_from), parse(v_to)
    dx, dy = b[1] - a[1], b[2] - a[2]
    out = []
    for n in h:
        p = parse(n)
        out.append(f"{p[0]}_X{p[1] + dx}_Y{p[2] + dy}_N0_I{p[3]}")
    return tuple(out)


_LECFG = {}


def le_config(k, v) -> frozenset:
    """A driver from an LE buffer: the source LE's own configuration cells, which are set whenever it drives anything
    and so can never be separated from the switch by specimens (the cross-machine comparison of 2026-12-11: 95 of 111
    disagreeing keys were drivers with an extra cell at the source LE).  Taken from the decoder's rule bundles for that
    LE (flow/sdecode.py rule_bundles: output selects, second-path selects, used / feedback, pair select) and its LUT
    cells, as the assembler writes them; relative to v's anchor, left out of the code (X-Ray subtracts known bits)."""
    if k[0] != "LE_BUFFER":
        return frozenset()
    import lutpos
    import sdecode as SD
    pv = parse(v)
    ux, uy, b = pv[1] + k[2], pv[2] + k[3], k[1]
    n = b - b % 2
    if (ux, uy) not in _LECFG:
        try:
            _LECFG[(ux, uy)] = SD.rule_bundles({(ux, uy)})
        except Exception:                                # noqa: BLE001  (review nit: an empty fallback silently
            _LECFG[(ux, uy)] = None                      # turned the subtraction off for the LAB; now the key is refused)
    if _LECFG[(ux, uy)] is None:
        return None
    cells = set()
    for key, cs in _LECFG[(ux, uy)].items():
        if key[0] in ("osel", "osel2", "used", "feedback", "pair") and key[1:4] == (ux, uy, n):
            cells |= set(cs)
    try:
        cells |= {tuple(c) for c in lutpos._predict_phys(ux, uy, n)}
    except (ValueError, KeyError):
        pass
    fa, la = vanchor(pv[1], pv[2], _IX["anc"])
    return frozenset((f - fa) * ROW + (i + lutpos.PLANE_START[p_] - la) + ROW // 2 for f, i, p_ in cells)


def local(code) -> bool:
    """All cells within one LAB's area relative to some anchor offset: frames span <= 48, rows span <= 93."""
    if not code:
        return False
    fs = [c // ROW for c in code]
    rs = [c % ROW for c in code]
    return max(fs) - min(fs) <= 48 and max(rs) - min(rs) <= 93


def solve_key(k, minpos=6, maxpos=40, nneg=200):
    import zlib
    rnd = random.Random(zlib.crc32(repr(k).encode()))  # stable across processes (review D5: hash() is salted)
    inst = _IX["keyed"][k]
    if len(inst) < minpos:
        return k, None, "fewer than %d specimens" % minpos
    # positives sampled per position, round-robin (review: a random sample of a key dominated by one position could
    # sit there entirely, so the code rested on one position whatever the rule counted)
    byp = collections.defaultdict(list)
    for b_, v_ in inst:
        byp[v_].append((b_, v_))
    for lst in byp.values():
        rnd.shuffle(lst)
    order = sorted(byp, key=lambda v_: rnd.random())
    pos = []
    while len(pos) < min(maxpos, len(inst)):
        for v_ in order:
            if byp[v_] and len(pos) < maxpos:
                pos.append(byp[v_].pop())
    positions = {v for _b, v in pos}
    few = None
    if len({v for _b, v in inst}) < 3:
        # a key with 1-2 switches on the whole die (#51, out/fewpos_keys.json): no other position for its code to be
        # applied at, so it may be solved when its specimens cover every one of its die positions
        few = fewpos().get("|".join(map(str, k)))
        if not few or not set(few) <= {v for _b, v in inst} or not set(few) <= positions:
            return k, None, "fewer than 3 positions"       # as goal C required (review D4)
    win = model_window(k, pos[0][1])
    if win is None:
        return k, None, "no model location"
    # negatives at the positives' positions: builds where v receives nothing
    nb = len(_IX["ix"]["names"])
    neg = []
    for _b, v in pos:
        tries = 0
        while tries < 40 and len(neg) < nneg:
            b2 = rnd.randrange(nb)
            tries += 1
            if b2 not in _IX["into"][v] and b2 not in _IX["held"]:
                neg.append((b2, v))
                if len(neg) % 5 == 0:
                    break
    # companions: hops (relative to v) present in >= 30% of the positives; negatives that route one but not v
    cooc = collections.Counter()
    for b, v in pos:
        for h in _IX["ix"]["hops"][b]:
            if h[1] != v and h[0] != v:
                ph = parse(h[1]); pv = parse(v)
                if abs(ph[1] - pv[1]) <= 6 and abs(ph[2] - pv[2]) <= 6:
                    cooc[(translate(h, v, "R4_X50_Y50_N0_I0"))] += 1          # relative form
    comp_neg = []                                        # per companion: its own negatives (review D3)
    for hrel, n in cooc.most_common():
        if n < 0.3 * len(pos):
            break
        alt = []
        for b, v in pos[:10]:
            h = translate(hrel, "R4_X50_Y50_N0_I0", v)
            alt += [(b2, v) for b2 in _IX["every"].get(h, [])[:200] if b2 not in _IX["into"][v]][:5]
        if not alt:
            if n >= len(pos):
                return k, None, "a companion never seen without it"
            continue
        neg += alt
        comp_neg.append(alt)
    # background: cells set in at least 20% of the negatives (always-set cells, a companion's cells); a cell set only
    # occasionally in a negative may be this mux's own, shared with a neighbouring wire's mux and set when that one is
    # used (the measured driver codes have such cells: segmatch's "in no negative" dropped them)
    cnt = collections.Counter(c for b, v in neg for c in rel_window(b, v, win))
    bg = frozenset(c for c, n in cnt.items() if n >= 0.2 * len(neg)) if neg else frozenset()
    # and each companion's cells: set in at least half of that companion's own negatives (the review's D3: pooled with
    # the random negatives, a companion's 50 of 300 fell under the 20% threshold and its cells stayed in the code)
    for cn in comp_neg:
        cc = collections.Counter(c for b, v in cn for c in rel_window(b, v, win))
        bg |= frozenset(c for c, n in cc.items() if n >= 0.5 * len(cn))
    halves = [pos[0::2], pos[1::2]]
    codes = [frozenset.intersection(*(rel_window(b, v, win) for b, v in h)) - bg for h in halves]
    if codes[0] != codes[1]:
        return k, None, "halves disagree"
    if not codes[0]:
        return k, None, "empty code"
    if not local(codes[0]):
        return k, None, "cells not within one LAB area"
    # contradicted nowhere (review D6): the code's cells are set at every corpus use of the key, not only the sample
    # (every use: the first 400 were the oldest builds, a few template families)
    for b, v in inst:
        if not codes[0] <= rel_window(b, v, win):
            return k, None, "contradicted by a corpus use"
    lc = le_config(k, pos[0][1])
    if lc is None:
        return k, None, "source LE configuration unknown"
    code = codes[0] - lc - lut_of_v_lab(pos[0][1])
    if not code:
        return k, None, "empty code"
    if len(code) > 4:
        # a routing mux select sets 1 to 4 cells; more is LE configuration (a LUT mask) the subtraction missed: 17-cell
        # codes into local lines made innocent keys look like they lacked a cell (test A, 2026-12-11)
        return k, None, "implausible size (> 4 cells)"
    code = sorted([c // ROW, c % ROW - ROW // 2] for c in code)
    rec = {"code": code, "pos": len(pos), "positions": len(positions), "neg": len(neg)}
    if few:
        # (#51, Kepler) one or two positions with forced specimens: a neighbour hop present in every specimen can't be
        # told from the switch by specimens alone (the #44 error). Required: varied paths on both sides, and no code cell
        # owned by a hop routed in every specimen.
        why = few_checks(k, inst, code, win)
        if why:
            return k, None, why
        rec["die_positions"] = few                       # every position the key has on the die
    return k, rec, "accepted"


def few_sides(k, inst):
    """Distinct hops into u and out of v over a key's specimens (#51): (preds, succs, u is a source, v is a sink)."""
    preds, succs = set(), set()
    pv0 = parse(inst[0][1])
    src = k[0] == "LE_BUFFER"                            # u is an LE's output: no routing hop before it
    sink = k[4] == "LOCAL_INTERCONNECT"                  # v feeds LE inputs: no routing hop after it (in the index)
    for b, v in inst:
        pv = parse(v)
        u = f"{k[0]}_X{pv[1] + k[2]}_Y{pv[2] + k[3]}_N0_I{k[1]}"
        for h in _IX["ix"]["hops"][b]:
            if h[1] == u:
                preds.add(h[0])
            elif h[0] == v:
                succs.add(h[1])
    return preds, succs, src, sink


def few_checks(k, inst, code, win):
    """None when a few-position key's code passes Kepler's conditions (#51), else the reason."""
    preds, succs, src, sink = few_sides(k, inst)
    if not src and len(preds) < 2:
        return "few positions: one path into the switch"
    if not sink and len(succs) < 2:
        return "few positions: one path out of the switch"
    # owner test, the other way round, per position: hops routed in every specimen there (but the switch itself) and
    # their model cells (switchmodel after hopfix, as completeness.py's owners)
    import lutpos
    mine = {(f, r) for f, r in code}
    byv = collections.defaultdict(list)
    for b, v in inst:
        byv[v].append(b)
    for v0, bs in byv.items():
        common = None
        for b in bs:
            hs = set(_IX["ix"]["hops"][b])
            common = hs if common is None else common & hs
            if not common:
                break
        if not common:
            continue
        pv = parse(v0)
        u0 = f"{k[0]}_X{pv[1] + k[2]}_Y{pv[2] + k[3]}_N0_I{k[1]}"
        fa, la = vanchor(pv[1], pv[2], _IX["anc"])
        for h in common:
            if h == (u0, v0):
                continue
            try:
                cells = _IX["m"].bits(*h) or ()
            except Exception:                            # noqa: BLE001
                cells = ()
            if any((f - fa, i + lutpos.PLANE_START[p] - la) in mine for f, i, p in cells):
                return "few positions: a code cell belongs to a hop routed in every specimen"
    return None


def lut_of_v_lab(v):
    """Every LUT cell of v's LAB, relative to v's anchor, as codes.  A LUT mask is data, never routing configuration; the
    fuzz designs' destination LE (mask 5555) always accompanies a hop into its local line, and le_config subtracts
    only the source LE: 17-cell codes held 14 LUT cells of v's LAB (external review, PR #1, note 4)."""
    import lutpos
    pv = parse(v)
    f0, l0 = vanchor(pv[1], pv[2], _IX["anc"])
    out = set()
    for n in range(0, 32, 2):
        try:
            for f, i, p in lutpos._predict_phys(pv[1], pv[2], n):
                out.add((f - f0) * ROW + (i + lutpos.PLANE_START[p] - l0) + ROW // 2)
        except (ValueError, KeyError):
            pass
    return out


_FEWPOS = None


def fewpos() -> dict:
    """{key: [v, ...]} for class keys with 1-2 switches on the die (mapping/fewpos.py; #51). Empty when the file is
    missing or C10LP_FEWPOS=0."""
    global _FEWPOS
    if _FEWPOS is None:
        p = os.path.join(OUT, "fewpos_keys.json")
        _FEWPOS = json.load(open(p)) if os.path.exists(p) and os.environ.get("C10LP_FEWPOS") != "0" else {}
    return _FEWPOS


def _solve_many(ks):
    return [solve_key(k, _MINPOS) for k in ks]


_MINPOS = 6


def solve(jobs: int, minpos: int, keys_file=None):
    global _IX, _MINPOS
    _MINPOS = minpos
    _IX = _load()
    ks = sorted(_IX["keyed"])
    if keys_file:
        want = {tuple(json.loads(l)) for l in open(keys_file) if l.strip()}
        ks = [k for k in ks if k in want]
    if os.environ.get("C10LP_CS_LONG_ONLY") == "1":     # #59: only keys onto / off a long wire
        ks = [k for k in ks if k[0] in ("R24", "C16") or k[4] in ("R24", "C16")]
    print(f"{len(_IX['ix']['names'])} builds, {len(ks)} class keys", flush=True)
    chunks = [ks[i:i + 200] for i in range(0, len(ks), 200)]
    res, st = {}, collections.Counter()
    import multiprocessing as mp
    ctx = mp.get_context("fork")                          # workers share the index (copy on write)
    # the collector writes into every object it scans, so a forked worker gradually copied the whole index (r3-102:
    # --jobs 3 ran the 61 GB worker below 8 GB at 42,300 builds); frozen objects are never scanned
    import gc
    gc.collect()
    gc.freeze()
    with ProcessPoolExecutor(jobs, mp_context=ctx) as ex:
        for n, out in enumerate(ex.map(_solve_many, chunks)):
            for k, rec, why in out:
                st[why] += 1
                if rec:
                    res["|".join(map(str, k))] = rec
            if n % 50 == 0:
                print(f"  {n * 200}/{len(ks)} {dict(st)}", flush=True)
    dst = os.path.join(OUT, "measured_classsolve.json")
    json.dump(res, open(dst + ".tmp", "w"), separators=(",", ":"))
    os.replace(dst + ".tmp", dst)
    print(f"class keys: {dict(st)} -> {dst}")


# ---------------------------------------------------------------- validate
def validate():
    """Every solved code against the directly measured code of each switch instance that has one (measured at its
    position, or for its class): equal, or the first differences."""
    import certify
    import muxanalyse as MA
    import strictgap as SG
    sol = json.load(open(os.path.join(OUT, "measured_classsolve.json")))
    st = certify.Strict(SG.m)
    c = collections.Counter(); ex = []
    for (x, y) in sorted(SG.labs):
        import stwalk                                    # the shared walk (issue #23)
        for s_, d_ in stwalk.tile(x, y):
            u, v = SG.absn(s_, x, y), SG.absn(d_, x, y)
            if not (u and v):
                continue
            k = key_of(u, v, st.anc, MA)
            if not k or "|".join(map(str, k)) not in sol:
                continue
            s0 = st.status(u, v)
            if s0.startswith("not") or s0 == "rule":
                continue                                  # only switches with a direct measurement
            pv = parse(v)
            mine = sorted(map(list, sol["|".join(map(str, k))]["code"]))
            theirs = st.rel(SG.m.bits(u, v), (pv[1], pv[2]))
            same = mine == sorted(map(list, theirs))
            c["equal" if same else "differ"] += 1
            if not same and len(ex) < 10:
                ex.append((f"{u}->{v}", s0, mine, theirs))
    print(f"solved codes vs direct measurements (switch instances): {dict(c)}")
    for e in ex:
        print("  ", e)


def main() -> int:
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 8
    if not a or a[0] not in ("index", "solve", "validate"):
        raise SystemExit(__doc__)
    if a[0] == "index":
        index(jobs)
    elif a[0] == "solve":
        solve(jobs, int(a[a.index("--min-pos") + 1]) if "--min-pos" in a else 6,
              a[a.index("--keys") + 1] if "--keys" in a else None)
    else:
        validate()
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Decoder (goal C, R5), step 2: explain a bitstream with the strict switch set.

The candidates are exactly the switches a strict design may use: every routing pip of the strict chip database
(nextpnr/c10lp_arch_gen.py tile_pips with certify.Strict, made absolute) with its accepted code, plus the pin path
library's certifiable hops.  For a bitstream, a switch is "on" when every cell of its code is set (against the
all-zero design); per destination wire the candidate with the most cells wins (a code inside another is the same
mux's shared part), two incomparable ones are ambiguous.  Set cells are then sorted into:
  routing    explained by the chosen switches
  le         inside a LAB's LE frames (LUT masks, LE modes: a later step)
  other      periphery, memory / multiplier / clock columns, I/O row: not decoded here
  unknown    in a LAB's routing area and explained by nothing (should be empty for a certified file)
With --top TOP, the decoded switches are compared with the design's routed hops (certify.grade).

  sdecode.py build                   the candidate cache (out/strict_switches.json; ~5 min, parallel)
  sdecode.py RBF [--top TOP]
"""
from __future__ import annotations

import collections
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
# with C10LP_GOALD=1 (solved class codes accepted) a cache of its own: the flag changes what certify accepts, and the
# normal strict builds' cache must not be replaced by it (external review: the flag must reach every consumer)
CACHE = os.path.join(OUT, "strict_switches_goald.json" if os.environ.get("C10LP_GOALD") == "1" else "strict_switches.json")
# C10LP_OWN=1 (#69 Part B, cell ownership): every switch the model prices, certified or not, plus #71's candidate line-mux
# codes: a cell then counts as unknown only if nothing we know of writes it.  A cache of its own; never used for strict
OWN = os.environ.get("C10LP_OWN") == "1"
if OWN:
    CACHE = os.path.join(OUT, "own_switches_goald.json")



def _cell(f: int, b: int, p: int) -> tuple:
    """A cell normalised as asm.finish writes it (routegraph.cell_of). A checker refuses an address it can't normalise
    instead of falling back to the raw one (Kepler on #80, 2026-12-26; 0 such cells in the rule bundles and the strict
    table when added)."""
    import lutpos
    import routegraph as G
    c = G.cell_of(f, b + lutpos.PLANE_START[p])
    if c is None:
        raise SystemExit(f"cell ({f}, {b}, {p}) can't be normalised: refusing")
    return c

def _tile(xy):
    import strictgap as SG
    out = []
    try:
        import stwalk
        pips = stwalk.tile(*xy, strict=not OWN)  # the shared walk (issue #23); OWN: every priced pip
    except Exception:                                    # noqa: BLE001
        return []
    for s, d in pips:
        u, v = SG.absn(s, *xy), SG.absn(d, *xy)
        if u and v and u != v:
            b = SG.m.bits(u, v)
            if b:
                out.append((u, v, [list(c) for c in b]))
    SG.m.clear_cache()                                   # review P2: per tile, or the worker grows ~20 MB a LAB
    return out


def build() -> int:
    os.chdir(HERE)
    import strictgap as SG
    S = SG.S
    labs = sorted(SG.labs)
    import stwalk                                        # the shared walk (issue #23), filled before the workers start
    stwalk.fill(labs, True, int(os.environ.get("JOBS", "8")))
    sw = {}
    with ProcessPoolExecutor(int(os.environ.get("JOBS", "8"))) as ex:
        for lst in ex.map(_tile, labs, chunksize=8):
            for u, v, b in lst:
                sw[f"{u}->{v}"] = b
    n_lab = len(sw)
    # the pin path library's certifiable hops (the strict database offers only those paths)
    d = json.load(open(os.path.join(OUT, "iopaths.json")))
    for sec in ("input", "output"):
        for key, path in d[sec].items():
            nodes = path if sec == "input" else [key] + path
            hops = [(a, b) for a, b in zip(nodes, nodes[1:]) if S.parse(a) and S.parse(b) and a != b
                    and not a.startswith(("IOPAD", "IOIBUF"))]
            if all(not SG.st.status(a, b).startswith("not") for a, b in hops):
                for a, b in hops:
                    bb = SG.m.bits(a, b)
                    if bb:
                        sw[f"{a}->{b}"] = [list(c) for c in bb]
    if OWN:
        # #71's candidate line-mux codes (out/entry71_candidates.json, relative to the target's anchor), made absolute
        import basegen as B_
        import classsolve as CS_
        import routegraph as G_
        anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B_.labs()}
        # every solved key (C10LP_OWN_SOLVED: an accepted-keys file, e.g. r3-226's sibling-window solve) at every position
        # where Quartus is seen to use a hop of that key (docs/goal_d/existence*)
        ps = os.environ.get("C10LP_OWN_SOLVED")
        if ps:
            import glob as glob_
            import gzip as gz_
            import muxanalyse as MA_
            acc = json.load(gz_.open(ps) if ps.endswith(".gz") else open(ps))
            seen = set()
            for f_ in glob_.glob(os.path.join(HERE, "docs", "goal_d", "existence*.json*")):
                seen |= set(json.load(gz_.open(f_) if f_.endswith(".gz") else open(f_)).get("exists", []))
            nsol = 0
            for h in seen:
                if h in sw:
                    continue
                u, v = h.split("->")
                k = CS_.key_of(u, v, anc, MA_)
                ks = "|".join(map(str, k)) if k else None
                if ks not in acc:
                    continue
                pv = CS_.parse(v)
                an = CS_.vanchor(pv[1], pv[2], anc)
                if not an:
                    continue
                cells = [G_.cell_of(an[0] + fr, an[1] + rr) for fr, rr in acc[ks]["code"]]
                if all(cells):
                    sw[h] = [list(c) for c in cells]
                    nsol += 1
            print(f"  + {nsol} observed hops with a solved code ({ps})", flush=True)
        pc = os.path.join(OUT, "entry71_candidates.json")
        for v, ins in (json.load(open(pc)).items() if os.path.exists(pc) else ()):
            pv = CS_.parse(v)
            an = CS_.vanchor(pv[1], pv[2], anc)
            for u, code in ins.items():
                cells = [G_.cell_of(an[0] + fr, an[1] + rr) for fr, rr in code]
                if an and all(cells) and f"{u}->{v}" not in sw:
                    sw[f"{u}->{v}"] = [list(c) for c in cells]
    json.dump(sw, open(CACHE, "w"), separators=(",", ":"))
    import tablefp                                       # the tables and flag the cache was built from (issue #15)
    tablefp.write(CACHE)
    print(f"{len(sw)} strict switches ({n_lab} LAB pips, {len(sw) - n_lab} more from pin paths) -> {CACHE}")
    return 0


def rule_bundles(labs) -> dict:
    """The clock and LAB-control cells the assembler writes from its rule tables (flow/asm.py clock_hop,
    control_port), for every position, as pseudo-switches {(kind, position): cells} (set cells only; the cells these
    rules clear against the baseline aren't set cells)."""
    import lutpos
    import routegraph as G
    import routemap as R
    import asm
    out = {}
    ctl = json.load(open(os.path.join(OUT, "ctlmux.json")))
    osel = json.load(open(os.path.join(HERE, "data", "le_output_select.json")))
    dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
    ffc = json.load(open(os.path.join(HERE, "data", "ff_control.json")))
    for y in sorted({y for _x, y in labs}):            # row clock selects (one per clock region and row)
        low, plane = lutpos.ROW[y]
        L = low + lutpos.PLANE_START[plane]
        for xv, f in asm.Asm.ROWSEL_FRAME.items():
            out[("rowclock", xv, y)] = {G.cell_of(f, L - 57), G.cell_of(f, L - 54)}
    for x, y in labs:
        try:
            c0 = lutpos._predict_phys(x, y, 0)
        except (ValueError, KeyError):
            continue
        f0, lo, bit = lutpos.le_base(c0)
        l0 = lo + lutpos.PLANE_START[bit]
        for key, code in ctl.items():                  # a LAB line into a control slot
            if key.startswith("_") or not (isinstance(code, list) and all(isinstance(c, list) for c in code)):
                continue
            out[("ctlmux", x, y, key)] = {G.cell_of(f0 + f, l0 + r) for f, r in code}
        for port, (lab, _own) in asm.Asm.CONTROL.items():   # a control port used (LAB-wide cells)
            out[("ctlport", x, y, port)] = {G.cell_of(f0 + f, l0 + r) for (f, r), v in lab.items() if v}
        for n in range(0, 32, 2):                      # per LE (slot n = N0, N2, ...; asm.py's LE configuration)
            k = n // 2
            out[("sclr_en", x, y, n)] = {(f0 + ffc["frame_offset"], lo + ffc["sync_enable"][k], bit)}
            out[("aclr_en", x, y, n)] = {(f0 + ffc["aclr_frame_offset"], lo + ffc["aclr_enable"][k], bit)}
            out[("pair", x, y, n)] = {(f0 + ffc["frame_offset"], lo + ffc["pair_select_predicted"][k], bit)}
            try:
                c = lutpos._predict_phys(x, y, n)
            except (ValueError, KeyError):
                continue
            g0, glo, gbit = lutpos.le_base(c)
            odd = k % 2
            out[("used", x, y, n)] = {(g0 - 1, glo + (1 if odd else 0), gbit)}
            out[("feedback", x, y, n)] = {(g0 - 1, glo + (0 if odd else 1), gbit)}
            for which, fr in osel["frames"].items():   # LE output selects
                out[("osel", x, y, n, which)] = {(g0 + fr, glo + odd, gbit)}
            for bpar in (0, 1):
                out[("osel2", x, y, n, bpar)] = {(g0 + 8, glo + (odd ^ bpar), gbit)}
            for key, e in dw.items():                  # LUT-input muxes: die-wide codes (source, input, parity)
                if key.startswith("_"):
                    continue
                kind, src, inp, par = key.split("|")
                if int(par) == odd:
                    out[("lutin", x, y, n, inp, kind, src)] = {(g0 + df, glo + (col - 2 if odd else col), gbit)
                                                                for df, col in e}
        cf, rl = R._col_frame(x), R._row_index(y)       # the LAB's clock through a line / straight from the buffer
        out[("clk_line", x, y)] = {G.cell_of(cf + f, rl + l) for f, l in asm.Asm.CLK_VIA_LINE}
        out[("clk_direct", x, y)] = {G.cell_of(cf + asm.Asm.CLK_DIRECT[0], rl + asm.Asm.CLK_DIRECT[1])}
    # normalised as asm.finish does (an LE-relative byte offset can cross a plane boundary)
    norm = lambda cells: {_cell(f, b, p) for f, b, p in cells}
    return {k: frozenset(norm(v)) for k, v in out.items() if v and None not in v}


SOURCES = ("measured_class.json", "measured_class_hold.json", "measured_drv_class.json", "measured_corner_class.json",
           "measured_corner_pooled.json", "measured_sel.json", "measured_iopath.json", "hopfix.json", "iopaths.json",
           "measured_drv_here.json")   # (review T4)
# solved class codes count only with C10LP_GOALD=1 (certify.Strict): then the accepted table is a source too, so the
# cache follows the flag (review: the flag must reach every consumer)
if os.environ.get("C10LP_GOALD") == "1":
    SOURCES = SOURCES + ("measured_classsolve_accepted.json",)



def _normalised():
    """The strict table's codes normalised (_cell) and indexed by cell, from CACHE. #88: normalising all ~580,000 codes
    took ~4 s on every decode; kept in CACHE + ".norm.pkl", keyed by the content hash of CACHE and of the code that
    normalises (routegraph, lutpos, this file), so a stale copy is never used (file times aren't trusted, issue #15).
    Written atomically (parallel builds)."""
    import hashlib
    import pickle
    h = hashlib.sha256()
    for f in (CACHE, os.path.join(HERE, "lib", "routegraph.py"), os.path.join(HERE, "lib", "lutpos.py"),
              os.path.abspath(__file__)):
        h.update(open(f, "rb").read())
    key = h.hexdigest()
    pk = CACHE + ".norm.pkl"
    # (Kepler on #88: the key's code files are all _cell depends on: cell_of and PLANE_START are constants in
    # routegraph.py / lutpos.py, which read no data for them; routegraph's table, routemap_clean.json, feeds its graph
    # class, not cell_of. The payload carries its own hash, so a damaged copy that still unpickles is rebuilt.)
    try:
        d = pickle.load(open(pk, "rb"))
        if d.get("key") == key and hashlib.sha256(d["data"]).hexdigest() == d.get("sha"):
            p_ = pickle.loads(d["data"])
            return p_["sw"], collections.defaultdict(list, p_["byfirst"])
    except (OSError, EOFError, pickle.UnpicklingError, KeyError, AttributeError, TypeError):
        pass
    sw = {tuple(k.split("->")): frozenset(_cell(f, b, p) for f, b, p in v) for k, v in json.load(open(CACHE)).items()}
    byfirst = collections.defaultdict(list)              # a cell -> the switches whose code contains it
    for k, c in sw.items():
        for cell in c:
            byfirst[cell].append(k)
    byfirst = dict(byfirst)
    tmp = f"{pk}.{os.getpid()}"
    data = pickle.dumps({"sw": sw, "byfirst": byfirst}, protocol=pickle.HIGHEST_PROTOCOL)
    pickle.dump({"key": key, "sha": hashlib.sha256(data).hexdigest(), "data": data}, open(tmp, "wb"),
                protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, pk)
    return sw, collections.defaultdict(list, byfirst)


# every file rule_bundles reads, tables and code (tests/test_rule_bundles_cache.py fails if it opens one not listed here)
_RB_INPUTS = (os.path.join(OUT, "ctlmux.json"), os.path.join(HERE, "data", "le_output_select.json"),
              os.path.join(OUT, "limux_dw.json"), os.path.join(HERE, "data", "ff_control.json"),
              os.path.abspath(__file__), os.path.join(HERE, "flow", "asm.py"), os.path.join(HERE, "lib", "lutpos.py"),
              os.path.join(HERE, "lib", "routegraph.py"), os.path.join(HERE, "lib", "routemap.py"))


def _rule_bundles_cached(labs) -> dict:
    """rule_bundles(labs), cached per LAB (#88: ~1.4 s per decode, the same every run). rule_bundles is separable by LAB
    (tests/test_rule_bundles_cache.py: the cached result equals a fresh call), so each LAB's result is kept in
    out/rule_bundles_cache/<key>/, keyed by the content hash of every input in _RB_INPUTS; each pickle carries its
    payload's hash, so a damaged one is rebuilt (Kepler on #88: the decoder must not fail silently); written atomically."""
    import hashlib
    import pickle
    h = hashlib.sha256()
    for f in _RB_INPUTS:
        h.update(open(f, "rb").read())
    d = os.path.join(OUT, "rule_bundles_cache", h.hexdigest()[:24])
    os.makedirs(d, exist_ok=True)
    out = {}
    for x, y in sorted(set(labs)):
        p = os.path.join(d, f"X{x}_Y{y}.pkl")
        try:
            e = pickle.load(open(p, "rb"))
            if hashlib.sha256(e["data"]).hexdigest() == e["sha"]:
                out.update(pickle.loads(e["data"]))
                continue
        except (OSError, EOFError, pickle.UnpicklingError, KeyError, TypeError):
            pass
        rb = rule_bundles([(x, y)])
        data = pickle.dumps(rb, protocol=pickle.HIGHEST_PROTOCOL)
        tmp = f"{p}.{os.getpid()}"
        pickle.dump({"sha": hashlib.sha256(data).hexdigest(), "data": data}, open(tmp, "wb"), protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, p)
        out.update(rb)
    return out


class Decoder:
    def __init__(self):
        import basegen as B
        # the cache must be newer than the tables it was built from (a code released after it went missing: pins,
        # 2026-12-04)
        newer = [f for f in SOURCES if os.path.exists(os.path.join(OUT, f))
                 and os.path.getmtime(os.path.join(OUT, f)) > os.path.getmtime(CACHE)]
        if newer:
            raise SystemExit(f"out/strict_switches.json is older than {', '.join(newer)}: run sdecode.py build first")
        import tablefp                                   # content, not file times (a clone doesn't keep them): issue #15
        tablefp.require(CACHE, ("C10LP_GOALD=1 " if tablefp.goald() else "") + "python3 flow/sdecode.py build")
        # codes normalised as asm.finish writes them (a cell in byte 0 / 1 of a frame wraps to the top of the frame,
        # one plane up: (173, 1, 4) is written as (173, 252, 5); un-normalised, such switches never matched)
        import lutpos
        import routegraph as G
        self.sw, self.byfirst = _normalised()
        import m9kdecode
        self.m9k = m9kdecode.enabled()                   # #106, on by default: ROMs in M9K blocks
        if self.m9k:
            for k, c in m9kdecode.entry_switches().items():
                self.sw[k] = c = frozenset(_cell(*x) for x in c)
                for cell in c:
                    self.byfirst[cell].append(k)
        self.zero = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
        self.anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
        self.lutcells = set()

    def add_labs(self, labs) -> None:
        """Rule bundles and LUT cells for these LABs only (all 963 at once took several GB per process: three
        parallel decodes ran the machine out of memory, 2026-12-04)."""
        import lutpos
        import routegraph as G
        for k, c in _rule_bundles_cached(labs).items():          # rule bundles: their own "destination" each, except a LUT
            dst = ("rule",) + (k[:5] if k[0] == "lutin" else          # input (one source per input), a control
                               k[:3] + (k[3].split("|")[1],) if k[0] == "ctlmux" else k)   # slot (one line)
            if (k, dst) not in self.sw:
                self.sw[(k, dst)] = c
                for cell in c:
                    self.byfirst[cell].append((k, dst))
        for (x, y) in labs:                              # every LUT's 16 cells (the mask: data, not configuration)
            for n in range(0, 32, 2):
                try:
                    # normalised as asm.finish writes them (a LUT cell at byte 253 of a plane is byte 1 of the plane
                    # above: LE X19 Y22 N24's mask read as 6 unknown cells, 2026-12-26)
                    self.lutcells |= {_cell(f, b, p_)
                                      for f, b, p_ in lutpos._predict_phys(x, y, n)}
                except (ValueError, KeyError):
                    pass

    def cells(self, rbf: bytes) -> set:
        out = set()
        for o in range(32, min(len(rbf), len(self.zero))):
            d = rbf[o] & ~self.zero[o]
            if d:
                f, i = divmod(o - 32, 255)
                if i >= 253:                             # the frame's CRC-16 (bytes 253-254), not configuration
                    continue
                for p in range(8):
                    if d >> p & 1:
                        out.add((f, i, p))
        return out

    def zone(self, c):
        """'le' / 'routing' / 'other' for a cell: by the nearest LAB anchor's frames and rows."""
        import lutpos
        f, i, p = c
        row = i + lutpos.PLANE_START[p]
        best = None
        for (x, y), (f0, l0) in self.anc.items():
            if -22 <= f - f0 <= 26 and -69 < row - l0 <= 3:
                best = (f - f0)
                if -12 <= best <= 11:
                    return "le"
        return "routing" if best is not None else "other"

    def decode(self, rbf: bytes) -> dict:
        import lutpos
        s = self.cells(rbf)
        # the LABs with any set cell in their area (and their neighbours: drivers and turns reach across)
        rows = {(f, i + lutpos.PLANE_START[p]) for f, i, p in s}
        used = {xy for xy, (f0, l0) in self.anc.items()
                if any(f0 - 22 <= f <= f0 + 26 and l0 - 90 <= r <= l0 + 3 for f, r in rows)}
        self.add_labs({(x + dx, y + dy) for x, y in used for dx in (-1, 0, 1) for dy in (-1, 0, 1)} & set(self.anc))
        cand = {k for c in s for k in self.byfirst.get(c, ()) if self.sw[k] <= s}
        bydst = collections.defaultdict(list)
        for u, v in cand:
            bydst[v].append(((u, v), self.sw[(u, v)]))
        chosen, amb = {}, {}
        for v, cs in bydst.items():
            top = [c for c in cs if not any(c[1] < d[1] for d in cs)]
            if len({c[1] for c in top}) == 1:
                chosen[top[0][0]] = top[0][1]
            else:
                amb[v] = sorted(k for k, _c in top)
        explained = frozenset().union(*chosen.values()) if chosen else frozenset()
        # D5's block-input mux (out/d5mux.json, a fixed bundle): exactly the select cells of the line the decoded output
        # path enters D5's I/O block on
        d5 = json.load(open(os.path.join(OUT, "d5mux.json")))
        lines = {k[1].rsplit("_I", 1)[1] for k in chosen if isinstance(k[1], str) and k[1].startswith("LOCAL_INTERCONNECT_X6_Y0_")}
        d5sel = {tuple(c) for ln in lines for c in d5["select"].get(ln, [])}
        cat = collections.Counter()
        unknown = []
        rom = {"blocks": {}, "set": (), "clear": (), "problems": []}
        if self.m9k:
            import m9kdecode
            rom = m9kdecode.decode(rbf, explained, {k[1:] for (k, _d) in chosen if isinstance(k, tuple) and k[0] == "rowclock"})
            unknown += [("M9K", t) for t in rom["problems"]]
        for c in s:
            if c in explained:
                cat["routing"] += 1
                continue
            if c in rom["set"]:
                cat["M9K block"] += 1
                continue
            if c in self.lutcells:
                cat["lut mask"] += 1
                continue
            z = self.zone(c)
            if z in ("routing", "le"):
                unknown.append(c)
                cat["unknown (" + z + " area)"] += 1
            elif c[0] == 0 or 1 <= c[0] <= 36 or c in self.clock_set() or c in d5sel:
                # frame 0: header and checksums (recomputed by the gate); frames 1-36: the periphery (compared with the
                # reference below); the global clock tree's set cells (the fixed bundle)
                cat[z] += 1
            else:
                unknown.append(c)                        # review T4: "other" cells were never flagged
                cat["unknown (other area)"] += 1
        # cells the baseline sets and the file doesn't (review T4: a wrongly cleared bit was invisible): each must be one
        # the decoded configuration clears, as flow/asm.py does: the empty design's own D5 driver (zero_own_bits.json),
        # the global clock tree's zero cells (the fixed bundle), a decoded control port's zero cells, a decoded row
        # clock's cleared select and the spine cell, the other alternative of a decoded second-path select
        clr_exp = self.expected_clears(chosen)
        for c in self.cleared(rbf):
            if c not in clr_exp and c not in rom["clear"]:
                unknown.append(c)
                cat["unknown (cleared)"] += 1
            else:
                cat["cleared (explained)"] += 1
        # and the converse (review, T4 follow-up): everything the decoded configuration needs must be there, not only
        # every difference explained: a bit that should have changed and didn't equals the baseline and shows up in no diff
        for c in self.required_missing(rbf, chosen, lines, d5):
            unknown.append(c)
            cat["required cell not as written"] += 1
        # the periphery (I/O configuration, frames 1-36): the baseline's with exactly the strict builds' bytes
        bad = self.periphery_diff(rbf)
        if bad:
            cat["periphery bytes not as the reference"] = len(bad)
            unknown += [("periphery", o) for o in bad[:20]]
        return {"switches": chosen, "ambiguous": amb, "cells": cat, "unknown": sorted(unknown, key=str), "m9k": rom["blocks"]}

    def clock_set(self) -> set:
        if not hasattr(self, "_ck1"):
            self._ck1 = {(f, p_, b_) for f, p_, b_, v in
                         json.load(open(os.path.join(OUT, "clockmodel_blink24p_from_blink24q_global.json"))) if v}
        return self._ck1

    def cleared(self, rbf: bytes) -> set:
        out = set()
        for o in range(32 + 37 * 255, min(len(rbf), len(self.zero))):
            d = self.zero[o] & ~rbf[o] & 0xff
            if d:
                f, i = divmod(o - 32, 255)
                if i >= 253:
                    continue
                for p in range(8):
                    if d >> p & 1:
                        out.add((f, i, p))
        return out

    def expected_clears(self, chosen) -> set:
        import lutpos
        import routegraph as G
        import asm
        out = {tuple(c) for c in json.load(open(os.path.join(OUT, "zero_own_bits.json")))}
        for f, p_, b_, v in json.load(open(os.path.join(OUT, "clockmodel_blink24p_from_blink24q_global.json"))):
            if not v:
                out.add((f, p_, b_))
        keys = [k for (k, _d) in chosen if isinstance(k, tuple)]
        clock = False
        for k in keys:
            if k[0] == "ctlport":
                _x, x, y, port = k
                c0 = lutpos._predict_phys(x, y, 0)
                f0, lo, bit = lutpos.le_base(c0)
                l0 = lo + lutpos.PLANE_START[bit]
                out |= {G.cell_of(f0 + f, l0 + r) for (f, r), val in asm.Asm.CONTROL[port][0].items() if not val}
            elif k[0] == "rowclock":
                clock = True
                _r, xv, y = k
                low, plane = lutpos.ROW[y]
                out.add(G.cell_of(asm.Asm.ROWSEL_FRAME[xv], low + lutpos.PLANE_START[plane] - 63))
            elif k[0] == "osel2":
                _o, x, y, n, bpar = k
                c = lutpos._predict_phys(x, y, n)
                g0, glo, gbit = lutpos.le_base(c)
                raw = (g0 + 8, glo + (((n // 2) % 2) ^ (1 - bpar)), gbit)      # normalised as asm.finish writes it
                out.add(_cell(*raw))
        if clock:                                        # the spine segment's cell (asm.clock_hop), both halves
            out |= {(487, 54, 5), (1592, 54, 5), (487, 27, 1), (1592, 27, 1)}
        return {c for c in out if c}

    def required_missing(self, rbf: bytes, chosen, lines, d5) -> list:
        """Cells the decoded configuration requires at a value (flow/asm.py writes them so) that the file doesn't have:
        the empty design's own D5 driver cleared (zero_own_bits.json: else two drivers on D5), the global clock tree's
        34 cells at their recorded values, D5's block-mux select of the decoded line set and its other cells clear, a
        decoded control port's cells at their values, a decoded row clock's cleared select and its spine cell, the other
        alternative of a decoded second-path select."""
        import lutpos
        import routegraph as G
        import asm
        bit = lambda c: rbf[32 + c[0] * 255 + c[1]] >> c[2] & 1
        want = {}
        # the empty design's own D5 driver cleared, except cells the decoded configuration itself sets (asm.finish clears
        # zero_own minus the design's set cells: issue #43, rd84073 placed a LUT in LE0 of X10Y10, the driver's LE, and its
        # decoded LUT-input selects set two of these cells)
        # (Kepler on #43: not any chosen element, or a leftover driver decoded as elements would waive its own check; only
        # the LUT-input selects of decoded LEs, which is what rd84073's two cells were)
        mine = frozenset().union(*(c_ for (k_, _d), c_ in chosen.items() if isinstance(k_, tuple) and k_ and k_[0] == "lutin"))
        for c in json.load(open(os.path.join(OUT, "zero_own_bits.json"))):
            if tuple(c) not in mine:
                want[tuple(c)] = 0
        for f, p_, b_, v in json.load(open(os.path.join(OUT, "clockmodel_blink24p_from_blink24q_global.json"))):
            want[(f, p_, b_)] = 1 if v else 0
        mux = {tuple(c) for c in d5["cells"]}
        for ln in lines:
            sel = {tuple(c) for c in d5["select"].get(ln, [])}
            for c in mux:
                want[c] = 1 if c in sel else 0
        keys = {k for (k, _d) in chosen if isinstance(k, tuple)}
        for k in keys:
            if k[0] == "ctlport":
                _x, x, y, port = k
                f0, lo, bt = lutpos.le_base(lutpos._predict_phys(x, y, 0))
                l0 = lo + lutpos.PLANE_START[bt]
                for (f, r), val in asm.Asm.CONTROL[port][0].items():
                    c = G.cell_of(f0 + f, l0 + r)
                    if c:
                        want[c] = val
            elif k[0] == "rowclock":
                _r, xv, y = k
                low, plane = lutpos.ROW[y]
                c = G.cell_of(asm.Asm.ROWSEL_FRAME[xv], low + lutpos.PLANE_START[plane] - 63)
                if c:
                    want[c] = 0
                want[((487 if xv <= 20 else 1592), 54, 5) if y < 15 else ((487 if xv <= 20 else 1592), 27, 1)] = 0
            elif k[0] == "osel2" and ("osel2",) + tuple(k[1:4]) + (1 - k[4],) not in keys:
                # the other alternative must be clear unless it is decoded too (an LE driving both its buffers)
                _o, x, y, n, bpar = k
                g0, glo, gbit = lutpos.le_base(lutpos._predict_phys(x, y, n))
                # normalised as asm.finish writes it (a plane-boundary LE's select at raw byte 253 is byte 2 of the
                # plane below: an LE in goal-D cnt_en read as "required cell not as written", 2026-12-26)
                raw = (g0 + 8, glo + (((n // 2) % 2) ^ (1 - bpar)), gbit)
                want[_cell(*raw)] = 0
        return sorted((("required", c, v) for c, v in want.items() if bit(c) != v), key=str)

    def periphery_diff(self, rbf: bytes) -> list:
        ref = {int(o): v for o, v in json.load(open(os.path.join(HERE, "data", "strict_periphery.json")))["bytes"].items()}
        return [o for o in range(32 + 255, 32 + 37 * 255) if rbf[o] != ref.get(o, self.zero[o])]


def main() -> int:
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "build":
        return build()
    os.chdir(HERE)
    d = Decoder()
    data = open(a[0], "rb").read()
    r = d.decode(data)
    if "--save" in a:
        # for snetlist.py (issue #23: a strict build decoded the file twice): the result with the file's hash
        import hashlib
        import pickle
        pickle.dump({"sha256": hashlib.sha256(data).hexdigest(), "result": r}, open(a[a.index("--save") + 1], "wb"))
    print(f"{len(r['switches'])} switches decoded, {len(r['ambiguous'])} ambiguous destinations; cells: {dict(r['cells'])}"
          + "".join(f"; M9K {s}: a RAM, {sum(p is not None for p in b['pins'].values())} input pins, {len(b['new ports'])} by a port code not yet used "
                    "in an identical design (in development, #106)" + ("; A TRIAL (C10LP_RAM_TRIAL=1): "
                    "not loadable without a same-run Quartus comparison" if b["trial"] else "") if b.get("kind") == "ram" else
                    f"; M9K {s}: {sum(x is not None for x in b['address'].values())} address pins connected, "
                    f"{len(b['new ports'])} by a port code not yet used in an identical design" for s, b in r["m9k"].items()))
    if r["unknown"]:
        print("  unknown cells (routing area, explained by nothing):", r["unknown"][:12])
    if "--top" in a:
        import certify
        import switchmodel as S
        g = certify.grade(a[a.index("--top") + 1], S.Model())
        routed = {h for h in g["hops"] if h in d.sw}
        dec = set(r["switches"])
        print(f"  routed hops with a strict switch: {len(routed)}; decoded: {len(dec)}; both: {len(routed & dec)}")
        for h in sorted(routed - dec)[:6]:
            print("    routed, not decoded:", h, "| ambiguous" if h[1] in r["ambiguous"] else "")
        for h in sorted(dec - routed)[:6]:
            print("    decoded, not routed:", h)
    # a certified file must decode completely (review T3: this returned 0 with unknown cells or ambiguous destinations)
    if r.get("unknown") or r.get("ambiguous"):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

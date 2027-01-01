#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""nextpnr Himbächel chip database for the 10CL016, from c10lp's validated models only.

Tiles: one LAB tile type per position class (X mod 8 for LAB-line selects, (X+Y) mod 4 for drivers), 32 types;
NULL tiles elsewhere.  A LAB holds 16 LEs, each a LUT4 bel and a DFF bel (z = 2n, 2n+1).  Tile wires:
  LE<n>_IN<i>   physical LUT input i (0..3, lutpos order)   LE<n>_F, LE<n>_Q, LE<n>_D   LUT out, register out / in
  LE<n>_L<j>    the LUT bel's logical input j; pseudo-pips IN<i> -> L<j> let the router choose the permutation
  BUF<b>        LE output buffer b (LE n owns 2n, 2n+1)    LL<n>   local line of LE n    LINE<k>   LAB line 0..37
  NBW<b>/NBE<b> buffer b of the LAB to the west / east (neighbour links)
  R4_<w>_<k>    the R4 wire of index w that starts k columns west of this tile (k < 0: east)
  C4_<w>_<a>_<r>  the C4 wire of index w starting a columns west and r rows from this tile (y here = start row)
  GCLK, CLK     the global clock and the LAB clock (dedicated: routed outside nextpnr)
I/O tiles: the clock driver (X0Y0), IBUF bels for D1..D4 and an OBUF for D5 at their pad tiles, reached over the pin
path library (out/iopaths.json, complete corpus paths whose every hop is priced), hop by hop on PW_<node> wires.
Pips are the hops switchmodel.Model prices at a representative LAB of the class, die-wide LUT-input codes
(limux_dw.json), and the LE-internal connections.  Hops without a model aren't in the database, so nextpnr can only
produce routes our assembler can write.

  c10lp_arch_gen.py NEXTPNR_DIR OUT.bba
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import lutpos  # noqa: E402
import m9ksites  # noqa: E402
import router  # noqa: E402
import routemap as R  # noqa: E402
import switchmodel as S  # noqa: E402
import tablefp  # noqa: E402

OUT = os.path.join(HERE, "out")
X, Y = 42, 30
N_LE, N_LINE, N_BUF = 16, 38, 32
# R4 wire indices by direction and the column offsets k (tile - start) where a wire has a tile wire:
# left-going 17..33 (start at driver - 3; taps -1..2; continuation pips at k = 0/-1 of the old wire, 3 of the new);
# right-going 0..16 (start at driver + 1; taps 0..4)
R4_LEFT = range(17, 34)
R4_RIGHT = range(0, 17)
K_LEFT = range(-1, 4)
K_RIGHT = range(-1, 5)
# C4 wires (column wires, 4 rows): C4_<w>_<a>_<r> is the wire of index w starting a columns west (0, 1) and r rows away
# (r = tile row - start row): taps r 0..3 into the LABs of columns cx and cx + 1, drivers at r = -1 and 4 (c4sel.py,
# c4drv.py)
C4_IDX = range(0, 24)
C4_A = (0, 1)
C4_R = range(-1, 5)
# M9 long wires (C10LP_LONG, default on): R24_<w>_<k> (k = tile - start column, 0..24) and C16_<w>_<a>_<r> (a = 0, 1
# columns from the start, r = tile row - start row, -1..16); only the hops longwire.py learnt (per key, in the tile at
# the target wire's start) become pips
LONG_ON = os.environ.get("C10LP_LONG", "1") == "1"
_lw = json.load(open(os.path.join(OUT, "longwire.json"))) if LONG_ON and os.path.exists(os.path.join(OUT, "longwire.json")) else {}
# #59 step 4 (opt-in, C10LP_GOALD=1 C10LP_GOALD_LONG=1): routed long-wire hops with an accepted, far-end-checked class
# code (mapping/longcert.py); in a strict database where certify passes them
_lc = {}
if os.environ.get("C10LP_GOALD") == "1" and os.environ.get("C10LP_GOALD_LONG", "1") == "1":
    _lcp = os.path.join(OUT, "longcodes_goald.json")
    _lc = {k: e for k, e in json.load(open(_lcp)).items() if not k.startswith("_")} if os.path.exists(_lcp) else {}
_LC_BY_V = {}
for _h in _lc:
    _mm = re.match(r"(\w+?)_X(\d+)_Y(\d+)_N\d+_I(\d+)->(\w+?)_X(\d+)_Y(\d+)_N\d+_I(\d+)$", _h)
    if _mm:
        _LC_BY_V.setdefault((int(_mm[6]), int(_mm[7])), []).append(
            (_mm[1], int(_mm[4]), int(_mm[2]), int(_mm[3]), _mm[5], int(_mm[8])))
_LC_IDX = {t: {i for e in _LC_BY_V.values() for a, ai, _x, _y, b, bi in e for tt, i in ((a, ai), (b, bi)) if tt == t}
           for t in ("R24", "C16")}
# #74 edge C4 entry (C10LP_ENTRY74, on by default in goal D since 2026-12-31; strict walk and strict databases only): C4 wires at the die's edges
# and at the hole are cut short and numbered differently (row 0: 48 indices instead of 24, driven from rows 2 to 4; row 1:
# 54; rows 15 and 20: 36; rows 26 to 28: 12).  The class-level enumeration below doesn't fit them, so exactly the entry's
# switches are added, each in one LAB tile that both its wires pass, and nodes for its wires only
_E74 = []
if os.environ.get("C10LP_GOALD") == "1" and (os.environ.get("C10LP_ENTRY74") or "1") == "1":
    for _h in json.load(open(os.path.join(OUT, "entry74_codes.json"))):
        if not _h.startswith("_"):
            _E74.append(tuple(_h.split("->")))


def edge_wires() -> set:
    """(start column, start row, index) of the C4 wires the entry has a switch for and the mid-die rule lacks."""
    w = {(int(m[1]), int(m[2]), int(m[3])) for h in _E74 for m in [re.match(r"C4_X(\d+)_Y(\d+)_N0_I(\d+)$", n) for n in h] if m}
    return {(x, y, i) for x, y, i in w if not 2 <= y <= 25 or i not in C4_IDX}


def edge_tiles(labs) -> dict:
    """{LAB: [(u, v, u's tile wire, v's tile wire)]}: each entry switch in the first LAB tile that both wires pass (a
    local line only in its own LAB, a buffer only in the LAB it belongs to); a switch with no such tile is reported."""
    def at(n):
        t, x, y, i = re.match(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$", n).groups()
        x, y, i = int(x), int(y), int(i)
        if t == "LOCAL_INTERCONNECT":
            return {(x, y): f"LINE{i}"}
        if t == "LE_BUFFER":
            return {(x, y): f"BUF{i}"}
        if t == "R4":
            return {(x + k, y): f"R4_{i}_{k}" for k in (K_LEFT if i in R4_LEFT else K_RIGHT)} if i < 34 else {}
        if t == "C4":
            return {(x + a, y + r): f"C4_{i}_{a}_{r}" for a in C4_A for r in C4_R}
        return {}
    out, lost = collections.defaultdict(list), collections.Counter()
    for u, v in _E74:
        a, b = at(u), at(v)
        both = sorted(set(a) & set(b) & set(labs))
        if both:
            out[both[0]].append((u, v, a[both[0]], b[both[0]]))
        else:
            lost[u.split("_X")[0] + (" with an edge index" if not a else " with no common LAB")] += 1
    if lost:
        print(f"  edge C4 entry: switches with no LAB tile on both wires, left out: {dict(lost)}", flush=True)
    return out


_EDGE = None
R24_IDX = sorted({int(k.split("|")[i]) for k in _lw for i, t in ((1, 0), (3, 2)) if k.split("|")[t] == "R24"} | _LC_IDX["R24"])
C16_IDX = sorted({int(k.split("|")[i]) for k in _lw for i, t in ((1, 0), (3, 2)) if k.split("|")[t] == "C16"} | _LC_IDX["C16"])
R24_K = range(0, 25)
C16_A = (0, 1)
C16_R = range(-1, 17)
_ctl = json.load(open(os.path.join(OUT, "ctlmux.json")))
# LAB lines with a 1-2-cell code into each control slot: 2 = clock enable (ENA), 0 = async clear (ACLR)
CTL_LINES = {s: sorted(int(k.split("|")[0]) for k, v in _ctl.items() if not k.startswith("_") and k.endswith(f"|{s}")
                       and 1 <= len(v) <= 2 and k not in _ctl["_mirrored"]) for s in (0, 2)}   # observed pairs only
IN_PINS = ("N3", "P3", "R3", "T3")       # the Vidor's D1..D4 (xdev.VIDOR_PINS A..D); D5 = PIN_T2 is the output
PAD_TILE = {"N3": (1, 0), "P3": (3, 0), "R3": (3, 0), "T3": (3, 0)}   # IOPAD positions (timing-report routes)
D5_TILE = (6, 0)                         # D5's I/O block (BLOCK_INPUT_MUX_X6_Y0)


def lab_at(x: int, y: int) -> bool:
    try:
        lutpos._predict_phys(x, y, 0)
        return True
    except (ValueError, KeyError):
        return False


STRICT = os.environ.get("C10LP_STRICT") == "1"
# F1 (#98), in development: carry chains (C10LP_CARRY=1): per LE a carry-in / carry-out on its LUT4 bel, and the
# dedicated links between LEs observed in Quartus-accepted pinned chain builds (out/carry_links.json, the evidence
# list); inside a LAB only for now (strict mode's chains stay within LE0-LE12)
CARRY = os.environ.get("C10LP_CARRY", "1") != "0"


def cross_lab_link() -> bool:
    """F1: the chain continues from LE15 of a LAB into LE0 of the LAB below, if builds show it (carry_links.json)."""
    return bool(json.load(open(os.path.join(OUT, "carry_links.json")))["links"].get("N30->N0|LAB dy=-1"))


def carry_links() -> list:
    """(from LE, to LE) inside a LAB, from the evidence list: an LE pair is a link only if builds show it."""
    ev = json.load(open(os.path.join(OUT, "carry_links.json")))["links"]
    out = []
    for k, builds in ev.items():
        pair, kind = k.split("|")
        if kind != "in LAB" or not builds:
            continue
        a, b = (int(x[1:]) // 2 for x in pair.split("->"))
        out.append((a, b))
    return sorted(out)
# C10LP_PREFER=FILE (a JSON list of "u->v"): validation databases price these switches at a quarter (issue #5)
PREFER = set(json.load(open(os.environ["C10LP_PREFER"]))) if os.environ.get("C10LP_PREFER") else set()          # goal C: only proven-rule or measured routing pips


def klass(x: int, y: int):
    return x % 8, (x + y) % 4


def c4_wires():
    return [(w, a, r) for w in C4_IDX for a in C4_A for r in C4_R]


def r4_wires():
    return [(w, k) for w in R4_LEFT for k in K_LEFT] + [(w, k) for w in R4_RIGHT for k in K_RIGHT]


def representative(labs):
    """A LAB per class, with LAB neighbours on both sides and away from the die edge if possible."""
    rep = {}
    for x, y in sorted(labs, key=lambda p: (abs(p[0] - 20) + abs(p[1] - 14))):
        c = klass(x, y)
        if c not in rep and (x - 1, y) in labs and (x + 1, y) in labs:
            rep[c] = (x, y)
    for x, y in labs:
        rep.setdefault(klass(x, y), (x, y))
    return rep


def tile_pips(m, dw, seen_nb, x, y, st=None):
    """(src tile wire, dst tile wire) pips of the LAB tile at (x, y), from the models.  st (strict mode, goal C): a
    certify.Strict; a routing pip is kept only if its absolute hop is a proven rule or measured (class tables)."""
    nm = lambda t, i, xx=x: f"{t}_X{xx}_Y{y}_N0_I{i}"
    keep = (lambda u, v: True) if st is None else (lambda u, v: not st.status(u, v).startswith("not"))
    pips = []
    # LE-internal: LUT -> register, LUT / register -> buffers and local line, own register feedback on input 0
    for n in range(N_LE):
        pips += [(f"LE{n}_F", f"LE{n}_D"), (f"LE{n}_Q", f"LE{n}_IN0")]
    if CARRY:
        pips += [(f"LE{a}_COUT", f"LE{b}_CIN") for a, b in carry_links()]
        # the chain into this LAB from the one above (N30 -> N0, dy = -1: out/carry_links.json), over CARRY_DN
        if cross_lab_link():
            pips.append(("CARRY_DN", "LE0_CIN"))
    for n in range(N_LE):
        # LUT permutation: any physical input can carry any logical LUT input (the assembler permutes the mask)
        pips += [(f"LE{n}_IN{i}", f"LE{n}_L{j}") for i in range(4) for j in range(4)]
        for o in ("F", "Q"):
            pips += [(f"LE{n}_{o}", f"BUF{2 * n}"), (f"LE{n}_{o}", f"BUF{2 * n + 1}"), (f"LE{n}_{o}", f"LL{n}")]
    # LUT-input muxes: die-wide codes per (source, input, LE parity)
    for n in range(N_LE):
        par = n % 2
        for i in range(4):
            pips += [(f"LINE{k}", f"LE{n}_IN{i}") for k in range(N_LINE) if f"LI|{k}|{i}|{par}" in dw]
            # not an LE's own local line into its own LUT: its register's feedback has the hard-wired input 0 (the
            # assembler assumes that path), and its LUT output fed back would be a combinational loop
            pips += [(f"LL{k}", f"LE{n}_IN{i}") for k in range(N_LE) if f"LL|{k}|{i}|{par}" in dw and k != n]
            # F1 (#98): an arithmetic LE's register feeding its own a / b, as Quartus routes counters (its own local
            # line into DATAA / DATAB / DATAD; input 0 is the carry). The uarch allows these only for arithmetic LEs.
            if CARRY and i and f"LL|{n}|{i}|{par}" in dw:
                pips.append((f"LL{n}", f"LE{n}_IN{i}"))
    # local feedback and neighbour links onto this LAB's lines
    for b in range(N_BUF):
        for k in range(N_LINE):
            if m.bits(nm("LE_BUFFER", b), nm("LOCAL_INTERCONNECT", k)) is not None and keep(
                    nm("LE_BUFFER", b), nm("LOCAL_INTERCONNECT", k)):
                pips.append((f"BUF{b}", f"LINE{k}"))
            # NBW<b>: buffer b of the LAB to the west (link dx = +1); NBE<b>: of the LAB to the east (dx = -1)
            for wname, sx, d in (("NBW", x - 1, 1), ("NBE", x + 1, -1)):
                if (b, d, k) in seen_nb and m.bits(nm("LE_BUFFER", b, sx), nm("LOCAL_INTERCONNECT", k)) is not None \
                        and keep(nm("LE_BUFFER", b, sx), nm("LOCAL_INTERCONNECT", k)):
                    pips.append((f"{wname}{b}", f"LINE{k}"))
    # R4 drivers from this LAB's buffers
    for b in range(N_BUF):
        for v, _bits in m.fanout(nm("LE_BUFFER", b)):
            pv = S.parse(v)
            if pv[0] == "R4" and pv[2] == y:
                k = x - pv[1]
                if ((pv[3] in R4_LEFT and k in K_LEFT) or (pv[3] in R4_RIGHT and k in K_RIGHT)) and keep(nm("LE_BUFFER", b), v):
                    pips.append((f"BUF{b}", f"R4_{pv[3]}_{k}"))
    # R4 -> R4 continuations whose switch sits in this LAB, and R4 taps onto this LAB's lines
    import r4r4model as RR
    for w, k in r4_wires():
        u = f"R4_X{x - k}_Y{y}_N0_I{w}"
        for v, _bits in m.fanout(u):
            pv = S.parse(v)
            if pv[0] == "R4":
                if RR.drive_lab(x - k, pv[1]) != x:
                    continue
                k2 = x - pv[1]
                if ((pv[3] in R4_LEFT and k2 in K_LEFT) or (pv[3] in R4_RIGHT and k2 in K_RIGHT)) and keep(u, v):
                    pips.append((f"R4_{w}_{k}", f"R4_{pv[3]}_{k2}"))
            elif pv[0] == "LOCAL_INTERCONNECT" and (pv[1], pv[2]) == (x, y) and keep(u, v):
                pips.append((f"R4_{w}_{k}", f"LINE{pv[3]}"))
    # C4: drivers from this LAB's buffers, taps onto this LAB's lines
    for w, a, r in c4_wires():
        c4 = f"C4_X{x - a}_Y{y - r}_N0_I{w}"
        if r in (-1, 4):
            for b in range(N_BUF):
                if m.bits(nm("LE_BUFFER", b), c4) is not None and keep(nm("LE_BUFFER", b), c4):
                    pips.append((f"BUF{b}", f"C4_{w}_{a}_{r}"))
        if 0 <= r <= 3:
            for k in range(N_LINE):
                if m.bits(c4, nm("LOCAL_INTERCONNECT", k)) is not None and keep(c4, nm("LOCAL_INTERCONNECT", k)):
                    pips.append((f"C4_{w}_{a}_{r}", f"LINE{k}"))
    # corner turns (mapping/corner.py), in the target wire's driver LAB: R4 -> a C4 driven from this LAB (r = -1 / 4),
    # and a C4 passing this LAB (r = 0..3) -> an R4 driven from this column (right-going k = -1, left-going k = 3)
    for w, k in r4_wires():
        r4 = f"R4_X{x - k}_Y{y}_N0_I{w}"
        for w2, a, r in c4_wires():
            if r in (-1, 4) and m.bits(r4, f"C4_X{x - a}_Y{y - r}_N0_I{w2}") is not None and keep(
                    r4, f"C4_X{x - a}_Y{y - r}_N0_I{w2}"):
                pips.append((f"R4_{w}_{k}", f"C4_{w2}_{a}_{r}"))
    for w2, a, r in c4_wires():
        # C4 -> R4 turns: 7 of the 10 corrections in the M6 measurement's first-build failures (legality varies by
        # position beyond the learned key); C10LP_NO_C4R4=1 leaves them out of the database (experiment)
        if 0 <= r <= 3 and os.environ.get("C10LP_NO_C4R4") != "1":
            c4 = f"C4_X{x - a}_Y{y - r}_N0_I{w2}"
            for w, k in r4_wires():
                if k == (-1 if w in R4_RIGHT else 3) and m.bits(c4, f"R4_X{x - k}_Y{y}_N0_I{w}") is not None \
                        and keep(c4, f"R4_X{x - k}_Y{y}_N0_I{w}"):
                    pips.append((f"C4_{w2}_{a}_{r}", f"R4_{w}_{k}"))
    # C4 -> C4 continuations (corner.py "C4>C4"): a C4 passing this LAB (r = 0..3) -> a C4 driven from it (r = -1 / 4)
    for w1, a1, r1 in c4_wires():
        if 0 <= r1 <= 3:
            c4a = f"C4_X{x - a1}_Y{y - r1}_N0_I{w1}"
            for w2, a2, r2 in c4_wires():
                if r2 in (-1, 4) and m.bits(c4a, f"C4_X{x - a2}_Y{y - r2}_N0_I{w2}") is not None and keep(
                        c4a, f"C4_X{x - a2}_Y{y - r2}_N0_I{w2}"):
                    pips.append((f"C4_{w1}_{a1}_{r1}", f"C4_{w2}_{a2}_{r2}"))
    # M9: hops onto / off the long wires (longwire.json), in the tile at the target wire's start: the source's tile
    # wire here, the target's at offset 0
    def tw(t, i, sx, sy):
        if t == "R4":
            k = x - sx
            ok = (i in R4_LEFT and k in K_LEFT) or (i in R4_RIGHT and k in K_RIGHT)
            return f"R4_{i}_{k}" if ok and sy == y else None
        if t == "C4":
            a, r = x - sx, y - sy
            return f"C4_{i}_{a}_{r}" if a in C4_A and r in C4_R and i in C4_IDX else None
        if t == "R24":
            k = x - sx
            return f"R24_{i}_{k}" if k in R24_K and sy == y and i in R24_IDX else None
        if t == "C16":
            a, r = x - sx, y - sy
            return f"C16_{i}_{a}_{r}" if a in C16_A and r in C16_R and i in C16_IDX else None
        return None
    for key in (_lw if st is None else ()):              # long wires: not measured, so not in a strict database
        ut, ui, vt, vi, dx, dy, ph, *xc = key.split("|")
        if int(ph) != (x + y) % 4 or (xc and int(xc[0]) != x % 8):
            continue
        su, sv = tw(ut, int(ui), x + int(dx), y + int(dy)), tw(vt, int(vi), x, y)
        # the absolute hop priced (so a refusal in hopfix.json removes it: own tile types near refused hops)
        if su and sv and m.bits(f"{ut}_X{x + int(dx)}_Y{y + int(dy)}_N0_I{ui}", f"{vt}_X{x}_Y{y}_N0_I{vi}") is not None:
            pips.append((su, sv))
    if st is not None:
        # #59 step 4: the certified long-wire hops whose target wire starts here
        for ut, ui, ux, uy, vt, vi in _LC_BY_V.get((x, y), ()):
            su, sv = tw(ut, ui, ux, uy), tw(vt, vi, x, y)
            un, vn = f"{ut}_X{ux}_Y{uy}_N0_I{ui}", f"{vt}_X{x}_Y{y}_N0_I{vi}"
            if su and sv and not st.status(un, vn).startswith("not"):
                pips.append((su, sv))
    if st is not None and _E74:
        global _EDGE
        if _EDGE is None:
            _EDGE = edge_tiles({(a, b) for a in range(X) for b in range(Y) if lab_at(a, b)})
        pips += [(su, sv) for u, v, su, sv in _EDGE.get((x, y), ()) if keep(u, v)]
    pips.append(("GCLK", "CLK"))
    return sorted(set(pips))


# Delays (M5): a pip costs the incremental delay of the element it enters, from Quartus's timing reports
# (mapping/delays.py -> out/delays.json, median, slow 1200 mV 85 C); the LUT-input permutation pseudo-pips carry the
# LUT arc of their physical input (datad fastest), so the router's input choice sees it.
PHYS_PORT = {0: "datac", 1: "datad", 2: "datab", 3: "dataa"}       # asm.PHYS, physical input -> port
NOMINAL = {"R4": 300, "C4": 350, "LOCAL_INTERCONNECT": 350, "LOCAL_LINE": 250, "LE_BUFFER": 80, "C16": 300,
           "R24": 400, "LAB_CONTROL_MUX": 300, "BLOCK_INPUT_MUX": 0, "IO": 100}


def pip_class(src: str, dst: str) -> str:
    m = re.match(r"LE\d+_IN(\d+)$", src)
    if m and re.match(r"LE\d+_L\d+$", dst):
        return f"LUT_IN{m[1]}"
    if dst.startswith(("LINE", "IL_")):
        return "LOCAL_INTERCONNECT"
    if dst.startswith("PW_"):
        t = dst[3:].split("_X")[0]
        return t if t in NOMINAL else "IO"
    for pre, c in (("R4_", "R4"), ("C4_", "C4"), ("R24_", "R24"), ("C16_", "C16"), ("BUF", "LE_BUFFER"), ("NB", "LE_BUFFER"), ("LL", "LOCAL_LINE"),
                   ("ENA", "LAB_CONTROL_MUX"), ("ACLR", "LAB_CONTROL_MUX"), ("SCLR", "LAB_CONTROL_MUX"),
                   ("D5_I", "BLOCK_INPUT_MUX")):
        if dst.startswith(pre):
            return c
    return ""                                            # LE-internal (LUT input pins, F/Q, clock): no delay


def delays():
    # checked against Quartus's analysis of the same placement and routing (slow 85 C): the lock 4.23 ns vs 3.81 ns,
    # the enable counter 5.81 vs 5.02 ns (nextpnr 11-16% pessimistic).  C10LP_TIMING=0: nominal values
    p = os.path.join(OUT, "delays.json")
    d = json.load(open(p)) if os.path.exists(p) and os.environ.get("C10LP_TIMING", "1") == "1" else {}
    re_ = {k: int(round(v[1] * 1000)) for k, v in d.get("RE", {}).items()}
    cell = {k: int(round(v[1] * 1000)) for k, v in d.get("CELL", {}).items()}
    out = {c: re_.get(c, NOMINAL[c]) for c in NOMINAL}
    for i, port in PHYS_PORT.items():
        # the LUT arc plus the LUT's output element (CUDA_LCELL_COMB, "LCCOMB" in the reports, 25 ps)
        out[f"LUT_IN{i}"] = cell.get(f"LCCOMB:{port}->combout", 400) + re_.get("LCCOMB", 0)
    return out, d


def main() -> int:
    npnr, bba = sys.argv[1], sys.argv[2]
    sys.path.append(os.path.join(npnr, "himbaechel"))
    from himbaechel_dbgen.chip import Chip, NodeWire, PinType
    m = S.Model()
    dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
    seen_nb = router.seen_neighbour_pairs()
    labs = {(x, y) for x in range(X) for y in range(Y) if R._col_frame(x) is not None and lab_at(x, y)}
    rep = representative(labs)
    ch = Chip("c10lp", "10CL016", X, Y)
    ch.strs.read_constids(os.path.join(os.path.dirname(os.path.abspath(__file__)), "uarch", "constids.inc"))
    npips = 0
    def make_lab_wires(tt):
        """A LAB tile type's wires and bels (16 LUT4 + DFF bels, buffers, lines, R4 / C4 tile wires, clock, controls)."""
        for n in range(N_LE):
            for i in range(4):
                tt.create_wire(f"LE{n}_IN{i}", "LUT_INPUT")
                tt.create_wire(f"LE{n}_L{i}", "LUT_PIN")
            for o, t in (("F", "LUT_OUT"), ("Q", "FF_OUT"), ("D", "FF_DATA")) + ((("CIN", "CARRY_IN"), ("COUT", "CARRY_OUT")) if CARRY else ()):
                tt.create_wire(f"LE{n}_{o}", t)
            tt.create_wire(f"LL{n}", "LOCAL_LINE")
        for b in range(N_BUF):
            tt.create_wire(f"BUF{b}", "LE_BUFFER")
            tt.create_wire(f"NBW{b}", "NEIGHBOUR")
            tt.create_wire(f"NBE{b}", "NEIGHBOUR")
        for k in range(N_LINE):
            tt.create_wire(f"LINE{k}", "LAB_LINE")
        for w, k in r4_wires():
            tt.create_wire(f"R4_{w}_{k}", "R4")
        for w, a, r in c4_wires():
            tt.create_wire(f"C4_{w}_{a}_{r}", "C4")
        for w in R24_IDX:
            for k in R24_K:
                tt.create_wire(f"R24_{w}_{k}", "R24")
        for w in C16_IDX:
            for a in C16_A:
                for r in C16_R:
                    tt.create_wire(f"C16_{w}_{a}_{r}", "C16")
        if CARRY:
            tt.create_wire("CARRY_DN", "CARRY_IN")          # F1: from LE15's carry-out of the LAB above
        tt.create_wire("GCLK", "GCLK")
        tt.create_wire("CLK", "LAB_CLK")
        tt.create_wire("ENA", "LAB_ENA")
        tt.create_wire("ACLR", "LAB_ACLR")
        tt.create_wire("SCLR", "LAB_SCLR")
        for n in range(N_LE):
            lut = tt.create_bel(f"LE{n}_LUT", "LUT4", z=2 * n)
            for i in range(4):
                tt.add_bel_pin(lut, f"I[{i}]", f"LE{n}_L{i}", PinType.INPUT)
            tt.add_bel_pin(lut, "F", f"LE{n}_F", PinType.OUTPUT)
            if CARRY:
                tt.add_bel_pin(lut, "CIN", f"LE{n}_CIN", PinType.INPUT)
                tt.add_bel_pin(lut, "COUT", f"LE{n}_COUT", PinType.OUTPUT)
            ff = tt.create_bel(f"LE{n}_FF", "DFF", z=2 * n + 1)
            tt.add_bel_pin(ff, "D", f"LE{n}_D", PinType.INPUT)
            tt.add_bel_pin(ff, "CLK", "CLK", PinType.INPUT)
            tt.add_bel_pin(ff, "EN", "ENA", PinType.INPUT)
            tt.add_bel_pin(ff, "CLRN", "ACLR", PinType.INPUT)
            tt.add_bel_pin(ff, "SCLR", "SCLR", PinType.INPUT)
            tt.add_bel_pin(ff, "Q", f"LE{n}_Q", PinType.OUTPUT)

    # the per-tile pips (class representatives and the LABs near refused hops), in parallel worker processes
    # (C10LP_DB_JOBS, default 6; ~2-3 GB each): the database build was one thread for ~12 minutes
    fix0 = json.load(open(os.path.join(OUT, "hopfix.json"))) if os.path.exists(os.path.join(OUT, "hopfix.json")) else {}
    near0 = set()
    import refused as _refused                           # #94: every recorded refusal, from one list
    for k in sorted(_refused.pips()):
        for nd in k.split("->"):
            pn = S.parse(nd)
            if pn:
                near0 |= {(pn[1] + dx, pn[2] + dy) for dx in range(-4, 5) for dy in range(-5, 6)}
    if STRICT:
        near0 = set(labs)                                # strict: every LAB at its own position (own tile type)
    positions = sorted(set(rep.values()) | (near0 & labs))
    import stwalk                                        # the shared walk, cached across tools (issue #23)
    pipcache = stwalk.fill(positions, STRICT, int(os.environ.get("C10LP_DB_JOBS", "6")))
    print(f"  pips of {len(positions)} tile positions computed", flush=True)
    for c, (rx, ry) in sorted(rep.items()):
        tt = ch.create_tile_type(f"LAB_{c[0]}_{c[1]}")
        make_lab_wires(tt)
        pips = list(pipcache[(rx, ry)])
        # clock enable: LAB line k -> the LAB's ENA (LAB_CONTROL_MUX slot 2), die-wide codes (mapping/ctllearn.py)
        pips += [(f"LINE{k}", w) for k in CTL_LINES[2] for w in ("ENA", "SCLR")] + [(f"LINE{k}", "ACLR")
                                                                                   for k in CTL_LINES[0]]
        for s, d in pips:
            tt.create_pip(s, d, timing_class=pip_class(s, d))
        npips += len(pips)
        print(f"  LAB class {c}: representative X{rx}Y{ry}, {len(pips)} pips", flush=True)
    ch.create_tile_type("NULL")
    # I/O: the clock driver at X0Y0, and the Vidor's test pins at their pad tiles: D1 (N3) at X1Y0, D2..D4 (P3, R3, T3)
    # at X3Y0, D5 (T2) at X6Y0 (its I/O block).  The pins are reached through the pin path library
    # (mapping/iopaths.py): complete corpus paths, PIN_<pin> -> ... -> IL_<x>_<y>_<k> (a wire joined to LINE<k> of LAB
    # (x, y)) and LE buffer -> ... -> D5_I, hop by hop (below).
    lib = json.load(open(os.path.join(OUT, "iopaths.json")))
    gtile = ch.create_tile_type("IO_CLK")
    gtile.create_wire("GCLK", "GCLK")
    clk = gtile.create_bel("GCLK_DRV", "GCLK_DRV", z=0)
    gtile.add_bel_pin(clk, "O", "GCLK", PinType.OUTPUT)
    il = collections.defaultdict(list)                  # (x, y, k) -> [(pad tile, IL wire)]
    ob = {}                                             # (x, y, b) -> OB wire (in D5's tile)
    tiles = {}
    for pad in sorted({PAD_TILE[p] for p in IN_PINS} | {D5_TILE}):
        tiles[pad] = ch.create_tile_type(f"IO_X{pad[0]}Y{pad[1]}")
    for z, pin in enumerate(IN_PINS):
        t = tiles[PAD_TILE[pin]]
        t.create_wire(f"PIN_{pin}", "IO_PIN")
        bb = t.create_bel(f"IBUF_{pin}", "IBUF", z=1 + z)
        t.add_bel_pin(bb, "O", f"PIN_{pin}", PinType.OUTPUT)
    t5 = tiles[D5_TILE]
    t5.create_wire("D5_I", "IO_PIN")
    bb = t5.create_bel("OBUF_D5", "OBUF", z=8)
    t5.add_bel_pin(bb, "I", "D5_I", PinType.INPUT)
    # each library path hop by hop over PW_<node> wires (a wire per inner node, in the tile of the pad it starts from;
    # the same node in two pad tiles, or an R4 / C4 / LE buffer the database already has, is one node), so the router
    # sees every wire a pin path uses and can't use it twice (pseudo-pips hid them: the lock's D and B paths shared
    # C16_X2_Y1_I5)
    pips = collections.defaultdict(set)
    pw = collections.defaultdict(set)                   # node name -> pad tiles holding a PW wire for it
    n_in = n_out = 0
    # strict mode (goal C): only pin paths whose every hop is a proven rule or measured (certify.Strict; the pin path
    # library proves a path is legal, not its bits: 2026-12-03), so the router can't pick an uncertifiable one
    st_io = None
    if STRICT:
        import certify
        st_io = certify.Strict(m)

    def path_ok(nodes):
        # (not the pin's own I/O cell, pad -> input buffer -> IO_DATAIN: fixed per pin, as certify.grade skips it)
        return st_io is None or all(not st_io.status(a, b).startswith("not")
                                    for a, b in zip(nodes, nodes[1:]) if S.parse(a) and S.parse(b) and a != b
                                    and not a.startswith(("IOPAD", "IOIBUF")))
    n_skip = 0
    for key, path in lib["input"].items():
        pin, line = key.split("|")
        pin = pin[4:]
        if not path_ok(path):
            n_skip += 1
            continue
        mm = re.match(r"LOCAL_INTERCONNECT_X(\d+)_Y(\d+)_N0_I(\d+)$", line)
        lx, ly, k = map(int, mm.groups())
        if (lx, ly) not in labs or pin not in IN_PINS:
            continue
        pad, w = PAD_TILE[pin], f"IL_{lx}_{ly}_{k}"
        if (pad, w) not in il[(lx, ly, k)]:
            il[(lx, ly, k)].append((pad, w))
        chain = [f"PIN_{pin}"] + [f"PW_{nd}" for nd in path[:-1]] + [w]
        for nd in path[:-1]:
            pw[nd].add(pad)
        pips[pad] |= set(zip(chain, chain[1:]))
        n_in += 1
    for buf, path in lib["output"].items():
        mm = re.match(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)$", buf)
        bx, by, b_ = map(int, mm.groups())
        if (bx, by) not in labs:
            continue
        if not path_ok([buf] + path):
            n_skip += 1
            continue
        ob[(bx, by, b_)] = f"PW_{buf}"
        chain = [f"PW_{nd}" for nd in path] + ["D5_I"]
        for nd in path:
            pw[nd].add(D5_TILE)
        pips[D5_TILE] |= set(zip(chain, chain[1:]))
        n_out += 1
    # M8: M9K sites with library routes (mapping/m9kpaths.py): a tile per site with a ROM bel (address A0..8 from the
    # M9K's own lines ML<l> through the address mux, out/m9k_addr.json; data Q0..3 = M4K_BUFFER 0..3; the clock from
    # the global), its address routes from LAB LE buffers to ML<l> and data routes from Q<k> to LAB lines hop by hop
    # over PW_ wires, as the pin paths
    tnames = {pad: f"IO_X{pad[0]}Y{pad[1]}" for pad in tiles}
    _fx = json.load(open(os.path.join(OUT, "hopfix.json"))) if os.path.exists(os.path.join(OUT, "hopfix.json")) else {}
    refused = {k for k, e in _fx.items() if isinstance(e, dict) and e.get("refused")}   # M8 / M10 pips skip these
    n_m9k = 0
    m9p = os.path.join(OUT, "m9kpaths.json")
    # (not in strict mode: the M9K and multiplier libraries' hops aren't measured, and their PW wires join ordinary
    # R4 / C4 nodes, so the router could borrow an unmeasured hop through them: cnt_sclr, 2026-12-04)
    if os.path.exists(m9p) and os.environ.get("C10LP_M9K", "1") == "1" and not STRICT:
        mlib = json.load(open(m9p))
        maddr = json.load(open(os.path.join(OUT, "m9k_addr.json")))
        sites = sorted({k.split("|")[0] for k in mlib["address"]} & {k.split("|")[0] for k in mlib["data"]})
        for site in sites:
            sx, sy = map(int, re.match(r"X(\d+)_Y(\d+)$", site).groups())
            t = ch.create_tile_type(f"M9K_X{sx}Y{sy}")
            tiles[(sx, sy)], tnames[(sx, sy)] = t, f"M9K_X{sx}Y{sy}"
            t.create_wire("GCLK", "GCLK")
            t.create_wire("M9K_CLK", "M9K_CLK")
            for j in range(9):
                t.create_wire(f"A{j}", "M9K_ADDR")
            for k in range(4):
                t.create_wire(f"Q{k}", "M9K_DATA")
            bel = t.create_bel("ROM", "M9K_ROM", z=0)
            for j in range(9):
                t.add_bel_pin(bel, f"A[{j}]", f"A{j}", PinType.INPUT)
            t.add_bel_pin(bel, "CLK", "M9K_CLK", PinType.INPUT)
            for k in range(4):
                t.add_bel_pin(bel, f"Q[{k}]", f"Q{k}", PinType.OUTPUT)
            pips[(sx, sy)].add(("GCLK", "M9K_CLK"))
            lines = set()
            for key, path in mlib["address"].items():
                if not key.startswith(site + "|"):
                    continue
                mm = re.match(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)$", path[0])
                if not mm or (int(mm[1]), int(mm[2])) not in labs:
                    continue
                ln = int(path[-1].rsplit("_I", 1)[1])
                lines.add(ln)
                chain = [f"PW_{nd}" for nd in path[:-1]] + [f"ML{ln}"]
                for nd in path[:-1]:
                    pw[nd].add((sx, sy))
                pips[(sx, sy)] |= set(zip(chain, chain[1:]))
            # general access (C10LP_M9K_GENERAL, default on): every learnt tap (m9k_taps.json: an R4 / C4 node into
            # line l) and output select (m9k_drv.json: Q<k> onto an R4 / C4 node) as a pip over a PW_ wire joined to
            # that node, so any LE can reach the M9K over the fabric (rom2: 8 enable-sharing address registers found
            # no legal placement among the library routes' start LEs)
            if os.environ.get("C10LP_M9K_GENERAL", "1") == "1":
                mtaps = json.load(open(os.path.join(OUT, "m9k_taps.json")))["taps"]
                mdrv = json.load(open(os.path.join(OUT, "m9k_drv.json")))
                for key in mtaps:
                    cx, ph, ln, ut, ui, dx, dy = key.split("|")
                    if (int(cx), int(ph)) != (sx, sy % 4) or ut not in ("R4", "C4"):
                        continue
                    nd = f"{ut}_X{sx + int(dx)}_Y{sy + int(dy)}_N0_I{ui}"
                    if f"{nd}->LOCAL_INTERCONNECT_X{sx}_Y{sy}_N0_I{ln}" in refused:
                        continue
                    lines.add(int(ln))
                    pw[nd].add((sx, sy))
                    pips[(sx, sy)].add((f"PW_{nd}", f"ML{ln}"))
                for key in mdrv:
                    cx, ph, k, vt, vi, dx, dy = key.split("|")
                    if (int(cx), int(ph)) != (sx, sy % 4) or int(k) > 3 or vt not in ("R4", "C4"):
                        continue
                    nd = f"{vt}_X{sx + int(dx)}_Y{sy + int(dy)}_N0_I{vi}"
                    if f"M4K_BUFFER_X{sx}_Y{sy}_N0_I{k}->{nd}" in refused:
                        continue
                    pw[nd].add((sx, sy))
                    pips[(sx, sy)].add((f"Q{k}", f"PW_{nd}"))
            for ln in sorted(lines):
                t.create_wire(f"ML{ln}", "M9K_LINE")
                for j in range(9):
                    bank = "A" if j == 0 else "B"
                    if str(ln) in maddr["lines"][bank] and str(j) in maddr["ports"]:
                        pips[(sx, sy)].add((f"ML{ln}", f"A{j}"))
            for key, path in mlib["data"].items():
                if not key.startswith(site + "|"):
                    continue
                k = int(path[0].rsplit("_I", 1)[1])
                mm = re.match(r"LOCAL_INTERCONNECT_X(\d+)_Y(\d+)_N0_I(\d+)$", path[-1])
                lx, ly, kl = map(int, mm.groups())
                if k > 3 or (lx, ly) not in labs:
                    continue
                w = f"IL_{lx}_{ly}_{kl}"
                if ((sx, sy), w) not in il[(lx, ly, kl)]:
                    il[(lx, ly, kl)].append(((sx, sy), w))
                chain = [f"Q{k}"] + [f"PW_{nd}" for nd in path[1:-1]] + [w]
                for nd in path[1:-1]:
                    pw[nd].add((sx, sy))
                pips[(sx, sy)] |= set(zip(chain, chain[1:]))
            n_m9k += 1
        print(f"  M9K: {n_m9k} ROM sites with library routes", flush=True)
    # #106, strict mode with the M9K entry on (C10LP_ENTRY106, on by default): a 512x9 ROM at the sites where every pin has
    # a certified way in or out, and nothing but those switches (out/m9k_strict.json, mapping/m9ksites.py); all 9 data
    # bits.  No library paths: each switch joins a wire the fabric already has
    if STRICT and tablefp.rom_on():
        def m9k_outputs(t, bel, sx, sy, outputs, name):
            for k, (_buf, vs) in outputs.items():
                t.create_wire(f"{name}{k}", "M9K_DATA")
                t.add_bel_pin(bel, f"Q[{k}]", f"{name}{k}", PinType.OUTPUT)
                for v in vs:
                    mm = re.match(r"LOCAL_INTERCONNECT_X(\d+)_Y(\d+)_N0_I(\d+)$", v)
                    if mm:
                        lx, ly, kl = map(int, mm.groups())
                        if (lx, ly) not in labs:
                            continue
                        w = f"IL_{lx}_{ly}_{kl}"
                        if ((sx, sy), w) not in il[(lx, ly, kl)]:
                            il[(lx, ly, kl)].append(((sx, sy), w))
                    else:
                        w = f"PW_{v}"
                        pw[v].add((sx, sy))
                    pips[(sx, sy)].add((f"{name}{k}", w))

        msites = {s_: x_ for s_, x_ in json.load(open(os.path.join(OUT, "m9k_strict.json")))["sites"].items() if x_["ready"]}
        for site, ms in msites.items():
            sx, sy = map(int, re.match(r"X(\d+)_Y(\d+)$", site).groups())
            t = ch.create_tile_type(f"M9K_X{sx}Y{sy}")
            tiles[(sx, sy)], tnames[(sx, sy)] = t, f"M9K_X{sx}Y{sy}"
            t.create_wire("GCLK", "GCLK")
            t.create_wire("M9K_CLK", "M9K_CLK")
            bel = t.create_bel("ROM", "M9K_ROM", z=0)
            t.add_bel_pin(bel, "CLK", "M9K_CLK", PinType.INPUT)
            pips[(sx, sy)].add(("GCLK", "M9K_CLK"))
            for ln, us in ms["lines"].items():
                t.create_wire(f"ML{ln}", "M9K_LINE")
                for u in us:
                    pw[u].add((sx, sy))
                    pips[(sx, sy)].add((f"PW_{u}", f"ML{ln}"))
            for j, lns in ms["ports"].items():
                t.create_wire(f"A{j}", "M9K_ADDR")
                t.add_bel_pin(bel, f"A[{j}]", f"A{j}", PinType.INPUT)
                pips[(sx, sy)] |= {(f"ML{ln}", f"A{j}") for ln in lns}
            m9k_outputs(t, bel, sx, sy, ms["outputs"], "Q")
        print(f"  M9K, strict: {len(msites)} ROM sites, certified switches only", flush=True)
        if tablefp.ram_on():
            # #106, in development (C10LP_RAM106=1): the same blocks as 512x9 RAMs, a second bel in the site's tile (a design has one block):
            # write address A, read address B, data D, write enable WE, from the block's own lines; read data from port B's buffers
            rsites = {s_: x_ for s_, x_ in json.load(open(os.path.join(OUT, "m9kram_strict.json")))["sites"].items() if x_["ready"] and s_ in msites}
            held = tablefp.ram_held()
            for site, ms in rsites.items():
                line, buf = f"LOCAL_INTERCONNECT_{site}_N0_I", f"M4K_BUFFER_{site}_N0_I"
                ctl = f"M4K_LEFT_CONTROL_INPUT_{site}_N0_I11"
                ms = dict(ms, lines={ln: [u for u in us if f"{u}->{line}{ln}" not in held] for ln, us in ms["lines"].items()},
                          pins={p: [ln for ln in lns if p != "WE" or f"{line}{ln}->{ctl}" not in held and m9ksites.we_line_ok(site, ln)] for p, lns in ms["pins"].items()},
                          outputs={k: [b, [v for v in vs if f"{buf}{b}->{v}" not in held]] for k, (b, vs) in ms["outputs"].items()})
                sx, sy = map(int, re.match(r"X(\d+)_Y(\d+)$", site).groups())
                t = tiles[(sx, sy)]
                bel = t.create_bel("RAM", "M9K_RAM", z=1)
                t.add_bel_pin(bel, "CLK", "M9K_CLK", PinType.INPUT)
                for ln, us in ms["lines"].items():
                    if ln not in msites[site]["lines"]:
                        t.create_wire(f"ML{ln}", "M9K_LINE")
                    for u in us:
                        pw[u].add((sx, sy))
                        pips[(sx, sy)].add((f"PW_{u}", f"ML{ln}"))
                for pin, lns in ms["pins"].items():
                    t.create_wire(f"RAM_{pin}", "M9K_ADDR")
                    t.add_bel_pin(bel, pin if pin == "WE" else f"{pin[0]}[{pin[1]}]", f"RAM_{pin}", PinType.INPUT)
                    pips[(sx, sy)] |= {(f"ML{ln}", f"RAM_{pin}") for ln in lns}
                m9k_outputs(t, bel, sx, sy, ms["outputs"], "RQ")       # port B's buffers, not the ROM's
            print(f"  M9K, strict: {len(rsites)} RAM sites", flush=True)
    # M10: embedded multipliers (columns X18 / X34, a site per row): operand pins A0..17 / B0..17 from the column's
    # own lines DL<l> through the port mux (dsp_port.json), learnt taps from R4 / C4 (dsp_taps.json) and output
    # selects Q0..3 -> R4 / C4 (dsp_drv.json), over PW_ wires joined to those nodes, as the M9K's general access
    n_dsp = 0
    if os.path.exists(os.path.join(OUT, "dsp_taps.json")) and os.environ.get("C10LP_DSP", "1") == "1" and not STRICT:
        dtaps = json.load(open(os.path.join(OUT, "dsp_taps.json")))["taps"]
        ddrv = json.load(open(os.path.join(OUT, "dsp_drv.json")))
        dport = json.load(open(os.path.join(OUT, "dsp_port.json")))
        bank = lambda port: "B" if port % 100 % 3 == 2 else "A"  # noqa: E731
        for sx in (18, 34):
            for sy in range(1, 29):
                ph = sy % 4
                keys = [k.split("|") for k in dtaps if k.startswith(f"{sx}|{ph}|")]
                outs = [k.split("|") for k in ddrv if k.startswith(f"{sx}|{ph}|")]
                if not keys or not outs:
                    continue
                t = ch.create_tile_type(f"DSP_X{sx}Y{sy}")
                tiles[(sx, sy)], tnames[(sx, sy)] = t, f"DSP_X{sx}Y{sy}"
                for j in range(18):
                    t.create_wire(f"A{j}", "DSP_IN")
                    t.create_wire(f"B{j}", "DSP_IN")
                for q in range(4):
                    t.create_wire(f"Q{q}", "DSP_OUT")
                bel = t.create_bel("MUL", "DSP_MUL", z=0)
                for j in range(18):
                    t.add_bel_pin(bel, f"A[{j}]", f"A{j}", PinType.INPUT)
                    t.add_bel_pin(bel, f"B[{j}]", f"B{j}", PinType.INPUT)
                for q in range(4):
                    t.add_bel_pin(bel, f"Q[{q}]", f"Q{q}", PinType.OUTPUT)
                lines = set()
                for _cx, _ph, ln, ut, ui, dx, dy in keys:
                    if ut not in ("R4", "C4"):
                        continue
                    nd = f"{ut}_X{sx + int(dx)}_Y{sy + int(dy)}_N0_I{ui}"
                    if f"{nd}->LOCAL_INTERCONNECT_X{sx}_Y{sy}_N0_I{ln}" in refused:
                        continue                         # Quartus refused it at this site (a cross-check)
                    lines.add(int(ln))
                    pw[nd].add((sx, sy))
                    pips[(sx, sy)].add((f"PW_{nd}", f"DL{ln}"))
                seen = {tuple(x) for x in dport.get("seen", [])}
                for ln in sorted(lines):
                    t.create_wire(f"DL{ln}", "DSP_LINE")
                    for j in range(18):
                        for port, wn in ((j, f"A{j}"), (100 + j, f"B{j}")):
                            if str(ln) in dport["lines"].get(bank(port), {}) and str(port) in dport["ports"] \
                                    and (port, ln) in seen:      # only (port, line) pairs Quartus used
                                pips[(sx, sy)].add((f"DL{ln}", wn))
                for _cx, _ph, q, vt, vi, dx, dy in outs:
                    if int(q) > 3 or vt not in ("R4", "C4"):
                        continue
                    nd = f"{vt}_X{sx + int(dx)}_Y{sy + int(dy)}_N0_I{vi}"
                    if f"DSP_BUFFER_X{sx}_Y{sy}_N0_I{q}->{nd}" in refused:
                        continue
                    pw[nd].add((sx, sy))
                    pips[(sx, sy)].add((f"Q{q}", f"PW_{nd}"))
                n_dsp += 1
        print(f"  DSP: {n_dsp} multiplier sites", flush=True)
    for pad, t in tiles.items():
        for w in sorted({w for v in il.values() for p_, w in v if p_ == pad}
                        | {f"PW_{nd}" for nd, pads in pw.items() if pad in pads}):
            t.create_wire(w, "IO_PATH")
        for s_, d_ in sorted(pips[pad]):
            # C10LP_PREFER, validation only, as for the LABs below: a switch into a RAM block's line (benny's pilot: never priced here)
            # They have no delay otherwise, so with a list the listed ones get a quarter of a LAB line's, and the others
            # 20 times it: with the full delay for the others, 6 RAMs used 1 of 334 listed switches
            tc = pip_class(s_, d_)
            if PREFER and d_.startswith("ML") and s_.startswith("PW_"):
                tc = "LOCAL_INTERCONNECT" + ("_P" if f"{s_[3:]}->LOCAL_INTERCONNECT_X{pad[0]}_Y{pad[1]}_N0_I{d_[2:]}" in PREFER else "_X")
            t.create_pip(s_, d_, timing_class=tc)
    # PW wires that join a database node (R4, C4, LE buffer: added to those nodes below) or span pad tiles
    pw_extra = collections.defaultdict(list)            # node name -> [NodeWire] to add
    for nd, pads in pw.items():
        pw_extra[nd] = [NodeWire(*pad, f"PW_{nd}") for pad in sorted(pads)]
    print(f"  I/O: {n_in} input paths to {len(il)} LAB lines, {n_out} LE buffers to D5, "
          f"{sum(len(v) for v in pips.values())} hop pips over {len(pw)} wires", flush=True)
    # LABs near a hop Quartus refused (hopfix.json "refused", from a cross-check) get their own tile type with pips
    # computed at their own position, so the refused hop is gone there and nowhere else in their class
    own = {}
    fix = json.load(open(os.path.join(OUT, "hopfix.json"))) if os.path.exists(os.path.join(OUT, "hopfix.json")) else {}
    near = set()
    for k, e in fix.items():
        if k.startswith("_") or not e.get("refused"):
            continue
        for nd in k.split("->"):
            pn = S.parse(nd)
            if pn:
                near |= {(pn[1] + dx, pn[2] + dy) for dx in range(-4, 5) for dy in range(-5, 6)}
    if STRICT:
        near = set(labs)
    edge_c4, edge_at = edge_wires() if STRICT else set(), collections.defaultdict(set)
    for cx, cy, w in edge_c4:
        edge_at[(cx, cy)].add(w)
    for x, y in sorted(near & labs):
        c = klass(x, y)
        tt = ch.create_tile_type(f"LAB_{c[0]}_{c[1]}_X{x}Y{y}")
        make_lab_wires(tt)
        for w, a, r in sorted((w, x - cx, y - cy) for cx, cy, w in edge_c4
                              if w not in C4_IDX and x - cx in C4_A and y - cy in C4_R):
            tt.create_wire(f"C4_{w}_{a}_{r}", "C4")      # #74 edge C4 entry: indices the mid-die rows don't have
        pips = list(pipcache[(x, y)]) if (x, y) in pipcache else tile_pips(m, dw, seen_nb, x, y)
        pips += [(f"LINE{k}", w) for k in CTL_LINES[2] for w in ("ENA", "SCLR")] + [(f"LINE{k}", "ACLR")
                                                                                   for k in CTL_LINES[0]]
        for s_, d_ in pips:
            tc = pip_class(s_, d_)
            if PREFER:
                # validation only (issue #5): switches no validated design has used, priced lower so the router takes
                # them; the certified set is unchanged, the Quartus cross-check tests them
                import tilenames as _TN                  # (not strictgap: importing it clears C10LP_STRICT)
                ua, va = _TN.absn(s_, x, y), _TN.absn(d_, x, y)
                if ua and va and f"{ua}->{va}" in PREFER:
                    tc += "_P"
            tt.create_pip(s_, d_, timing_class=tc)
        own[(x, y)] = f"LAB_{c[0]}_{c[1]}_X{x}Y{y}"
    if own:
        print(f"  {len(own)} LABs with their own tile type (near {sum(1 for e in fix.values() if isinstance(e, dict) and e.get('refused'))} refused hops)", flush=True)
    for x in range(X):
        for y in range(Y):
            ch.set_tile_type(x, y, own[(x, y)] if (x, y) in own else f"LAB_{klass(x, y)[0]}_{klass(x, y)[1]}" if (x, y) in labs
                             else "IO_CLK" if (x, y) == (0, 0) else tnames[(x, y)] if (x, y) in tiles else "NULL")
    # nodes: R4 wires over the LAB tiles they span; neighbour buffers; the global clock
    for y in range(Y):
        for s in range(-4, X + 4):
            for w in list(R4_LEFT) + list(R4_RIGHT):
                ks = K_LEFT if w in R4_LEFT else K_RIGHT
                members = [NodeWire(s + k, y, f"R4_{w}_{k}") for k in ks if (s + k, y) in labs]
                members += pw_extra.pop(f"R4_X{s}_Y{y}_N0_I{w}", []) if len(members) > 1 else []
                if len(members) > 1:
                    ch.add_node(members)
        for cx in range(-1, X):
            # only C4s that run within the LAB rows (2..28): pips onto an edge wire then lead nowhere, since the pips
            # are per tile type and learnt mid-die (one starting at row 0 was refused by Quartus from X8Y4; onto those
            # starting at row 1 the corpus drives indices 48/49 from row 5, not the mid-die 0..25, and Quartus refused
            # 7 of our row-1 hops)
            # (#74's edge C4 entry, strict databases only: its own measured switches, in tiles of their own)
            for w in sorted(set(C4_IDX if 2 <= y <= 25 else ()) | edge_at.get((cx, y), set())):
                members = [NodeWire(cx + a, y + r, f"C4_{w}_{a}_{r}") for a in C4_A for r in C4_R
                           if (cx + a, y + r) in labs]
                members += pw_extra.pop(f"C4_X{cx}_Y{y}_N0_I{w}", []) if len(members) > 1 else []
                if len(members) > 1:
                    ch.add_node(members)
        # M9: R24 nodes over the LAB tiles of their 25 offsets, C16 nodes over columns cx, cx + 1 and their rows
        for s in range(-2, X):
            for w in R24_IDX:
                members = [NodeWire(s + k, y, f"R24_{w}_{k}") for k in R24_K if (s + k, y) in labs]
                members += pw_extra.pop(f"R24_X{s}_Y{y}_N0_I{w}", []) if len(members) > 1 else []
                if len(members) > 1:
                    ch.add_node(members)
        for cx in range(-1, X):
            for w in C16_IDX:
                members = [NodeWire(cx + a, y + r, f"C16_{w}_{a}_{r}") for a in C16_A for r in C16_R
                           if (cx + a, y + r) in labs]
                members += pw_extra.pop(f"C16_X{cx}_Y{y}_N0_I{w}", []) if len(members) > 1 else []
                if len(members) > 1:
                    ch.add_node(members)
        for x in range(X):
            if (x, y) not in labs:
                continue
            for k in range(N_LINE):
                if (x, y, k) in il:
                    ch.add_node([NodeWire(x, y, f"LINE{k}")] + [NodeWire(*pad, w) for pad, w in il[(x, y, k)]])
            for b in range(N_BUF):
                members = [NodeWire(x, y, f"BUF{b}")]
                members += pw_extra.pop(f"LE_BUFFER_X{x}_Y{y}_N0_I{b}", [])
                if (x + 1, y) in labs:
                    members.append(NodeWire(x + 1, y, f"NBW{b}"))
                if (x - 1, y) in labs:
                    members.append(NodeWire(x - 1, y, f"NBE{b}"))
                if len(members) > 1:
                    ch.add_node(members)
    for nd, members in pw_extra.items():               # pin-path wires the database has no node for
        if len(members) > 1:
            ch.add_node(members)
    if CARRY and cross_lab_link():
        # F1: LE15's carry-out joined to CARRY_DN of the LAB below, wherever that is a LAB tile
        # only at boundaries a Quartus build showed (carry_links.json "boundaries", Kepler on #98: a class-level link
        # applied everywhere is what failed at the edges for routing)
        bnd = {tuple(b) for b in json.load(open(os.path.join(OUT, "carry_links.json"))).get("boundaries", [])}
        for x, y in sorted(labs):
            if (x, y - 1) in labs and (x, y) in bnd:
                ch.add_node([NodeWire(x, y, "LE15_COUT"), NodeWire(x, y - 1, "CARRY_DN")])
    ch.add_node([NodeWire(0, 0, "GCLK")] + [NodeWire(x, y, "GCLK") for x, y in sorted(labs)]
                + [NodeWire(x, y, "GCLK") for (x, y), nm in sorted(tnames.items()) if nm.startswith("M9K_")])
    # nominal timing (one speed grade) so nextpnr's timing-driven placement runs; real numbers can come from
    # Quartus's timing reports later.  Our designs are checked with Quartus's own analysis (ycheck --timing).
    from himbaechel_dbgen.chip import TimingValue, ClockEdge
    tmg = ch.set_speed_grades(["DEFAULT"])
    dly, raw = delays()
    for c, v in dly.items():
        ch.timing.set_pip_class("DEFAULT", c, TimingValue(v))
        if PREFER:
            ch.timing.set_pip_class("DEFAULT", c + "_P", TimingValue(max(1, v // 4)))
            ch.timing.set_pip_class("DEFAULT", c + "_X", TimingValue(20 * v))
    lut = ch.timing.add_cell_variant("DEFAULT", "LUT4")
    for i in range(4):
        lut.add_comb_arc(f"I[{i}]", "F", TimingValue(0))   # the arc's delay sits on the LUT_IN<i> pseudo-pip
    dff = ch.timing.add_cell_variant("DEFAULT", "DFF")
    # register arcs from the reports: clock -> q = uTco plus the register's output element (CUDA_FF, "FF" RE); the
    # data and enable inputs' arcs (CELL rows after the d / ena pin, keyed by pin) as setup.  The enable was untimed
    # before: the lock's worst path (Quartus) ends at a register's ena with a 0.795 ns arc
    ps = lambda v: TimingValue(int(round(v * 1000)))
    cellv = lambda k, dflt: raw.get("CELL", {}).get(k, [0, dflt])[1]
    tco = raw.get("uTco", {}).get("FF:", [0, 0.3])[1] + raw.get("RE", {}).get("FF", [0, 0])[1]
    dff.add_setup_hold("CLK", "D", ClockEdge.RISING, ps(cellv("FF:d", 0.2)), TimingValue(50))
    dff.add_setup_hold("CLK", "EN", ClockEdge.RISING, ps(cellv("FF:ena", 0.8)), TimingValue(50))
    dff.add_setup_hold("CLK", "SCLR", ClockEdge.RISING, ps(cellv("FF:sclr", 0.8)), TimingValue(50))
    dff.add_clock_out("CLK", "Q", ClockEdge.RISING, ps(tco))
    ch.write_bba(bba)
    fp = tablefp.write(bba)
    print(f"{len(labs)} LAB tiles, {len(rep)} tile types, {npips} pips over the types -> {bba} (tables {fp})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

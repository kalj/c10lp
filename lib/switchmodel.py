#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Die-wide switch tables from the exact per-position solves (out/hopsolve.json).

A hop U -> V becomes a switch type
  (U type, U index, V type, V index, V.x - U.x, V.y - U.y, column class)
anchored at
  - V's LAB for LAB-line selects (V = LOCAL_INTERCONNECT): frames -26..-13 of that LAB;
  - U's LAB for drivers (U = LE_BUFFER): frames -30..+30 except the LE band -12..+9;
  - V's start otherwise (wire -> wire): frames -30..+30;
with bits relative to the anchor (frame - column frame, row-space index - row index) and the column class =
anchor X mod 8 for LAB-line selects (8-column period: limsolve.rule, leave-one-out 489 exact / 5 differ) and
(X + Y) mod 4 of the driving LAB for drivers (RCF oracle).
Bits: those in at least half of the instances (an exact solve can miss a bit the mux shares between its inputs).
Hops into LUT inputs and LUT -> LE_BUFFER are left to their own models (routing_pips, le_output_select).

  switchmodel.py build | check JOBS.json
"""
from __future__ import annotations

import functools
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import refused as _refused  # noqa: E402 (#94: the PIPs Quartus is recorded refusing)
import lutpos  # noqa: E402
import routegraph as G  # noqa: E402
import routemap as R  # noqa: E402
import tablefp  # noqa: E402

OUT = os.path.join(HERE, "out")
NODE = re.compile(r"^(\w+?)_X(\d+)_Y(\d+)_N(\d+)(?:_I(\d+))?$")
PERIOD = {"select": 8, "driver": 4, "wire": 8}       # class period per kind


def klass(kd: str, ax: int, ay: int) -> int:
    """Position class: LAB-line selects repeat every 8 columns; driver wiring with phase (X + Y) mod 4 of the
    driving LAB (RCF oracle: legal driver sets at X17 Y8..12, X23Y8 = X17Y10, X22Y8 = X17Y9 as predicted)."""
    if kd == "driver":
        return (ax + ay) % PERIOD["driver"]
    return ax % PERIOD[kd]


LE_BAND = (-12, 9)     # frames of an LE's own configuration (input mux, LUT, output select): never driver bits


def kind(key) -> str:
    return "select" if key[2] == "LOCAL_INTERCONNECT" else "driver" if key[0] == "LE_BUFFER" else "wire"


@functools.lru_cache(maxsize=None)       # pure; hot in the strict walk (issue #22)
def parse(n: str):
    m = NODE.match(n.split(":")[0])
    if not m:
        return None
    t, x, y, nn, i = m.groups()
    return t, int(x), int(y), int(i) if i is not None else int(nn)


def typ(u: str, v: str):
    """(key without class, anchor (x, y), frame window) of a hop, or None if it isn't modelled here."""
    pu, pv = parse(u), parse(v)
    if not pu or not pv or pv[0] == "LCCOMB" or pu[0] == "LCCOMB":
        return None
    k = (pu[0], pu[3], pv[0], pv[3], pv[1] - pu[1], pv[2] - pu[2])
    if pv[0] == "LOCAL_INTERCONNECT":
        return k, (pv[1], pv[2]), (-26, -13)             # -12 and up: the LAB's LEs' own input-mux codes
    if pu[0] == "LE_BUFFER":
        return k, (pu[1], pu[2]), (-30, 30)
    return k, (pv[1], pv[2]), (-30, 30)


_TRACKED = None


def _tracked() -> set:
    """out/ files tracked by git (the released tables)."""
    global _TRACKED
    if _TRACKED is None:
        import subprocess
        r = subprocess.run(["git", "ls-files", "--", "out/"], cwd=HERE, capture_output=True, text=True)
        _TRACKED = {os.path.basename(f) for f in r.stdout.split()} if r.returncode == 0 else set()
    return _TRACKED


def _opt(path: str, default):
    """A table that may be absent: loaded if present; if it is a tracked (released) table and missing, fail closed
    (issue #15: missing tables were loaded as {} and the model silently changed); else the default."""
    if os.path.exists(path):
        return json.load(open(path))
    if os.path.basename(path) in _tracked():
        raise SystemExit(f"{os.path.relpath(path, HERE)} is a tracked table and missing: restore it (git checkout)")
    return default


def _hopsolve() -> dict:
    """The exact per-position solves the flow needs: out/hopsolve_flow.json (tracked; switchmodel.py --export-hopsolve
    rewrites it).  The full out/hopsolve.json (untracked, where the corpus was solved) is used only with
    C10LP_FULL_HOPSOLVE=1 (issue #15: a local untracked file silently overrode the tracked one)."""
    full = os.path.join(OUT, "hopsolve.json")
    if os.environ.get("C10LP_FULL_HOPSOLVE") == "1":
        return json.load(open(full))
    return json.load(open(os.path.join(OUT, "hopsolve_flow.json")))


def export_hopsolve() -> int:
    """Write out/hopsolve_flow.json: the entries the four exact lookups of Model._bits can use."""
    keep = {}
    for k, v in json.load(open(os.path.join(OUT, "hopsolve.json"))).items():
        w = k.split("->")[1]
        if not (v[0] >= 2 and len(v[2]) <= MAX_EXACT):
            continue
        if (("LOCAL_INTERCONNECT_X" in w and "_Y0_" in w and v[2]) or (("C16_" in k or "R24_" in k) and v[2])
                or (k.startswith(("IO_DATAIN", "IOIBUF")) and (v[2] or (k.startswith("IOIBUF") and "->IO_DATAIN" in k)))
                or (re.search(r"C4_X\d+_Y[01]_", k) and v[2])):
            keep[k] = v
    json.dump(keep, open(os.path.join(OUT, "hopsolve_flow.json"), "w"), separators=(",", ":"))
    return len(keep)


def anchor(ax, ay):
    f0, l0 = R._col_frame(ax), R._row_index(ay)
    return (f0, l0) if f0 is not None and l0 is not None else None


N_BUF_DRV = 32
# a switch is 1-3 cells (a driver pair, a two-level select, a last-tap set); an exact per-position solve (hopsolve.json:
# the cells set in every build using the hop) or an edge C4 entry with more holds co-occurring cells of other hops
# (C4_X3_Y1_I8 -> X4Y4 line 31: 20 cells, 9 of them wrong in the pin design's forced build)
MAX_EXACT = 3


def build(min_inst: int = 2):
    hs = json.load(open(os.path.join(OUT, "hopsolve.json")))
    inst = collections.defaultdict(list)
    for k, (ny, _nn, bits) in hs.items():
        if ny < 2:
            continue
        u, v = k.split("->")
        t = typ(u, v)
        if not t:
            continue
        key, (ax, ay), (lo, hi) = t
        a = anchor(ax, ay)
        if a is None:
            continue
        rel = frozenset((f - a[0], p + lutpos.PLANE_START[b] - a[1]) for f, p, b in bits
                        if lo <= f - a[0] <= hi and abs(p + lutpos.PLANE_START[b] - a[1]) < 120
                        and not (kind(key) == "driver" and LE_BAND[0] <= f - a[0] <= LE_BAND[1]))
        if rel:
            inst[key + (klass(kind(key), ax, ay),)].append(rel)
    # A driver is a complete bit pair, but an exact solve often misses one of its bits.  Snap each driver instance
    # to the unique maximal pattern of its (switch type without class) that contains it.
    # A driver's bits belong to the buffer, not to the wire it reaches (that rotates with the phase), so the
    # patterns to snap to are pooled over wires: key (type, buffer, to type, offset).
    drv = lambda key: (key[0], key[1], key[2], key[4], key[5])
    maximal = collections.defaultdict(set)
    for key, lst in inst.items():
        if kind(key) == "driver":
            maximal[drv(key)] |= set(lst)
    for base, pats in maximal.items():
        maximal[base] = {p for p in pats if len(p) == 2}     # a driver is a bit pair (RCF oracle); snap only into pairs
    for key, lst in inst.items():
        if kind(key) == "driver":
            snapped = []
            for r in lst:
                sup = [q for q in maximal[drv(key)] if r <= q]
                snapped.append(sup[0] if len(sup) == 1 and len(r) < 2 else r)
            inst[key] = snapped
    table = {}
    for key, lst in inst.items():
        if len(lst) < min_inst:
            continue
        cnt = collections.Counter(b for r in lst for b in r)
        if kind(key) == "select":
            # few instances let stray bits in at 50%: all instances up to 3, else 60%
            need = len(lst) if len(lst) <= 3 else 0.6 * len(lst)
            bits = sorted(b for b, c in cnt.items() if c >= need)
            # an R4 -> line select's bits sit within two rows (tapmap.py, 78 exact); a wider set holds stray bits of
            # co-occurring hops ((23, 0, 32) class 4: five bits over rows -51..-20, 2 wrong held-out predictions)
            if key[0] == "R4" and bits and max(l for _f, l in bits) - min(l for _f, l in bits) > 2:
                continue
        else:
            bits = sorted(b for b, c in cnt.items() if 2 * c >= len(lst))
            # a driver is a bit pair: a corpus driver entry with more bits holds strays of co-occurring hops
            # (buffer X6 I13 -> R4 X6 I4: five bits, three of them wrong in the spread blinky's forced build)
            if kind(key) == "driver" and len(bits) > 2:
                continue
        agree = sum(r == frozenset(bits) for r in lst) / len(lst)
        if bits:
            table[repr(key)] = [len(lst), round(agree, 2), bits]
    # Exact selects from the RCF oracle (selmap.py): an honoured forced route's diff sets the new select and clears
    # the old one.  They override the corpus consensus for their (wire, line, class).
    sm = os.path.join(OUT, "selmap.json")
    n_or = 0
    for pos, e in _opt(sm, {}).items():
        X, Y = int(pos[1:].split("Y")[0]), int(pos.split("Y")[1])
        a = anchor(X, Y)
        for k, v in e["pairs"].items():
            if v["status"] != "honoured" or not v["bits"]:
                continue
            w, line = k.split("|")
            for val, node in ((1, w), (0, None)):
                rel = sorted((f - a[0], p + lutpos.PLANE_START[b] - a[1]) for f, p, b, x in v["bits"]
                             if x == val and -26 <= f - a[0] <= -13)
                if not rel:
                    continue
                if val == 1:
                    t = typ(w, line)
                else:                                     # the old select: Quartus's route of that net
                    continue
                table[repr(t[0] + (X % PERIOD["select"],))] = [99, 1.0, rel]
                n_or += 1
    # Tap selects sit in the select band, except a wire's tap at its last LAB, which uses the driver band +13..+15
    # (167 honoured tapmap probes with no select-band cell: e.g. R4 I7 -> line 7 at offset 3 sets (13,-28)/(14,-28)).
    # In a tapmap probe only the line changes, and a tapforce probe's new driver sits in another column, so cells in
    # either band are the select.
    in_band = lambda df: -26 <= df <= -13 or 13 <= df <= 15
    # tapmap.py: the same kind of exact selects at any tap of a wire (both directions), keyed per class.  Pooling them
    # over classes is unsafe ((4, +3, 18) agrees in classes 6 and 7 and differs in 1).
    tm = os.path.join(OUT, "tapmap.json")
    # An honoured probe also clears the select of the line Quartus chose for that wire (its 0-valued diff cells): the
    # same kind of exact entry for (w, that line), with the line read from the build's own route (tapmap work dirs).
    import glob
    import rcfforce as F
    orig = {}
    # (issue #15: read from a tracked table, out/tapmap_orig.json, exported once from the rcftap work directories,
    # which only one machine's temporary directory held)
    for k, line in _opt(os.path.join(OUT, "tapmap_orig.json"), {}).items():
        job, w = k.split("|")
        orig[(job, w)] = line
    n_orig = 0
    for job, out in _opt(tm, {}).items():
        for k, v in out.items():
            if v["status"] != "honoured" or not v["bits"]:
                continue
            w, line = k.split("|")
            L0 = orig.get((job, w))
            if L0:
                pl0 = parse(L0)
                a0 = anchor(pl0[1], pl0[2])
                rel0 = sorted((f - a0[0], p + lutpos.PLANE_START[b] - a0[1]) for f, p, b, x in v["bits"]
                              if x == 0 and in_band(f - a0[0])) if a0 else []
                if rel0:
                    kk = repr(typ(w, L0)[0] + (pl0[1] % PERIOD["select"],))
                    if kk not in table or table[kk][0] != 99:
                        table[kk] = [99, 1.0, rel0]
                        n_orig += 1
            pl = parse(line)
            a = anchor(pl[1], pl[2])
            if a is None:
                continue
            rel = sorted((f - a[0], p + lutpos.PLANE_START[b] - a[1]) for f, p, b, x in v["bits"]
                         if x == 1 and in_band(f - a[0]))
            if rel:
                table[repr(typ(w, line)[0] + (pl[1] % PERIOD["select"],))] = [99, 1.0, rel]
                n_or += 1
    # tapforce.py: wire and line both forced.  The diff also clears the net's old route, so only the set cells in the
    # sink LAB's select band count (the new driver sits in the source LAB, columns to the right).
    tf = os.path.join(OUT, "tapforce.json")
    tf_entries = []
    for out in _opt(tf, {}).values():
        for k, v in out.items():
            if v["status"] != "honoured" or not v["bits"]:
                continue
            w, line = k.split("|")
            pl = parse(line)
            a = anchor(pl[1], pl[2])
            if a is None:
                continue
            rel = sorted((f - a[0], p + lutpos.PLANE_START[b] - a[1]) for f, p, b, x in v["bits"]
                         if x == 1 and in_band(f - a[0]))
            if rel:
                kk = repr(typ(w, line)[0] + (pl[1] % PERIOD["select"],))
                table[kk] = [99, 1.0, rel]
                tf_entries.append((kk, w, a, rel, {(f, p, b) for f, p, b, x in v["bits"] if x == 1}))
                n_or += 1
    table["_oracle_selects"] = n_or
    table["_oracle_selects_orig"] = n_orig
    json.dump(table, open(os.path.join(OUT, "switchmodel.json"), "w"), indent=0)
    # A tapforce probe forces a new wire, so its diff holds the new driver's bits too, and where the driver's band
    # overlaps the sink LAB's (a right-going R4 tapped at its first LAB, driven from the LAB to the left; a source one
    # LAB east driving through the dx -1 pair, which is the sink's +13/+15) they look like selects: 2 of the
    # free-placement blinky's 3 wrong cells against Quartus's forced build.  Drop the cells the model attributes to
    # the probe's driver: a buffer whose modelled bits onto that wire are all set in the probe's diff (a cell has one
    # function).  Any buffer at all would be too broad: (-19, -56) of R4 I13 -> line 12 at offset 0 is a real select.
    m = Model()
    n_drop = 0
    for kk, w, a, rel, setc in tf_entries:
        pw = parse(w)
        drv = set()
        for bx in range(pw[1] - 4, pw[1] + 6):
            for b in range(N_BUF_DRV):
                bits = m.bits(f"LE_BUFFER_X{bx}_Y{pw[2]}_N0_I{b}", w)
                if bits and all((f, by + lutpos.PLANE_START[pb]) in {(f2, b2 + lutpos.PLANE_START[p2]) for f2, b2, p2 in setc}
                                for f, by, pb in bits):
                    drv |= {(f - a[0], by + lutpos.PLANE_START[pb] - a[1]) for f, by, pb in bits}
        keep = sorted(set(map(tuple, rel)) - drv)
        if len(keep) < len(rel) and table[kk][2] == rel:
            n_drop += len(rel) - len(keep)
            if keep:
                table[kk] = [99, 1.0, keep]
            else:
                del table[kk]
    table["_tapforce_driver_cells_dropped"] = n_drop
    json.dump(table, open(os.path.join(OUT, "switchmodel.json"), "w"), indent=0)
    return table


class Model:
    def __init__(self, path: str = os.path.join(OUT, "switchmodel.json")):
        import ast
        self.t = {ast.literal_eval(k): v for k, v in json.load(open(path)).items() if not k.startswith("_")}
        self.by_from = collections.defaultdict(list)     # (U type, U index, class) -> keys
        for k in self.t:
            self.by_from[(k[0], k[1])].append(k)
        # R4 drivers at offset -3 (r4drv_model.json): the frame-14 bit row is the physical track, the frame-13 bit picks
        # the buffer; the wire index a track reaches depends only on the phase (X + Y) mod 4 (RCF oracle, drvmap.py)
        self.nl = None
        self.rr = None                                   # R4 -> R4 continuations (r4r4model.py), loaded on first use
        self.rdrv = None                                 # right-going R4 drivers (r4drv_right.py), loaded on first use
        self.nbdrv = None                                # neighbour-link drivers per (buffer, dx, line), nbmap.py
        self.c4sel = None                                # C4 -> line selects from the corpus, c4sel.py
        self.c4drv = None                                # buffer -> C4 drivers from the corpus, c4drv.py
        self._exact = None                               # exact per-position solves of the input pads' hops
        self._exact_long = None                          # and of long-wire hops (C16, R24)
        self._exact_io = None                            # and of hops into an I/O block's lines (row 0)
        self._exact_edge = None                          # and of hops onto / off the bottom edge's C4s
        self._fix = None                                 # cross-check corrections (hopfix.json)
        self._oc = None                                  # #52 over-claim corrections (overclaim_fix.json, goal D)
        self._lc = None                                  # #59 long-wire codes (longcodes_goald.json, C10LP_GOALD_LONG)
        self._e71 = None                                 # #71 entry codes (entry71_codes.json, C10LP_ENTRY71: on by default in goal D since 2026-12-23, =0 turns it off)
        self._e71_from = None                            # the same, indexed by source wire (fanout)
        self._iop = None                                 # long-wire hops by correlation (measured_iopath.json)
        self._corner = None                              # R4 <-> C4 turns (corner.json)
        self._longwire = None                            # hops onto / off R24 and C16 (longwire.json)
        self._bad_keys = None                            # C4 -> R4 keys refused somewhere
        self.allow_rcf_refused = False                   # iopaths.py: corpus routes prove their hops legal
        self._memo = {}                                  # bits() per (u, v, min_inst)
        self.why = {}                                    # bits(): the source that priced each hop (certify.py)
        self.whykey = {}                                 # ... and the table key (or the hop itself, when absolute)
        self._wk = self._lk = None
        self._w = None
        self._lfb_any = None
        # local feedback measured with the RCF oracle (R4 detours, out/localfb_oracle*.json): class-independent, so
        # keyed (buffer, line)
        # Some local feedback runs through the driver track instead of a line select: no select bits, a driver pair at
        # frames +13/+14 (the R4 driver band), the same in every phase.  19 -> 10 and 12 -> 5 from the corpus solves
        # (36 and 3 positions); 4 -> 1 and 8 -> 3 read off blink24p and confirmed independently (div24 at X2Y6, and every
        # corpus build using them: 11/11, 1/1)
        self.lfb = {(19, 10): [(13, -43), (14, -44)], (12, 5): [(13, -20), (14, -19)],
                    (4, 1): [(13, -3), (14, -3)], (8, 3): [(13, -12), (14, -11)]}
        import glob
        for f in sorted(glob.glob(os.path.join(OUT, "localfb_oracle*.json"))):   # sorted: a fixed order (issue #15)
            for k, rel in json.load(open(f)).items():
                b, line = k.split("->")
                self.lfb[(int(b.rsplit("_I", 1)[1]), int(line.rsplit("_I", 1)[1]))] = [tuple(r) for r in rel]
        p = os.path.join(OUT, "r4drv_model.json")
        self.r4 = None
        d = _opt(p, None)                                # tracked: missing fails closed (issue #15)
        if d is not None:
            self.r4 = ({int(ph): {int(tr): w for tr, w in m.items()} for ph, m in d["tracks"].items()},
                       {int(b): {int(tr): pr for tr, pr in m.items()} for b, m in d["pairs"].items()})
            for ph, m in self.r4[0].items():
                for b, prs in self.r4[1].items():
                    for tr in prs:
                        if tr in m:
                            k = ("LE_BUFFER", b, "R4", m[tr], -3, 0, ph)
                            if k not in self.by_from[("LE_BUFFER", b)]:
                                self.by_from[("LE_BUFFER", b)].append(k)

    def _r4r4(self, u: str, v: str):
        """R4 u -> R4 v from r4r4model.py: the continuation must be the key's target; bits in the driving LAB's band."""
        import r4r4model as RR
        if self.rr is None:
            p = os.path.join(OUT, "r4r4_model.json")
            self.rr = _opt(p, {})
        mu, mv = RR.NODE.match(u), RR.NODE.match(v)
        if not mu or not mv or mu[2] != mv[2]:
            return None
        ax, ay, ai, cx, ci = int(mu[1]), int(mu[2]), int(mu[3]), int(mv[1]), int(mv[3])
        e = self.rr.get(RR.key(ai, ax, ay, cx))
        if e is None or e["c"] != ci or not e["bits"]:
            return None
        a = anchor(RR.drive_lab(ax, cx), ay)
        if a is None:
            return None
        out = [G.cell_of(a[0] + f, a[1] + l) for f, l in e["bits"]]
        return None if None in out else out

    def _neighbour(self, b: int, dx: int, x: int, y: int, line: int | None = None):
        """LE_BUFFER b of LAB (x, y) -> a line of LAB (x + dx, y): the source side of a neighbour-LAB link
        (li_neighbour.json, silicon-verified): driver bits at the column's slot-0 LUT frame + df and the source LE's
        byte + db.  The line index itself isn't in that table."""
        if self.nl is None:
            self.nl = json.load(open(os.path.join(HERE, "data", "li_neighbour.json")))
        slot = b - b % 2
        d = "+1" if dx > 0 else "-1"
        drv = self.nl["src_driver_bits"][d].get(str(slot))
        # measured per (buffer, dx, line) where known (nbmap.py): the driver moves with the line (buffer 14 at dx +1:
        # (16,0)/(18,0) for line 21, the slot table's (19,-2)/(21,-1) for line 33)
        if self.nbdrv is None:
            pn = os.path.join(OUT, "nbdrv.json")
            self.nbdrv = _opt(pn, {})
        meas = self.nbdrv.get(f"{b}|{dx}|{line}") if line is not None else None
        if meas:
            drv = meas
        if drv is None:
            return None
        try:
            c = lutpos._predict_phys(x, y, slot)
            # the driver cells lie in the destination LAB's frames: the table's df counts from the source column's
            # slot-0 frame where columns are 35 frames apart, so anchor on the destination column minus that pitch
            # (#52, 2026-12-16: across the clock spine between X29 and X30 the step is 39 frames, and 524 neighbour
            # links' model cells were 4 frames off there; measured codes confirm the destination's frames)
            f0 = min(v[0] for v in lutpos._predict_phys(x + (1 if dx > 0 else -1), y, 0)) - (35 if dx > 0 else -35)
        except ValueError:
            return None
        sf0, lo, bit = lutpos.le_base(c)
        # (the source LE's frame-8 output-select bit is LE configuration: set for a combinational output only)
        # dx -1: the table lists only the frame -22 cell; the driver is a pair with frame -20 on the same byte
        # (nb4 probes at slots 0, 2, 18, 30 from X15Y10: 4/4; without it the Yosys blinky's X9 N18 -> X8 link is
        # open on the board, D5 at 45.8 Hz instead of 2.861)
        if dx < 0 and not any(df == -20 for df, _db in drv):
            # (a measured code with its own frame -20 cell keeps it: buffer 24 -> line 12, dx -1 has it one byte lower,
            # 29 / 29 measured instances, #74 2026-12-26; the same-byte pair would add a third, wrong cell)
            drv = list(drv) + [[-20, db] for df, db in drv if df == -22]
        return [(f0 + df, lo + db, bit) for df, db in drv]

    def _r4_driver(self, b: int, w: int, ax: int, ay: int):
        tracks, pairs = self.r4
        inv = {wire: tr for tr, wire in tracks.get((ax + ay) % 4, {}).items()}
        pr = pairs.get(b, {}).get(inv.get(w))
        a = anchor(ax, ay)
        if pr is None or a is None:
            return None
        out = [G.cell_of(a[0] + f, a[1] + l) for f, l in pr]
        return None if None in out else out

    def clear_cache(self):
        """Drop the bits() cache (and why / whykey): a walk over many tiles caches every miss, ~20 MB per LAB walked
        (review P2); clearing per tile keeps the walks near 100 MB.  Later calls recompute: same results."""
        self._memo.clear()
        self.why.clear()
        self.whykey.clear()

    def _refusal_exempt(self, u: str, v: str) -> bool:
        """The pin path library's exemption (allow_rcf_refused: its corpus routes prove their hops legal): a refusal
        from an RCF error, or a never-routed one, doesn't apply there (as in _bits)."""
        if not self.allow_rcf_refused:
            return False
        if self._fix is None:                            # as _bits loads it (not loaded yet on a fresh model)
            self._fix = {k: v_ for k, v_ in _opt(os.path.join(OUT, "hopfix.json"), {}).items() if not k.startswith("_")}
        h = f"{u}->{v}"
        e = self._fix.get(h) or {}
        return h in _refused.excluded() or (e.get("refused") and e.get("evidence", "").startswith("RCF error"))

    def bits(self, u: str, v: str, min_inst: int = 2):
        """Absolute (frame, byte, plane) bits of hop u -> v, or None if the model has no such switch type."""
        k = (u, v, min_inst)
        if k not in self._memo and f"{u}->{v}" in _refused.pips() and not self._refusal_exempt(u, v):
            # #94: a PIP Quartus is recorded refusing gets no code from any path (correlation codes, entries and the
            # long-wire solve priced 16 cross-check refusals before the check in _bits); certify refuses them anyway
            self._w = self._wk = None
            self._memo[k] = None
        if k not in self._memo:
            self._w = self._wk = None
            b = self._bits(u, v, min_inst)
            if b is None and not (self._fix or {}).get(f"{u}->{v}"):
                b = self._long(u, v)                     # M9: only where nothing else prices the hop (not a refused one)
                if b:
                    self._w, self._wk = "long", self._lk
            # LAB columns followed by clock-spine frames (X12 before the M9K column X13, X29 before X30): their R4 / C4
            # driver cells sit 4 frames later than elsewhere.  Only for codes from relative rules / class tables: an
            # absolute code (the correlation table, an exact per-position solve) already sits where Quartus put it
            # (issue #19; no strict switch was affected on 2026-12-12)
            absolute = (self._w or "") == "corr" or (self._w or "").startswith("solve")
            for xc in (() if absolute else (12, 29)):
                if (b and v.startswith(f"R4_X{xc + 1}_") and not f"{u}->{v}" in (self._fix or {})
                        and (xc == 12 or u.startswith(f"LE_BUFFER_X{xc}_"))):
                    # X29: drivers in X29 only (R4 -> R4 into X30 isn't; an LE of X30 driving its own R4 isn't either:
                    # 92 such switches' class codes have no shift, #52, 2026-12-17)
                    # an R4 starting in the next column, driven from xc (mul at X18Y6: our X12 + 16 / + 18, Quartus's
                    # + 20 / + 22, 3 hops; X29: all 50 corpus uses of right-going drivers, 2026-12-01)
                    fx = R._col_frame(xc)
                    b2 = [(f + 4, p, pl) if fx + 13 <= f <= fx + 22 else (f, p, pl) for f, p, pl in b]
                    self._w = f"{self._w}+shift" if b2 != b else self._w
                    b = b2
                if b and v.startswith("C4_") and not f"{u}->{v}" in (self._fix or {}):
                    # a C4 driven from xc (frames +19..+22 of the driver LAB elsewhere; rom2 at M9K X13_Y17: our cells
                    # at X12 + 19..21, Quartus's at + 23..25, 5 C4s; X29: 95 of the corpus's 111 C4-driver misses)
                    fx = R._col_frame(xc)
                    b2 = [(f + 4, p, pl) if fx + 19 <= f <= fx + 22 else (f, p, pl) for f, p, pl in b]
                    self._w = f"{self._w}+shift" if b2 != b else self._w
                    b = b2
            if b and self._w == "corner" and u.startswith("C4_X29_") and v.startswith("R4_X30_"):
                # a corner turn across the right clock spine: the turn's cells sit 4 frames further (the X29 -> X30
                # frame step is 39, not 35): 35 switches' class codes, #52, 2026-12-17
                b = [(f + 4, p, pl) for f, p, pl in b]
            if b is None and os.environ.get("C10LP_GOALD") == "1" and os.environ.get("C10LP_GOALD_LONG", "1") == "1":
                # #59 step 4 (opt-in): a routed long-wire hop the model has no code for, whose class key the solver
                # accepted and the far-end check passed: the class code at its position (mapping/longcert.py)
                if self._lc is None:
                    self._lc = {k: [tuple(c) for c in e] for k, e in _opt(os.path.join(OUT, "longcodes_goald.json"), {}).items()
                                if not k.startswith("_")}
                if f"{u}->{v}" in self._lc:
                    b = list(self._lc[f"{u}->{v}"])
                    self._w = "longsolve"
            if b is None and entries():
                # #71 / #78 entries (Kepler's conditions): mux inputs the model lacks, whose mux passed the entry checks
                # (static + corpus + aimed probes), at the position's code; each behind its own flag (entries())
                if self._e71 is None:
                    self._e71 = {}
                    for nm in entries():
                        for k, e in _opt(os.path.join(OUT, f"{nm}_codes.json"), {}).items():
                            if not k.startswith("_"):
                                self._e71.setdefault(k, [tuple(c) for c in e])
                if f"{u}->{v}" in self._e71:
                    b = list(self._e71[f"{u}->{v}"])
                    self._w = "entry"
            if b and os.environ.get("C10LP_GOALD") == "1":
                # #52 over-claims (goal D only; mapping/overclaimfix.py): where the switch model claims the accepted
                # class code's cells plus more, and direct measurement (r3-161 and its local part) showed the extra
                # cells are never set by the switch for that rule, the class code's cells.  The tag stays the rule's,
                # so certification still compares them with the class code
                if self._oc is None:
                    self._oc = {k: [tuple(c) for c in e] for k, e in _opt(os.path.join(OUT, "overclaim_fix.json"), {}).items()
                                if not k.startswith("_")}
                if f"{u}->{v}" in self._oc:
                    b = list(self._oc[f"{u}->{v}"])
            if b:
                # one spelling for every source (issue #13): routegraph.cell_of's, as the decoder and readers use;
                # a cell with no valid byte stays as it is (asm.finish refuses it)
                b = [G.cell_of(f, i + lutpos.PLANE_START[p]) or (f, i, p) for f, i, p in b]
            self._memo[k] = b
            self.why[(u, v)] = self._w if b is not None else None
            self.whykey[(u, v)] = (self._wk or f"{u}->{v}") if b is not None else None
        return self._memo[k]

    def _long(self, u: str, v: str):
        """M9: a hop onto / off a long wire from the corpus (longwire.py: per hop key the cells near v's start, held out
        4,737 of 4,745 uses right), relative to the LAB at v's start; a fallback (ahead of the older tables it changed
        the named designs' pin paths: 19-49 cells each)."""
        pu_, pv_ = parse(u), parse(v)
        if not pu_ or not pv_ or not ({pu_[0], pv_[0]} & {"R24", "C16"}):
            return None
        if self._longwire is None:
            pl = os.path.join(OUT, "longwire.json")
            self._longwire = _opt(pl, {})
        lk = (f"{pu_[0]}|{pu_[3]}|{pv_[0]}|{pv_[3]}|{pu_[1] - pv_[1]}|{pu_[2] - pv_[2]}|{(pv_[1] + pv_[2]) % 4}"
              f"|{pv_[1] % 8}")
        self._lk = lk
        lc = self._longwire.get(lk)
        an = anchor(pv_[1], pv_[2]) if lc else None
        if not (lc and an):
            return None
        out = [G.cell_of(an[0] + f, an[1] + r) for f, r in lc]
        return None if None in out else out

    @staticmethod
    def _r4key(u: str, v: str):
        mu = re.match(r"R4_X(\d+)_Y\d+_N0_I(\d+)$", u)
        mv = re.match(r"R4_X(\d+)_Y\d+_N0_I(\d+)$", v)
        return (int(mu[2]), int(mv[2]), int(mv[1]) - int(mu[1])) if mu and mv else None

    def r4r4_corrections(self) -> dict:
        """r4r4 keys whose Quartus corrections (hopfix.json) all have the same shape at >= 3 positions and none refuses
        the hop: key -> (frame offset, row offset) of the second cell relative to the rule's one (I11 -> I10 / I9, +4:
        (-2, +1) at 7 positions each, 2026-12-08).  The rule then sets both cells there and everywhere else."""
        if getattr(self, "_r4c", None) is None:
            import collections as _c
            pf = os.path.join(OUT, "hopfix.json")
            fx = _opt(pf, {})
            shapes, refused = _c.defaultdict(_c.Counter), set()
            for h, e in fx.items():
                if h.startswith("_") or not isinstance(e, dict):
                    continue
                k = self._r4key(*h.split("->")) if "->" in h else None
                if not k:
                    continue
                if e.get("refused"):
                    refused.add(k)
                    continue
                cs = sorted(((f, b + lutpos.PLANE_START[p]) for f, b, p in e["cells"]), reverse=True)
                if len(cs) == 2:
                    shapes[k][(cs[1][0] - cs[0][0], cs[1][1] - cs[0][1])] += 1
            self._r4c = {k: sh.most_common(1)[0][0] for k, sh in shapes.items()
                         if k not in refused and len(sh) == 1 and sum(sh.values()) >= 3}
        return self._r4c

    def _bits(self, u: str, v: str, min_inst: int = 2):
        # corrections proved by a Quartus cross-check (flow/ycheck.py: Quartus honoured our route, and its build
        # differs from ours in a cell only this hop's entry claims): exact cells for that node pair
        if self._fix is None:
            pf = os.path.join(OUT, "hopfix.json")
            self._fix = {k: v_ for k, v_ in _opt(pf, {}).items() if not k.startswith("_")}
        # long-wire hops measured by correlation over the corpus (mapping/iomatch.py, X-Ray's method): exact cells
        if self._iop is None:
            pi = os.path.join(OUT, "measured_iopath.json")
            self._iop = {}
            for k, e in _opt(pi, {}).items():
                # routegraph.cell_of's spelling (issue #13): rows on a plane boundary have two spellings, and the
                # "highest plane start <= row" rule gave byte 0 / 1 of the upper plane where cell_of (and Quartus) use
                # byte 251 / 252 of the lower one; asm.finish normalised it, so no file changed, but the model now says
                # the same as the decoder and the readers
                self._iop[k] = [G.cell_of(f, row) for f, row in e["cells"]]
        if f"{u}->{v}" in self._iop:
            self._w = "corr"
            return list(self._iop[f"{u}->{v}"])
        if f"{u}->{v}" in self._fix:
            e = self._fix[f"{u}->{v}"]
            # a legal hop whose code isn't known (issue #44: the model gave R4 -> C4 corner turns the next C4 -> C4 hop's
            # cells, learnt from corpus routes that nearly always take both): not priced, so no database offers it
            if e.get("code_unknown"):
                return None
            # refused by Quartus: no hop.  Except where a Quartus route of the corpus uses the hop (the pin path
            # library, iopaths.py: allow_rcf_refused), a refusal from an RCF error is the error's context, not the
            # hop (the 4 D5 output paths lost on 2026-11-29: LE_BUFFER -> C4 refused after a cross-check)
            if not e.get("refused"):
                self._w = "fix"
                return [tuple(c) for c in e["cells"]]
            if not (self.allow_rcf_refused and e.get("evidence", "").startswith("RCF error")):
                return None
        # #94: refused in forced routes and never routed (lib/refused.py, d1_excluded.json): no code, so neither the
        # model database nor a planner offers it (certify refuses it already); the pin path library's corpus routes
        # (allow_rcf_refused) are exempt, as above
        if not self.allow_rcf_refused and f"{u}->{v}" in _refused.excluded():
            return None
        t = typ(u, v)
        if not t:
            return None
        key, (ax, ay), _w = t
        pv0 = parse(v)
        if pv0 and pv0[2] == 0 and pv0[0] == "LOCAL_INTERCONNECT":
            # a line of an I/O block in row 0 (D5's on the Vidor): fixed positions, so the exact per-position solve
            if self._exact_io is None:
                self._exact_io = {k: v for k, v in _hopsolve().items()
                                  if "LOCAL_INTERCONNECT_X" in k.split("->")[1] and "_Y0_" in k.split("->")[1]
                                  and v[0] >= 2 and v[2] and len(v[2]) <= MAX_EXACT}
            e = self._exact_io.get(f"{u}->{v}")
            self._w = f"solve{e[0]}" if e else None
            return [tuple(c) for c in e[2]] if e else None
        if {key[0], key[2]} == {"R4", "C4"} or (key[0] == key[2] == "C4"):   # corner turns and C4 -> C4
            # corner turns: an input of the target wire's driver mux (mapping/corner.py; held-out 37/41 R4 -> C4 and
            # 23/33 C4 -> R4, none wrong; the class table's own entries were wrong 3 times in 15)
            if self._corner is None:
                pc = os.path.join(OUT, "corner.json")
                self._corner = _opt(pc, {})
            import corner as CO
            if self._bad_keys is None:
                # C4 -> R4 keys Quartus refused somewhere (hopfix.json "refused"): their legality varies by position, so
                # they aren't used at all (M6 experiment: without C4 -> R4 turns 25/26 routed designs were exact on the
                # first build but 4/10 larger ones didn't route; with all of them 24/30 and 7 of 10 corrections were
                # refused C4 -> R4 turns)
                self._bad_keys = set()
                for hk, he in (self._fix or {}).items():
                    if isinstance(he, dict) and he.get("refused") and hk.startswith("C4_") and "->R4_" in hk:
                        self._bad_keys |= {f"{a}|{b}" for a, b, _xy, _f in CO.keys(*hk.split("->"))}
            for kd, kk, (dx, dy), _fr in CO.keys(u, v):      # not `kind`: that is this module's kind()
                if f"{kd}|{kk}" in self._bad_keys:
                    return None
                e = self._corner.get(f"{kd}|{kk}")
                an = CO.anchor(dx, dy)
                if e and an:
                    self._w, self._wk = "corner", f"{kd}|{kk}"
                    out = [G.cell_of(an[0] + f, an[1] + r) for f, r in e]
                    return None if None in out else out
            # no corner entry: fall through (a bottom-edge C4's turn has an exact per-position solve, used by the pin
            # path library; returning None here dropped its cells: rd109 / rd110 / rd119)
        if key[0] in ("C16", "R24") or key[2] in ("C16", "R24"):
            # long wires: on the Vidor's input paths they start next to the fixed pads, so the same hops recur at the
            # same positions; use the exact per-position solve (hopsolve.json) where one exists
            if self._exact_long is None:
                self._exact_long = {k: v for k, v in _hopsolve().items()
                                    if ("C16_" in k or "R24_" in k) and v[0] >= 2 and v[2] and len(v[2]) <= MAX_EXACT}
            e = self._exact_long.get(f"{u}->{v}")
            if e:
                self._w = f"solve{e[0]}"
                return [tuple(c) for c in e[2]]
        if key[0] in ("IO_DATAIN", "IOIBUF"):
            # the input pads sit at fixed positions (D1..D4 on the Vidor): their hops use the exact per-position solve
            # (hopsolve.json), not a class rule (the class table was wrong 120 times in 122 held-out IO_DATAIN -> C16)
            if self._exact is None:
                # an IOIBUF -> IO_DATAIN solve with no bits is the default selection, already in the all-zero baseline
                # (which configures D1..D4 as inputs): priced, nothing to set (pad X1Y0, pin N3)
                self._exact = {k: v for k, v in _hopsolve().items()
                               if k.startswith(("IO_DATAIN", "IOIBUF")) and v[0] >= 2 and len(v[2]) <= MAX_EXACT
                               and (v[2] or (k.startswith("IOIBUF") and "->IO_DATAIN" in k))}
            e = self._exact.get(f"{u}->{v}")
            self._w = f"solve{e[0]}" if e else None
            return [tuple(c) for c in e[2]] if e else None
        if key[0] == "R4" and key[2] == "R4" and key[5] == 0:
            self._w, self._wk = "r4r4", "rule"
            b_ = self._r4r4(u, v)
            corr = self.r4r4_corrections().get(self._r4key(u, v))
            if b_ and corr and len(b_) == 1:
                # the rule's cell plus the second cell Quartus sets (identical at >= 3 cross-checked positions)
                import routegraph as _G
                f, i, p_ = b_[0]
                c2 = _G.cell_of(f + corr[0], i + lutpos.PLANE_START[p_] + corr[1])
                if c2:
                    self._w = "r4r4"
                    return [tuple(b_[0]), tuple(c2)]
            return b_
        if key[0] == "LE_BUFFER" and key[2] == "R4" and key[4:6] == (1, 0):
            # right-going drivers (r4drv_right.py): legal per (buffer, phase); a bit pair at frames +16/+18 of the
            # buffer's LAB per (buffer, wire, phase)
            if self.rdrv is None:
                pr = os.path.join(OUT, "r4drv_right.json")
                self.rdrv = _opt(pr, {"legal": {}, "bits": {}})
            ph = (ax + ay) % 4
            if key[3] not in self.rdrv["legal"].get(f"{key[1]}|{ph}", []):
                return None
            e = self.rdrv["bits"].get(f"{key[1]}|{key[3]}|{ph}")
            a = anchor(ax, ay)
            if not e or a is None:
                return None
            self._w, self._wk = "r4drv_right", f"{key[1]}|{key[3]}|{ph}"
            out = [G.cell_of(a[0] + f, a[1] + l) for f, l in e]
            return None if None in out else out
        if self.r4 and key[0] == "LE_BUFFER" and key[2] == "R4" and key[4:6] == (-3, 0):
            self._w, self._wk = "r4drv", "rule"
            return self._r4_driver(key[1], key[3], ax, ay)
        if key[0] == "LE_BUFFER" and key[2] == "LOCAL_INTERCONNECT" and key[4:6] == (0, 0) and (key[1], key[3]) in self.lfb:
            a = anchor(ax, ay)
            self._w, self._wk = "lfb", f"{key[1]}|{key[3]}"
            out = [G.cell_of(a[0] + f, a[1] + l) for f, l in self.lfb[(key[1], key[3])]]
            return None if None in out else out
        if key[0] == "LE_BUFFER" and key[2] == "LOCAL_INTERCONNECT" and key[4] in (-1, 1) and key[5] == 0:
            self._w, self._wk = "neighbour", f"{key[1]}|{key[4]}|{key[3]}"
            return self._neighbour(key[1], key[4], ax - key[4], ay, key[3])
        e = self.t.get(key + (klass(kind(key), ax, ay),))
        if e is None and key[0] == "LE_BUFFER" and key[2] == "LOCAL_INTERCONNECT" and key[4:6] == (0, 0):
            # local feedback (an LE buffer onto a line of its own LAB) is the same in every column class: 7/8 pairs
            # seen in several classes agree, and an RCF measurement at X1 (no corpus entry) equals all 7 classes
            if self._lfb_any is None:                     # first entry per class-less key, indexed once
                self._lfb_any = {}
                for k, tv in self.t.items():                # not v: that is this hop's sink
                    if tv[0] >= 2:
                        self._lfb_any.setdefault(k[:6], tv)
            e = self._lfb_any.get(key)
        if key[0] == "LE_BUFFER" and key[2] == "C4":
            # C4 drivers from the corpus (c4drv.py): per (buffer, wire, dx, dy, (X+Y) mod 4), a pair on the buffer's
            # row (held-out 295/297 priced hops all set, against the table's 140/140 with half the coverage)
            if self.c4drv is None:
                pc = os.path.join(OUT, "c4drv.json")
                self.c4drv = _opt(pc, {})
            sy = parse(v)[2]
            c = self.c4drv.get(f"{key[1]}|{key[3]}|{key[4]}|{key[5]}|{(ax + ay) % 4}" + (f"|e{sy}" if sy < 2 else ""))
            if c and sy < 2 and len(c) > MAX_EXACT:
                c = None
            if c:
                e = [99, 1.0, c]
                self._w, self._wk = "c4drv", f"{key[1]}|{key[3]}|{key[4]}|{key[5]}|{(ax + ay) % 4}" + (f"|e{sy}" if sy < 2 else "")
        if key[0] == "C4" and key[2] == "LOCAL_INTERCONNECT":
            # C4 taps from the corpus (c4sel.py): per (wire, column offset, row offset, line, X mod 8), the cells near
            # the line's select row set in >= 80% of the uses.  Preferred over the corpus table, whose C4 selects keep
            # stray bits of other nets (held-out: c4sel 1 wrong in 79, the table 6 in 44).
            if self.c4sel is None:
                pc = os.path.join(OUT, "c4sel.json")
                self.c4sel = _opt(pc, {})
            if "bits" in self.c4sel and not isinstance(self.c4sel.get("legal"), set):
                self.c4sel["legal"] = set(self.c4sel.get("legal", []))
            sy = parse(u)[2]
            k5 = f"{key[1]}|{key[4]}|{key[5]}|{key[3]}|{ax % 8}" + (f"|e{sy}" if sy < 2 else "")
            # bits per X mod 8, legality per (X mod 8, Y mod 4) of the sink LAB (c4sel.py)
            c = self.c4sel["bits"].get(k5) if f"{k5}|{ay % 4}" in self.c4sel["legal"] else None
            if c and sy < 2 and len(c) > MAX_EXACT:
                c = None
            # c4sel, else an oracle-measured entry (tapforce.py, count 99); not the corpus table's own C4 selects
            # (wrong 6 times in 50 held-out)
            e = [99, 1.0, c] if c else (e if e and e[0] == 99 else None)
            self._w = "c4sel" if c else "oracle" if e else None
            self._wk = k5 if c else None
        a = anchor(ax, ay)
        if not e or e[0] < min_inst or a is None:
            if any(p_ and p_[0] == "C4" and p_[2] < 2 for p_ in (parse(u), parse(v))):
                # the bottom edge's C4s, numbered differently from mid-die: else the exact per-position solve
                if self._exact_edge is None:
                    self._exact_edge = {k: v_ for k, v_ in _hopsolve().items()
                                        if re.search(r"C4_X\d+_Y[01]_", k) and v_[0] >= 2 and v_[2]
                                        and len(v_[2]) <= MAX_EXACT}
                x = self._exact_edge.get(f"{u}->{v}")
                self._w = f"solve{x[0]}" if x else None
                return [tuple(c) for c in x[2]] if x else None
            return None
        if self._w is None:
            self._w = f"table{e[0]}"                     # the corpus class table, by its instance count
            self._wk = str(key + (klass(kind(key), ax, ay),))
        out = [G.cell_of(a[0] + f, a[1] + l) for f, l in e[2]]
        return None if None in out else out

    def fanout(self, u: str, min_inst: int = 2):
        """Hops u -> v the model knows, as (v, bits)."""
        pu = parse(u)
        if not pu:
            return []
        res = []
        for k in self.by_from.get((pu[0], pu[3]), []):
            _ft, _fi, vt, vi, dx, dy, c = k
            if self.r4 and k[0] == "LE_BUFFER" and vt == "R4" and (dx, dy) == (-3, 0) and c != (pu[1] + pu[2]) % 4:
                continue                                     # R4 driver entries are per phase
            x, y = pu[1] + dx, pu[2] + dy
            v = f"{vt}_X{x}_Y{y}_N0_I{vi}"
            b = self.bits(u, v, min_inst)
            if b:
                res.append((v, b))
        if pu[0] == "LE_BUFFER":
            # right-going drivers: the wires legal for (buffer, phase), starting one column right
            if self.rdrv is None:
                self.bits(u, f"R4_X{pu[1] + 1}_Y{pu[2]}_N0_I0")        # loads the table
            for w in self.rdrv["legal"].get(f"{pu[3]}|{(pu[1] + pu[2]) % 4}", []):
                v = f"R4_X{pu[1] + 1}_Y{pu[2]}_N0_I{w}"
                b = self.bits(u, v, min_inst)
                if b:
                    res.append((v, b))
        if pu[0] == "R4":
            # R4 -> R4 continuations (r4r4model.py): the key's one target, 3 or 4 columns on in the wire's direction
            import r4r4model as RR
            if self.rr is None:
                self._r4r4(u, u)                         # loads the table
            step = -1 if pu[3] >= 17 else 1
            for span in (3, 4):
                e = self.rr.get(RR.key(pu[3], pu[1], pu[2], pu[1] + step * span))
                if e and e["bits"]:
                    v = f"R4_X{pu[1] + step * span}_Y{pu[2]}_N0_I{e['c']}"
                    b = self.bits(u, v, min_inst)
                    if b:
                        res.append((v, b))
        if entries():
            # #71 / #78 entries: the entered switches out of u too (the chip database finds R4 taps through fanout();
            # without this 4,571 certified entered R4 -> line switches never reached it, 2026-12-22)
            if self._e71_from is None:
                self._e71_from = collections.defaultdict(list)
                for nm in entries():
                    for k in _opt(os.path.join(OUT, f"{nm}_codes.json"), {}):
                        if not k.startswith("_"):
                            a, b_ = k.split("->")
                            self._e71_from[a].append(b_)
            have = {v for v, _b in res}
            for v in self._e71_from.get(u, ()):
                if v not in have:
                    b = self.bits(u, v, min_inst)
                    if b:
                        res.append((v, b))
        return res


def entries() -> list:
    """The model entries in force (goal D only): #71's line-mux inputs (C10LP_ENTRY71, on by default since 2026-12-23)
    #78's driver-mux inputs (C10LP_ENTRY78, on by default since 2026-12-26), #74's edge C4 entry
    (C10LP_ENTRY74, on by default since 2026-12-31), #56's M9K outputs (C10LP_ENTRY56, tablefp.ENTRY56_DEFAULT), #106's (C10LP_ENTRY106, tablefp.ROM_DEFAULT);
    each is out/<name>_codes.json + _keys.json."""
    if os.environ.get("C10LP_GOALD") != "1":
        return []
    on = [nm for nm, env, d in (("entry71", "C10LP_ENTRY71", "1"), ("entry78", "C10LP_ENTRY78", "1"),
                                ("entry56", "C10LP_ENTRY56", tablefp.ENTRY56_DEFAULT), ("entry74", "C10LP_ENTRY74", "1"),
                                ("entry106", "C10LP_ENTRY106", tablefp.ROM_DEFAULT), ("entry106ram", "C10LP_RAM106", tablefp.RAM_DEFAULT),
                                ("entry84", "C10LP_ENTRY84", tablefp.REUSE_DEFAULT))
          if (os.environ.get(env) or d) == "1"]             # (empty = the default, as tablefp.settings reads it)
    # an entry switched on must have its files (2026-12-27): read as empty, a flag-on run silently tested nothing
    missing = [f"out/{nm}_{w}.json" for nm in on for w in ("codes", "keys") if not os.path.exists(os.path.join(OUT, f"{nm}_{w}.json"))]
    if missing:
        raise SystemExit(f"entry switched on but its files are missing: {', '.join(missing)}")
    for nm in on:
        guard_entry(nm)
    return on


@functools.lru_cache(maxsize=None)
def guard_entry(nm: str, out: str | None = None) -> None:
    """#74 (Kepler's release condition): an entry with a record out/<name>_base.json is used only as it was reviewed: its two files
    byte for byte ("files"), and every switch the review held ("held") is held in out/assoc_hold.json.  Else SystemExit."""
    import hashlib
    out = out or OUT
    p = os.path.join(out, f"{nm}_base.json")
    if not os.path.exists(p):
        if nm in ("entry74", "entry84"):                 # reviewed with its record: never without it
            raise SystemExit(f"{nm}: out/{nm}_base.json is missing")
        return
    base = json.load(open(p))
    if nm == "entry74" and not (base.get("files") and base.get("held")):
        raise SystemExit(f"{nm}: out/{nm}_base.json names no files or no held switches")
    if nm == "entry84" and not (set(base.get("files") or {}) >= {"entry84_codes.json", "entry84_keys.json"} and (base.get("audit") or {}).get("released")):
        raise SystemExit(f"{nm}: out/{nm}_base.json names no files or no audit that released them")
    for f, want in base.get("files", {}).items():
        if hashlib.sha256(open(os.path.join(out, f), "rb").read()).hexdigest() != want:
            raise SystemExit(f"{nm}: out/{f} isn't the reviewed file")
    if base.get("held"):
        h = json.load(open(os.path.join(out, "assoc_hold.json")))["held"]
        free = [x for x in base["held"] if x not in h]
        if free:
            raise SystemExit(f"{nm}: held in the review but not in out/assoc_hold.json: {', '.join(free)}")


def check(jobs_file: str):
    """Held-out check: for every modelled hop of each build, are all predicted bits set (uses)?  And for model
    hops from the same U into nodes the build leaves unused, are they all clear (non-uses)?"""
    import routes
    import xdev
    m = Model()
    c = collections.Counter()
    for name in json.load(open(jobs_file)):
        buf = xdev.load(OUT, name)
        hops = routes.pips(json.load(open(xdev.bfile(OUT, name, ".route.json"))))
        used = {n for h in hops for n in h}
        on = lambda cell: buf[32 + cell[0] * 255 + cell[1]] >> cell[2] & 1
        for u, v in hops:
            t = typ(u, v)
            if not t:
                continue
            kd = kind(t[0])
            b = m.bits(u, v)
            if b is None:
                c[f"{kd}: no type"] += 1
                continue
            c[f"{kd}: use, all bits set" if all(map(on, b)) else f"{kd}: use, bits missing"] += 1
            for v2, b2 in m.fanout(u):
                if v2 not in used and v2 != v:
                    c[f"{kd}: non-use, all clear" if not any(map(on, b2)) else f"{kd}: non-use, some set"] += 1
    for k in sorted(c):
        print(f"  {k:32s} {c[k]}")
    return c


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "build":
        t = build()
        kinds = collections.Counter(kind(eval(k)) for k in t if not k.startswith("_"))
        print(f"{len(t)} switch types (with column class):", dict(kinds))
    elif cmd == "check":
        check(sys.argv[2])
    elif cmd == "--export-hopsolve":
        print(f"{export_hopsolve()} entries -> out/hopsolve_flow.json")
    else:
        print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())

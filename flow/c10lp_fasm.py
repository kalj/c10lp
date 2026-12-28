#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#73 (renamed from flow/fasm.py on 2026-12-26: that name is the standard fasm library's): a FASM-style feature list between the assembler's decisions and the bitstream (Project X-Ray / Trellis style).

One line per feature, named by Quartus's own wire names (so the existence data and the validation records join on them):
  PIP <u> <v>                          a routing PIP: its feature bits from the switch model (switchmodel / hopfix)
  LUT <x> <y> <n> <mask> <p0> <p1> <p2> <p3>   an LE's LUT mask under the input permutation
  LUTIN <src> <x> <y> <n> <port>       a LUT input select from the die-wide table (out/limux_dw.json)
  CTRL <x> <y> <n> <port>              a register control port (ENA / SCLR / CLRN) through the LAB control mux
  OSEL <x> <y> <n> <which>             an LE output select (direct_line; second-path selects are resolved bits)
  OSEL2 <x> <y> <n> <buffer parity>    an LE's second-path output select
  CLKDIRECT <x> <y>                    a register clocked straight from its LAB's clock buffer
  FFPAIR / LEUSED / LEFEEDBACK <x> <y> <n>   a register's pair select; a placed LE's 'used' and own-feedback bits
  CARRYIN <x> <y> <n>                  F1 (#98): an LE taking the carry (no bits: both select cells stay clear;
                                       not certified yet: the check refuses it as an unknown feature)
  CLKSPINE <x> <y> / CLKROW <x> <y>   decoder spellings of a clock spine segment / row-clock select (the bits do not
                                       carry the clock index; replayed through the same clock_hop code)
  OUTPATH OUT_LE | OUTPATH D5 <line>   the output path bundle to D5 (ypnr / outpath.py; d5mux.json)
  CLOCKTREE_E2                         the global E2 clock-tree bundle, where no other feature decides (as asm.finish)
  BASELINE_OWN                         the all-zero design's own D5-driver bits, cleared (out/zero_own_bits.json)
  SET <frame> <byte> <plane>           a bit set that no feature above names (yet): the residual, kept exact
  CLEAR <frame> <byte> <plane>         a bit cleared against the baseline that no feature names
  UNSET / UNCLEAR <frame> <byte> <plane>   a bit a replayed feature sets / clears that the final file doesn't
What the one-path check shows (Kepler on #73, 2026-12-25, item 3): write() puts every bit no feature gives into the
residual lines and fasm2bits() adds them back, so "byte-identical through the FASM path" holds by construction for a
deterministic parse and replay: it guards against a broken writer or replay.  That the features explain the bitstream is
shown by the residual count (raw lines) and by `certify` refusing every raw line, not by the byte identity.
Kepler's conditions (#73): (1) one path: flow/asm.py's finish() writes every bitstream through fasm2bits(); (2) the
round trip is tested against our builds now and against Quartus's builds (decoder side) next; (3) a FASM file is a list
of claims: it carries no certificate, and the board gate still needs certify and the Quartus cross-check.

  c10lp_fasm.py FASM [--rbf OUT.rbf]       (v1 or v2)         replay a .fasm file to a bitstream
  c10lp_fasm.py decode RBF [-o OUT.fasm] [--model] [--v1]   a bitstream to a feature list (bits2fasm; --model: also PIPs outside
                                       the strict table, from every PIP the model prices: less precise, see bits2fasm)
  c10lp_fasm.py certify FASM                 every feature through certify (Kepler's condition 3); raw bit lines refuse
  c10lp_fasm.py roundtrip GLOB...            bits2fasm then fasm2bits, byte for byte
"""
from __future__ import annotations

import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
HEADER = "# c10lp fasm v1 (#73)"
_ASM = None
CFG_KNOWN = {"dw"}                                       # CFG lines: dw = LUT input selects from the die-wide table


def write(a, final_set: set, final_clear: set) -> str:
    """The feature list of an assembly `a` (asm.Asm with .features) whose final bits are (final_set, final_clear)."""
    feats = list(a.features)
    zown = _zown()
    if zown <= final_clear:
        feats.append(("BASELINE_OWN",))                  # the all-zero design's own D5-driver bits, cleared in every design
    rs, rc = replay(feats, dw=a.dw is not None)
    lines = [HEADER]
    lines += [" ".join(map(str, f)) for f in feats]
    lines += [f"SET {f} {b} {p}" for f, b, p in sorted(final_set - rs)]
    lines += [f"CLEAR {f} {b} {p}" for f, b, p in sorted(final_clear - rc)]
    lines += [f"UNSET {f} {b} {p}" for f, b, p in sorted(rs - final_set)]
    lines += [f"UNCLEAR {f} {b} {p}" for f, b, p in sorted(rc - final_clear)]
    lines += [f"PERIPH {k} {p} {b} {v}" for k, p, b, v in _e2()]
    if a.dw is not None:
        lines.insert(1, "CFG dw")
    return "\n".join(lines) + "\n"


def _e2() -> list:
    return [tuple(c) for c in json.load(open(os.path.join(HERE, "data", "io_tile.json")))["clock_input_E2"]["changes"]]


CLOCKTREE = "clockmodel_blink24p_from_blink24q_global.json"


def _clocktree() -> dict:
    return {(f, p, b): v for f, p, b, v in json.load(open(os.path.join(OUT, CLOCKTREE)))}


def is_clocktree(placement: dict) -> bool:
    return bool(placement) and placement == _clocktree()


def _outpath(args) -> tuple[set, set]:
    """OUTPATH OUT_LE: the measured OUT_LE path's cells (outpath_X_Y_N.json, as ypnr); OUTPATH D5 <line>: D5's block-input
    mux select of that line set, the mux's other cells cleared (out/d5mux.json)."""
    if args[0] == "OUT_LE":
        import ypnr
        op = json.load(open(os.path.join(OUT, "outpath_%d_%d_%d.json" % ypnr.OUT_LE)))
        return {tuple(c) for c in op["cells"]}, set()
    mux = json.load(open(os.path.join(OUT, "d5mux.json")))
    sel = {tuple(c) for c in mux["select"][args[1]]}
    return sel, {tuple(c) for c in mux["cells"]} - sel


def _zown() -> set:
    """out/zero_own_bits.json: the all-zero design's own D5-driver bits (asm.finish clears them in every design)."""
    return {tuple(c) for c in json.load(open(os.path.join(OUT, "zero_own_bits.json")))}


def _norm(cells: set) -> set:
    import lutpos
    import routegraph as G
    out = set()
    for f, b, p in cells:
        c = G.cell_of(f, b + lutpos.PLANE_START[p])
        if c is None:
            raise SystemExit(f"fasm: cell {(f, b, p)} has no valid byte")
        out.add(c)
    return out


def replay(features: list, dw: bool = False) -> tuple[set, set]:
    """The (set, clear) bits the named features give, through the assembler's own methods (one path)."""
    import asm
    global _ASM
    if _ASM is None:
        _ASM = asm.Asm()                                 # the switch model loads once per process
    a = _ASM
    a.set, a.clear, a.second_path, a.features = set(), set(), [], []
    a.dw = None
    if dw:
        a.dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
    a.recording = False
    extra_clear, bundle, clocktree = set(), set(), False
    for f in features:
        k, args = f[0], list(f[1:])
        if k == "PIP":
            a.hop(args[0], args[1])
        elif k == "LUT":
            a.lut(int(args[0]), int(args[1]), int(args[2]), int(args[3]), tuple(int(x) for x in args[4:8]))
        elif k == "LUTIN":
            a.lut_input(args[0], int(args[1]), int(args[2]), int(args[3]), args[4])
        elif k == "CTRL":
            a.control_port(int(args[0]), int(args[1]), int(args[2]), args[3])
        elif k == "OSEL":
            a.output_select(int(args[0]), int(args[1]), int(args[2]), args[3])
        elif k == "OSEL2":
            a.output_select(int(args[0]), int(args[1]), int(args[2]), ("second_path", int(args[3])))
        elif k == "CLKDIRECT":
            a.clk_direct(int(args[0]), int(args[1]))
        elif k == "FFPAIR":
            a.ff_pair(int(args[0]), int(args[1]), int(args[2]))
        elif k == "LEUSED":
            a.le_used(int(args[0]), int(args[1]), int(args[2]))
        elif k == "LEFEEDBACK":
            a.le_feedback(int(args[0]), int(args[1]), int(args[2]))
        elif k == "CARRYIN":
            pass        # F1 (#98): an LE taking the carry: its c-input select (the 'used' / 'feedback' cells) left clear
        elif k == "CLKSPINE":
            a.clock_hop("GLOBAL_CLK_H_X0_Y14_N0_I0", f"GLOBAL_CLK_V_X{args[0]}_Y{args[1]}_N0_I0")
        elif k == "CLKROW":
            a.clock_hop("SCLK_TO_ROWCLK_BUF_X0_Y0_N0_I0", f"LAB_CLK_X{args[0]}_Y{args[1]}_N0_I0")
        elif k == "BASELINE_OWN":
            extra_clear |= _zown()
        elif k == "OUTPATH":
            bs, bc = _outpath(args)
            bundle |= bs
            a.clear |= bc
        elif k == "CLOCKTREE_E2":
            clocktree = True
        else:
            raise SystemExit(f"fasm: unknown feature {k}")
    rs, rc = _norm(a.set), _norm(a.clear)
    if not bundle and not clocktree:
        return rs, rc | extra_clear
    # as asm.finish: the output path is a bundle the feature clears override; the clock tree applies only where nothing
    # else decides (nor the LUT-input mux region of the placed LEs, die-wide mode)
    setb = (rs | bundle) - rc
    if clocktree:
        decided = rs | rc | bundle | extra_clear
        if dw:
            import lutpos
            for f in features:
                if f[0] == "LEUSED":
                    c = lutpos._predict_phys(int(f[1]), int(f[2]), int(f[3]))
                    f0, lo, bit = lutpos.le_base(c)
                    decided |= {(f0 + df, lo + k, bit) for df in range(-12, -1) for k in range(-2, 4)}
        for c, v in _clocktree().items():
            if c not in decided:
                (setb if v else extra_clear).add(c)
    return setb, (rc | extra_clear) - setb


def parse(text: str) -> tuple[list, set, set, set, set, bool, list]:
    feats, s, c, us, uc, dw, per = [], set(), set(), set(), set(), False, []
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        t = ln.split()
        if t[0] == "CFG" and (len(t) != 2 or t[1] not in CFG_KNOWN):
            raise ValueError(f"fasm: unknown configuration line {ln!r} (known: {', '.join(sorted(CFG_KNOWN))})")
        if t[0] == "PERIPH":
            per.append(tuple(int(x) for x in t[1:5]))
        elif t[0] == "CFG":
            dw = dw or t[1] == "dw"
        elif t[0] in ("SET", "CLEAR", "UNSET", "UNCLEAR"):
            {"SET": s, "CLEAR": c, "UNSET": us, "UNCLEAR": uc}[t[0]].add((int(t[1]), int(t[2]), int(t[3])))
        else:
            feats.append(tuple(t))
    return feats, s, c, us, uc, dw, per


def as_v1(text: str) -> str:
    """A feature list in either format as v1 (v2, real FASM syntax, is the default written format since 2026-12-26:
    flow/fasmv2.py); a v2 text that can't be read raises ValueError."""
    if text.lstrip().startswith("# c10lp fasm v2"):
        import fasmv2
        return fasmv2.to_v1(text)
    return text


def fasm2bits(text: str) -> bytes:
    """A .fasm text to the bitstream: the replayed features plus the residual, onto the baseline, then the periphery
    entry, as asm.finish() writes it."""
    import periph
    import reroute
    feats, s, c, us, uc, dw, per = parse(as_v1(text))
    rs, rc = replay(feats, dw)
    final_set = (rs - us) | s
    final_clear = (rc - uc) | c
    zero = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    data, _ = reroute.flip(zero, final_clear, final_set)
    return periph.apply(data, per)


_OWN = None


def _own() -> dict:
    global _OWN
    if _OWN is None:
        import lutpos
        import routegraph as G
        sw = {}
        for k, v in json.load(open(os.path.join(OUT, "own_switches_goald.json"))).items():
            sw[tuple(k.split("->"))] = frozenset(G.cell_of(f, b + lutpos.PLANE_START[p]) or (f, b, p) for f, b, p in v)
        by = collections.defaultdict(list)
        for k, c in sw.items():
            for cell in c:
                by[cell].append(k)
        _OWN = {"sw": sw, "by": by}
    return _OWN


def bits2fasm(rbf: bytes, dec=None, model_pass: bool = False) -> tuple[str, dict]:
    """The decoder side: a bitstream (ours or Quartus's) to a feature list.  PIPs are the strict decode (sdecode: the
    switches certify accepts in this mode), LUTs every LE whose 16 mask bits are not all clear (identity permutation:
    the physical mask); every other difference from the baseline is carried exactly as SET / CLEAR / PERIPH lines (the
    unknown bits).  Returns (text, counts)."""
    import lutpos
    import periph
    import sdecode
    import basegen as B
    dec = dec or sdecode.Decoder()
    zero = dec.zero
    s = {c for c in dec.cells(rbf) if c[0] >= 37}
    cl = dec.cleared(rbf)
    d = dec.decode(rbf)
    feats = [("PIP", u, v) for (u, v) in sorted(d["switches"], key=str) if isinstance(v, str)]
    # the most-bits rule over every code we know, not only the certified ones: a decoded PIP whose code lies inside a
    # larger fully-set code for the same destination is that one (Quartus's routes, 6 fuzz builds: 206 of the 280
    # decoded PIPs not in the route were such; 2026-12-25)
    own = _own()
    byv = collections.defaultdict(list)
    for f in feats:
        byv[f[2]].append(f)
    swapped = []
    for i, f in enumerate(feats):
        u, v = f[1], f[2]
        dc = dec.sw.get((u, v))
        if not dc:
            continue
        sup = [(k, c) for c_ in dc for k in own["by"].get(c_, ()) if k[1] == v and k != (u, v)
               for c in [own["sw"][k]] if dc < c and c <= s]
        if sup:
            best = [kc for kc in sup if not any(kc[1] < o[1] for o in sup)]
            # named only if the current model writes exactly that code (the cache is every PIP priced on 12-22; some
            # are no longer priced); otherwise the smaller claim is dropped and its bits stay raw
            nf = ("PIP",) + best[0][0]
            ok = len({kc[1] for kc in best}) == 1 and replay([nf])[0] == best[0][1]
            feats[i] = nf if ok else None
            swapped.append(f)
    feats = [f for f in feats if f is not None]
    for (x, y), _f0, _l0 in B.labs():
        for n in range(0, 32, 2):
            cells = lutpos.predict(x, y, n, (0, 1, 2, 3))
            on = [c for c in _norm(set(cells)) if c in s]
            if on:
                mask = sum(1 << i for i, c in enumerate(cells) if _norm({c}) <= s)
                feats.append(("LUT", x, y, n, mask, 0, 1, 2, 3))
    def bit(buf, c):
        return buf[32 + c[0] * 255 + c[1]] >> c[2] & 1

    # second pass (opt-in, --model; names only, certify judges them): PIPs outside the strict table, from every PIP the model prices
    # (out/own_switches_goald.json, sdecode C10LP_OWN=1), over the set bits the strict PIPs leave unexplained; the same
    # rule per destination (the most bits wins, incomparable ones left).  Against Quartus's reported routes (6 fuzz
    # builds, 2026-12-25): 1,535 of 1,933 in the route (79%; the strict pass 5,322 of 5,602, 95%): not the default
    if model_pass:
        own = _own()
        strict_v = {f[2] for f in feats}
        expl = replay(feats)[0]
        rest = s - expl
        cand = collections.defaultdict(list)
        for c in rest:
            for k in own["by"].get(c, ()):
                code = own["sw"][k]
                if code <= s and k[1] not in strict_v:
                    cand[k[1]].append((k, code))
        for v, cs in cand.items():
            cs = list(dict.fromkeys(cs))
            top = [c for c in cs if not any(c[1] < d[1] for d in cs)]
            if len({c[1] for c in top}) == 1:
                feats.append(("PIP",) + top[0][0])
    # LE-level features: claimed where every bit the feature writes is set in the file (the file's bits, not the diff:
    # the baseline's own output LE at X10 Y10 N0 has its used bit set already)
    for (x, y), _f0, _l0 in B.labs():
        lab = [("CLKDIRECT", x, y)] + [(k, x, y, n) for n in range(0, 32, 2) for k in ("LEUSED", "LEFEEDBACK", "FFPAIR")]
        for f in lab:
            fs, _fc = replay([f])
            if fs and all(bit(rbf, c) for c in fs):
                feats.append(f)
    # LUT input selects (die-wide codes, out/limux_dw.json) of each LE in use: per physical input the candidates whose
    # bits are all set; the one with the most bits wins (sdecode's rule), two incomparable ones are left undecoded
    dwt = json.load(open(os.path.join(OUT, "limux_dw.json")))
    inv = {0: "DATAC", 1: "DATAD", 2: "DATAB", 3: "DATAA"}
    for f in [f for f in feats if f[0] == "LEUSED"]:
        x, y, n = f[1:]
        byport = collections.defaultdict(list)
        for k in dwt:
            kind, idx, ph, par = k.split("|")
            if int(par) != (n // 2) % 2:
                continue
            src = f"{'LOCAL_INTERCONNECT' if kind == 'LI' else 'LOCAL_LINE'}_X{x}_Y{y}_N0_I{idx}"
            cand = ("LUTIN", src, x, y, n, inv[int(ph)])
            fs, _fc = replay([cand], dw=True)
            if fs and fs <= s:
                byport[ph].append((cand, frozenset(fs)))
        for cs in byport.values():
            top = [c for c in cs if not any(c[1] < d[1] for d in cs)]
            if len({c[1] for c in top}) == 1:
                feats.append(top[0][0])
    # control mux PIPs (out/ctlmux.json: LAB line -> control slot) and control ports, where the set bits are set and the
    # cleared bits clear in the file; clock tree: the bits identify the spine segment and the row-clock select, not the
    # clock index, so they are named CLKSPINE / CLKROW (decoder spellings, replayed through the same clock_hop code)
    ctl = json.load(open(os.path.join(OUT, "ctlmux.json")))

    def holds(f):
        fs, fc = replay([f])
        return bool(fs | fc) and fs <= s and all(not bit(rbf, c) for c in fc)
    for (x, y), _f0, _l0 in B.labs():
        byslot = collections.defaultdict(list)
        for k in ctl:
            if k.startswith("_"):
                continue
            line, slot = k.split("|")
            f = ("PIP", f"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I{line}", f"LAB_CONTROL_MUX_X{x}_Y{y}_N0_I{slot}")
            if holds(f):
                byslot[slot].append((f, frozenset(replay([f])[0])))
        # a code inside another's (any slot) is that one's part: LI I7 -> slot 3 (one bit) inside I32 -> slot 2 (cnt_en)
        allc = [c for cs in byslot.values() for c in cs]
        for cs in byslot.values():
            top = [c for c in cs if not any(c[1] < d[1] for d in allc)]
            if len({c[1] for c in top}) == 1:
                feats.append(top[0][0])
        if holds(("CTRL", x, y, 0, "ENA")):
            feats.append(("CTRL", x, y, 0, "ENA"))       # LAB-wide only: no per-register bit
        for port in ("SCLR", "CLRN"):
            for n in range(0, 32, 2):
                if holds(("CTRL", x, y, n, port)):
                    feats.append(("CTRL", x, y, n, port))
    import lutpos as _lp
    for xv in (12, 29):
        for yv in (0, 15):
            if holds(("CLKSPINE", xv, yv)):
                feats.append(("CLKSPINE", xv, yv))
    for xr in (0, 13, 21, 30):
        for yv in sorted(_lp.ROW):
            if holds(("CLKROW", xr, yv)):
                feats.append(("CLKROW", xr, yv))
    dw = any(f[0] == "LUTIN" for f in feats)
    # LE output selects: the second path (+8, byte = LE parity XOR buffer parity: one feature per set byte) and the
    # direct line (+9 at byte LE parity), for LEs in use
    for f in [f for f in feats if f[0] == "LEUSED"]:
        x, y, n = f[1:]
        for cand in [("OSEL2", x, y, n, 0), ("OSEL2", x, y, n, 1), ("OSEL", x, y, n, "direct_line")]:
            fs, _fc = replay([cand])
            if fs and fs <= s:
                feats.append(cand)
    # the bundles: the output path (OUT_LE's, or a D5 block-input line: its select set, the mux's other cells clear) and the
    # clock tree (its set cells set and cleared cells clear where no decoded feature decides them)
    outs = [("OUTPATH", "OUT_LE")] + [("OUTPATH", "D5", ln) for ln in json.load(open(os.path.join(OUT, "d5mux.json")))["select"]]
    for f in outs:
        bs, bc = _outpath(f[1:])
        if bs and all(bit(rbf, c) for c in bs) and all(not bit(rbf, c) for c in bc):
            feats.append(f)
            break
    fs0, fc0 = replay(feats, dw=any(f[0] == "LUTIN" for f in feats))
    ct = {c: v for c, v in _clocktree().items() if c not in fs0 | fc0}
    if ct and any(ct.values()) and all(bit(rbf, c) == v for c, v in ct.items()):
        feats.append(("CLOCKTREE_E2",))
    # the baseline's own D5 driver bits cleared (all but those another decoded feature sets: its own LE reused)
    zneed = _zown() - replay(feats, dw=dw)[0]
    if zneed and zneed <= cl:
        feats.append(("BASELINE_OWN",))
    rs, rc = replay(feats, dw=dw)
    lines = [HEADER, "# decoded (bits2fasm)"] + (["CFG dw"] if dw else []) + [" ".join(map(str, f)) for f in feats]
    # residual against the file's own bits: replay gives v0 (set after clear, as fasm2bits applies them); a SET line
    # where the file has 1 and v0 0, UNSET where a replayed set is 0 in the file (+ CLEAR if the baseline has it), CLEAR
    # where the file has 0 and the baseline 1 that no replayed clear covers
    unset = {c for c in rs if not bit(rbf, c)}
    setl = {c for c in s if c not in rs} | {c for c in rc - rs if bit(rbf, c)}
    clr = {c for c in cl if c not in rc} | {c for c in unset if bit(zero, c)}
    res = {"SET": sorted(setl), "CLEAR": sorted(clr), "UNSET": sorted(unset), "UNCLEAR": []}
    for k, v in res.items():
        lines += [f"{k} {f} {b} {p}" for f, b, p in v]
    per = [t for t in periph.diff(zero, rbf)]
    lines += [f"PERIPH {k} {p} {b} {v}" for k, p, b, v in per]
    counts = {**collections.Counter(f[0] for f in feats),
              **{k: len(v) for k, v in res.items()}, "PERIPH": len(per)}
    return "\n".join(lines) + "\n", counts


def roundtrip(rbf: bytes, dec=None) -> tuple[bool, dict, list]:
    """bits2fasm then fasm2bits: byte-exact?  Returns (equal, counts, differing byte offsets (first 20))."""
    text, counts = bits2fasm(rbf, dec)
    back = fasm2bits(text)
    diff = [o for o in range(min(len(rbf), len(back))) if rbf[o] != back[o]]
    return back == rbf, counts, diff[:20] + ([("len", len(rbf), len(back))] if len(rbf) != len(back) else [])


def certify_fasm(text: str) -> dict:
    """#73, Kepler's condition 3: a FASM file is a list of claims; before the board every feature must pass certify.
    PIPs: certify.Strict.status with the same exemptions certify.strict() makes for a routed design (the clock tree, LAB
    control and output-pin block inputs are "rule"; pin path library PIPs checked at their bits); LE / register features:
    the assembler's measured LE model ("model"); the decoder's clock spellings: "rule"; the output-path and clock-tree
    bundles: "bundle" (as certify.strict, which does not grade them).  Refused: any raw bit line (SET /
    CLEAR / UNSET: bits no feature explains), a periphery that is not exactly the assembler's E2 entry, an unknown
    feature.  This does not replace the design-level checks (certify.strict's constant-input rule, the Quartus
    cross-check, the gate): it is the per-feature half.  Returns {"certified", "counts", "refused": [(line, reason)]}."""
    import re as _re
    import certify as C
    import switchmodel as S
    try:
        feats, s_, c_, us, uc, dw, per = parse(as_v1(text))
    except ValueError as ex:                             # Kepler on #73 (2026-12-25): an unknown CFG value is refused
        return {"certified": False, "counts": {}, "refused": [("CFG", f"not: {ex}")], "config": None}
    m = S.Model()
    st = C.Strict(m)
    lib = json.load(open(os.path.join(OUT, "iopaths.json")))
    libhops = {(a, b) for k in ("input", "output") for p in lib[k].values() for a, b in zip(p, p[1:])}
    counts, refused = collections.Counter(), []
    # Kepler on #73 (2026-12-25, item 2): conflicts between features are refused.  At most one PIP per target wire (two
    # codes OR-ed into one mux are a selection no certificate describes), at most one of each LE feature per LE: keyed
    # by (kind, x, y, n), plus the port for LUTIN / CTRL and the buffer parity for OSEL2 (an LE may drive both second-path
    # buffers: cnt_en X5 Y11 N28); identical lines are one feature
    feats = list(dict.fromkeys(feats))
    slot, seen = {}, collections.defaultdict(list)
    for f in feats:
        k = f[0]
        if k == "PIP":
            seen[("PIP", f[2])].append(f)
        elif k in ("LUT", "OSEL", "FFPAIR", "LEUSED", "LEFEEDBACK", "CARRYIN"):
            seen[(k,) + f[1:4]].append(f)
        elif k == "LUTIN":
            seen[(k,) + f[2:6]].append(f)
        elif k in ("CTRL", "OSEL2"):
            seen[(k,) + f[1:5]].append(f)
        elif k in ("CLKDIRECT", "CLKSPINE", "CLKROW", "OUTPATH", "CLOCKTREE_E2", "BASELINE_OWN"):
            seen[(k,) + (f[1:3] if k != "OUTPATH" else ())].append(f)
    for key, fs in seen.items():
        if len(fs) > 1:
            for f in fs:
                refused.append((" ".join(f), f"not: conflicts with {len(fs) - 1} other feature(s) on {' '.join(key)}"))
    for f in feats:
        k = f[0]
        if k != "PIP" and k not in ("CLKSPINE", "CLKROW"):
            # an LE / register feature must be at a position the model covers: replay raises outside it (no such LE or
            # LAB, the hole) and writes no bits where a table has no entry (Kepler item 2, second part)
            try:
                b_s, b_c = replay([f], dw=dw)
            except (ValueError, KeyError, IndexError, TypeError, SystemExit) as ex:
                refused.append((" ".join(f), f"not: outside the model ({type(ex).__name__}: {str(ex)[:60]})"))
                continue
            if not (b_s or b_c):
                refused.append((" ".join(f), "not: the model writes no bits for it here"))
                continue
        if k == "PIP":
            u, v = f[1], f[2]
            io = _re.search(r"_X(\d+)_Y(\d+)_", v)
            if (C.kind(u), C.kind(v)) in C.OTHER or (C.kind(v) == "BLOCK_INPUT_MUX" and io and
                                                     (int(io[2]) in (0, 29) or int(io[1]) in (0, 41))):
                counts["rule"] += 1
                continue
            r = st.status(u, v)
            counts["unmeasured" if r == "not measured" else r] += 1
            if r.startswith("not"):
                refused.append((" ".join(f), r if (u, v) not in libhops else f"{r} (pin path library)"))
        elif k in ("LUT", "LUTIN", "CTRL", "OSEL", "OSEL2", "CLKDIRECT", "FFPAIR", "LEUSED", "LEFEEDBACK", "BASELINE_OWN"):
            counts["model"] += 1
        elif k in ("CLKSPINE", "CLKROW"):
            counts["rule"] += 1
        elif k in ("OUTPATH", "CLOCKTREE_E2"):
            counts["bundle"] += 1                        # the fixed bundles asm.finish writes (certify.strict: not graded)
        else:
            refused.append((" ".join(f), "not: unknown feature"))
    # every raw bit line refuses, UNCLEAR too (Kepler on #73, 2026-12-25, item 1: it was parsed and applied, not checked)
    for name, cells in (("SET", s_), ("CLEAR", c_), ("UNSET", us), ("UNCLEAR", uc)):
        for c in sorted(cells):
            refused.append((f"{name} {c[0]} {c[1]} {c[2]}", "not: a bit no feature explains"))
    if sorted(per) != sorted(_e2()):
        refused.append(("PERIPH", "not: the periphery is not the assembler's E2 entry"))
    return {"certified": not refused, "counts": dict(counts), "refused": refused,
            "config": "dw" if dw else "default"}         # the configuration the features were certified under


def main() -> int:
    a = sys.argv[1:]
    if a and a[0] == "roundtrip":
        import glob
        files = [f for g in a[1:] for f in sorted(glob.glob(g))]
        ok = 0
        for f in files:
            eq, counts, diff = roundtrip(open(f, "rb").read())
            ok += eq
            print(f"{'OK  ' if eq else 'DIFF'} {os.path.basename(f)[:60]}  {counts}" + ("" if eq else f"  bytes {diff}"))
        print(f"round trip: {ok}/{len(files)} byte-exact")
        return 0 if ok == len(files) else 1
    if a and a[0] == "certify":
        r = certify_fasm(open(a[1]).read())
        print(f"{a[1]}: {'CERTIFIED' if r['certified'] else 'REFUSED'} (config: {r['config']})  {r['counts']}  "
              f"refused {len(r['refused'])}")
        for ln, why in r["refused"][:20]:
            print(f"  {ln}: {why}")
        return 0 if r["certified"] else 1
    if a and a[0] == "decode":
        text, counts = bits2fasm(open(a[1], "rb").read(), model_pass="--model" in a)
        if "--v1" not in a:                              # v2 (real FASM syntax) is the default written format
            import fasmv2
            text = fasmv2.to_v2(text)
        dst = a[a.index("-o") + 1] if "-o" in a else a[1].rsplit(".", 1)[0] + ".fasm"
        open(dst, "w").write(text)
        print(f"{a[1]} -> {dst}  {counts}")
        return 0
    data = fasm2bits(open(a[0]).read())
    dst = a[a.index("--rbf") + 1] if "--rbf" in a else a[0].rsplit(".", 1)[0] + ".fasm.rbf"
    open(dst, "wb").write(data)
    print(f"{a[0]} -> {dst} ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

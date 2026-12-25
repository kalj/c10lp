#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#73: a FASM-style feature list between the assembler's decisions and the bitstream (Project X-Ray / Trellis style).

One line per feature, named by Quartus's own wire names (so the existence data and the validation records join on them):
  PIP <u> <v>                          a routing PIP: its feature bits from the switch model (switchmodel / hopfix)
  LUT <x> <y> <n> <mask> <p0> <p1> <p2> <p3>   an LE's LUT mask under the input permutation
  LUTIN <src> <x> <y> <n> <port>       a LUT input select from the die-wide table (out/limux_dw.json)
  CTRL <x> <y> <n> <port>              a register control port (ENA / SCLR / CLRN) through the LAB control mux
  OSEL <x> <y> <n> <which>             an LE output select (direct_line; second-path selects are resolved bits)
  OSEL2 <x> <y> <n> <buffer parity>    an LE's second-path output select
  CLKDIRECT <x> <y>                    a register clocked straight from its LAB's clock buffer
  FFPAIR / LEUSED / LEFEEDBACK <x> <y> <n>   a register's pair select; a placed LE's 'used' and own-feedback bits
  CLKSPINE <x> <y> / CLKROW <x> <y>   decoder spellings of a clock spine segment / row-clock select (the bits do not
                                       carry the clock index; replayed through the same clock_hop code)
  BASELINE_OWN                         the all-zero design's own D5-driver bits, cleared (out/zero_own_bits.json)
  SET <frame> <byte> <plane>           a bit set that no feature above names (yet): the residual, kept exact
  CLEAR <frame> <byte> <plane>         a bit cleared against the baseline that no feature names
  UNSET / UNCLEAR <frame> <byte> <plane>   a bit a replayed feature sets / clears that the final file doesn't
Kepler's conditions (#73): (1) one path: flow/asm.py's finish() writes every bitstream through fasm2bits(); (2) the
round trip is tested against our builds now and against Quartus's builds (decoder side) next; (3) a FASM file is a list
of claims: it carries no certificate, and the board gate still needs certify and the Quartus cross-check.

  fasm.py FASM [--rbf OUT.rbf]         replay a .fasm file to a bitstream
  fasm.py decode RBF [-o OUT.fasm]     a bitstream to a feature list (bits2fasm)
  fasm.py roundtrip GLOB...            bits2fasm then fasm2bits, byte for byte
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
    extra_clear = set()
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
        elif k == "CLKSPINE":
            a.clock_hop("GLOBAL_CLK_H_X0_Y14_N0_I0", f"GLOBAL_CLK_V_X{args[0]}_Y{args[1]}_N0_I0")
        elif k == "CLKROW":
            a.clock_hop("SCLK_TO_ROWCLK_BUF_X0_Y0_N0_I0", f"LAB_CLK_X{args[0]}_Y{args[1]}_N0_I0")
        elif k == "BASELINE_OWN":
            extra_clear |= _zown()
        else:
            raise SystemExit(f"fasm: unknown feature {k}")
    return _norm(a.set), _norm(a.clear) | extra_clear


def parse(text: str) -> tuple[list, set, set, set, set, bool, list]:
    feats, s, c, us, uc, dw, per = [], set(), set(), set(), set(), False, []
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        t = ln.split()
        if t[0] == "PERIPH":
            per.append(tuple(int(x) for x in t[1:5]))
        elif t[0] == "CFG":
            dw = dw or t[1] == "dw"
        elif t[0] in ("SET", "CLEAR", "UNSET", "UNCLEAR"):
            {"SET": s, "CLEAR": c, "UNSET": us, "UNCLEAR": uc}[t[0]].add((int(t[1]), int(t[2]), int(t[3])))
        else:
            feats.append(tuple(t))
    return feats, s, c, us, uc, dw, per


def fasm2bits(text: str) -> bytes:
    """A .fasm text to the bitstream: the replayed features plus the residual, onto the baseline, then the periphery
    entry, as asm.finish() writes it."""
    import periph
    import reroute
    feats, s, c, us, uc, dw, per = parse(text)
    rs, rc = replay(feats, dw)
    final_set = (rs - us) | s
    final_clear = (rc - uc) | c
    zero = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    data, _ = reroute.flip(zero, final_clear, final_set)
    return periph.apply(data, per)


def bits2fasm(rbf: bytes, dec=None) -> tuple[str, dict]:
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
    for (x, y), _f0, _l0 in B.labs():
        for n in range(0, 32, 2):
            cells = lutpos.predict(x, y, n, (0, 1, 2, 3))
            on = [c for c in _norm(set(cells)) if c in s]
            if on:
                mask = sum(1 << i for i, c in enumerate(cells) if _norm({c}) <= s)
                feats.append(("LUT", x, y, n, mask, 0, 1, 2, 3))
    # LE-level features: claimed where every bit the feature writes is set in the file
    for (x, y), _f0, _l0 in B.labs():
        lab = [("CLKDIRECT", x, y)] + [(k, x, y, n) for n in range(0, 32, 2) for k in ("LEUSED", "LEFEEDBACK", "FFPAIR")]
        for f in lab:
            fs, _fc = replay([f])
            if fs and fs <= s:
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

    def bit(buf, c):
        return buf[32 + c[0] * 255 + c[1]] >> c[2] & 1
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
    if _zown() <= cl:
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
    if a and a[0] == "decode":
        text, counts = bits2fasm(open(a[1], "rb").read())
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

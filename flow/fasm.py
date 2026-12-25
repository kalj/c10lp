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
  BASELINE_OWN                         the all-zero design's own D5-driver bits, cleared (out/zero_own_bits.json)
  SET <frame> <byte> <plane>           a bit set that no feature above names (yet): the residual, kept exact
  CLEAR <frame> <byte> <plane>         a bit cleared against the baseline that no feature names
  UNSET / UNCLEAR <frame> <byte> <plane>   a bit a replayed feature sets / clears that the final file doesn't
Kepler's conditions (#73): (1) one path: flow/asm.py's finish() writes every bitstream through fasm2bits(); (2) the
round trip is tested against our builds now and against Quartus's builds (decoder side) next; (3) a FASM file is a list
of claims: it carries no certificate, and the board gate still needs certify and the Quartus cross-check.

  fasm.py RBF_FASM [--rbf OUT.rbf]     replay a .fasm file to a bitstream
"""
from __future__ import annotations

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
    if a.dw is not None:
        lines.insert(1, "CFG dw")
    return "\n".join(lines) + "\n"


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
        elif k == "BASELINE_OWN":
            extra_clear |= _zown()
        else:
            raise SystemExit(f"fasm: unknown feature {k}")
    return _norm(a.set), _norm(a.clear) | extra_clear


def parse(text: str) -> tuple[list, set, set, set, set, bool]:
    feats, s, c, us, uc, dw = [], set(), set(), set(), set(), False
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        t = ln.split()
        if t[0] == "CFG":
            dw = dw or t[1] == "dw"
        elif t[0] in ("SET", "CLEAR", "UNSET", "UNCLEAR"):
            {"SET": s, "CLEAR": c, "UNSET": us, "UNCLEAR": uc}[t[0]].add((int(t[1]), int(t[2]), int(t[3])))
        else:
            feats.append(tuple(t))
    return feats, s, c, us, uc, dw


def fasm2bits(text: str) -> bytes:
    """A .fasm text to the bitstream: the replayed features plus the residual, onto the baseline, then the periphery
    entry, as asm.finish() writes it."""
    import periph
    import reroute
    feats, s, c, us, uc, dw = parse(text)
    rs, rc = replay(feats, dw)
    final_set = (rs - us) | s
    final_clear = (rc - uc) | c
    zero = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    data, _ = reroute.flip(zero, final_clear, final_set)
    return periph.apply(data, [tuple(x) for x in json.load(open(os.path.join(HERE, "data", "io_tile.json")))["clock_input_E2"]["changes"]])


def main() -> int:
    a = sys.argv[1:]
    data = fasm2bits(open(a[0]).read())
    dst = a[a.index("--rbf") + 1] if "--rbf" in a else a[0].rsplit(".", 1)[0] + ".fasm.rbf"
    open(dst, "wb").write(data)
    print(f"{a[0]} -> {dst} ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

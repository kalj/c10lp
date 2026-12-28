#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#73 v2: our feature list in real FASM syntax (Project X-Ray / F4PGA style), a renaming of flow/fasm.py's v1 features.

Naming (Kepler on #73, 2026-12-26; the naming scheme is Karl's and Tycho's choice, so v1 stays the default):
  PIP u v                     -> <v>.<u>                          (destination.source, Quartus names kept whole)
  LUT x y n mask p0..p3       -> LAB_X<x>_Y<y>.LE<n>.LUT.INIT[15:0] = 16'h<mask>
                                 LAB_X<x>_Y<y>.LE<n>.LUT.PERM[7:0] = 8'b<p3 p2 p1 p0, 2 bits each>
  LUTIN src x y n port        -> LAB_X<x>_Y<y>.LE<n>.<port>.<src>
  CTRL x y n port             -> LAB_X<x>_Y<y>.LE<n>.CTRL.<port>
  OSEL x y n direct_line      -> LAB_X<x>_Y<y>.LE<n>.OSEL.DIRECT_LINE
  OSEL2 x y n p               -> LAB_X<x>_Y<y>.LE<n>.OSEL.SECOND_PATH<p>
  FFPAIR / LEUSED / LEFEEDBACK x y n -> LAB_X<x>_Y<y>.LE<n>.FFPAIR / .USED / .FEEDBACK
  CARRYIN x y n -> LAB_X<x>_Y<y>.LE<n>.CIN.CHAIN (F1, #98)
  CLKDIRECT x y               -> LAB_X<x>_Y<y>.CLKDIRECT
  CLKSPINE x y / CLKROW x y   -> CLOCK.SPINE_X<x>_Y<y> / CLOCK.ROW_X<x>_Y<y>
  CLOCKTREE_E2                -> CLOCK.TREE_E2
  OUTPATH OUT_LE / D5 <l>     -> OUTPATH.OUT_LE / OUTPATH.D5_LINE<l>
  BASELINE_OWN                -> BASELINE.OWN
  CFG dw                      -> CFG.DW
  SET / CLEAR / UNSET / UNCLEAR f b p -> RAW.SET_F<f>_B<b>_P<p> (etc.)
  PERIPH k p b v              -> PERIPH.F<k>_B<p>_P<b> = 1'b<v>
Nothing that changes bits is an annotation ({...} is accepted and ignored: comments and provenance only); a feature under
a prefix this module doesn't know is an error (certify refuses it), as an unknown v1 keyword is.

  fasmv2.py to-v2 V1.fasm [-o V2.fasm]    fasmv2.py to-v1 V2.fasm [-o V1.fasm]
"""
from __future__ import annotations

import re
import sys

HEADER = "# c10lp fasm v2 (#73, FASM syntax)"
_LE = re.compile(r"^LAB_X(\d+)_Y(\d+)\.LE(\d+)\.(.+)$")
_LAB = re.compile(r"^LAB_X(\d+)_Y(\d+)\.(CLKDIRECT)$")
_XY = re.compile(r"^X(\d+)_Y(\d+)$")
_RAW = re.compile(r"^(SET|CLEAR|UNSET|UNCLEAR)_F(\d+)_B(\d+)_P(\d+)$")
_PER = re.compile(r"^F(\d+)_B(\d+)_P(\d+)$")
PORTS = ("DATAA", "DATAB", "DATAC", "DATAD")


def feature_lines(f: tuple) -> list[str]:
    """One v1 feature tuple (fasm.parse's) -> its v2 line(s)."""
    k, a = f[0], [str(x) for x in f[1:]]
    lab = lambda: f"LAB_X{a[0]}_Y{a[1]}"
    if k == "PIP":
        return [f"{a[1]}.{a[0]}"]
    if k == "LUT":
        perm = "".join(format(int(p), "02b") for p in reversed(a[4:8]))
        return [f"{lab()}.LE{a[2]}.LUT.INIT[15:0] = 16'h{int(a[3]):04X}", f"{lab()}.LE{a[2]}.LUT.PERM[7:0] = 8'b{perm}"]
    if k == "LUTIN":
        return [f"LAB_X{a[1]}_Y{a[2]}.LE{a[3]}.{a[4]}.{a[0]}"]
    if k == "CTRL":
        return [f"{lab()}.LE{a[2]}.CTRL.{a[3]}"]
    if k == "OSEL":
        return [f"{lab()}.LE{a[2]}.OSEL.{a[3].upper()}"]
    if k == "OSEL2":
        return [f"{lab()}.LE{a[2]}.OSEL.SECOND_PATH{a[3]}"]
    if k == "CARRYIN":                               # F1 (#98): names from the EP4CE22 proposal (#86)
        return [f"{lab()}.LE{a[2]}.CIN.CHAIN"]
    if k in ("FFPAIR", "LEUSED", "LEFEEDBACK"):
        return [f"{lab()}.LE{a[2]}.{ {'FFPAIR': 'FFPAIR', 'LEUSED': 'USED', 'LEFEEDBACK': 'FEEDBACK'}[k] }"]
    if k == "CLKDIRECT":
        return [f"{lab()}.CLKDIRECT"]
    if k in ("CLKSPINE", "CLKROW"):
        return [f"CLOCK.{k[3:]}_X{a[0]}_Y{a[1]}"]
    if k == "CLOCKTREE_E2":
        return ["CLOCK.TREE_E2"]
    if k == "OUTPATH":
        return ["OUTPATH.OUT_LE"] if a[0] == "OUT_LE" else [f"OUTPATH.D5_LINE{a[1]}"]
    if k == "BASELINE_OWN":
        return ["BASELINE.OWN"]
    raise ValueError(f"fasmv2: no v2 name for feature {f}")


def to_v2(v1: str) -> str:
    import c10lp_fasm as fasm
    feats, s, c, us, uc, dw, per = fasm.parse(v1)
    out = [HEADER] + (["CFG.DW"] if dw else [])
    for f in feats:
        out += feature_lines(f)
    for name, cells in (("SET", s), ("CLEAR", c), ("UNSET", us), ("UNCLEAR", uc)):
        out += [f"RAW.{name}_F{f_}_B{b}_P{p}" for f_, b, p in sorted(cells)]
    out += [f"PERIPH.F{k}_B{p}_P{b} = 1'b{v}" for k, p, b, v in per]
    return "\n".join(out) + "\n"


def _value(v: str) -> int:
    m = re.fullmatch(r"(\d+)'([bhd])([0-9A-Fa-f_]+)", v.strip())
    if not m:
        raise ValueError(f"fasmv2: bad value {v!r}")
    return int(m[3].replace("_", ""), {"b": 2, "h": 16, "d": 10}[m[2]])


def to_v1(v2: str) -> str:
    """A v2 text -> the equivalent v1 text (so fasm2bits / certify_fasm apply unchanged: one path).  Raises on any
    feature it can't name back (an unknown prefix, a malformed name)."""
    import c10lp_fasm as fasm
    out, luts = [fasm.HEADER], {}
    for ln in v2.splitlines():
        ln = re.sub(r"\{.*\}", "", ln.split("#", 1)[0]).strip()      # annotations / comments: never bits
        if not ln:
            continue
        name, _, val = (x.strip() for x in ln.partition("="))
        pre, _, rest = name.partition(".")
        if pre == "CFG":
            if rest != "DW":
                raise ValueError(f"fasmv2: unknown CFG {rest}")
            out.insert(1, "CFG dw")
        elif pre == "RAW":
            m = _RAW.match(rest)
            if not m:
                raise ValueError(f"fasmv2: bad RAW feature {rest}")
            out.append(f"{m[1]} {m[2]} {m[3]} {m[4]}")
        elif pre == "PERIPH":
            m = _PER.match(rest)
            if not m:
                raise ValueError(f"fasmv2: bad PERIPH feature {rest}")
            out.append(f"PERIPH {m[1]} {m[2]} {m[3]} {_value(val) if val else 1}")
        elif pre == "CLOCK":
            if rest == "TREE_E2":
                out.append("CLOCKTREE_E2")
            else:
                kind, _, xy = rest.partition("_")
                m = _XY.match(xy)
                if kind not in ("SPINE", "ROW") or not m:
                    raise ValueError(f"fasmv2: bad CLOCK feature {rest}")
                out.append(f"CLK{kind} {m[1]} {m[2]}")
        elif pre == "OUTPATH":
            out.append("OUTPATH OUT_LE" if rest == "OUT_LE" else f"OUTPATH D5 {rest[len('D5_LINE'):]}" if rest.startswith("D5_LINE")
                       else (_ for _ in ()).throw(ValueError(f"fasmv2: bad OUTPATH {rest}")))
        elif pre == "BASELINE":
            if rest != "OWN":
                raise ValueError(f"fasmv2: bad BASELINE {rest}")
            out.append("BASELINE_OWN")
        elif _LAB.match(name):
            m = _LAB.match(name)
            out.append(f"CLKDIRECT {m[1]} {m[2]}")
        elif _LE.match(name):
            x, y, n, f = _LE.match(name).groups()
            if f.startswith("LUT.INIT[15:0]"):
                luts.setdefault((x, y, n), {})
                if "init" in luts[(x, y, n)]:
                    raise ValueError(f"fasmv2: LE {x},{y},{n}: LUT INIT given twice (Kepler #73 item 3)")
                luts[(x, y, n)]["init"] = _value(val)
            elif f.startswith("LUT.PERM[7:0]"):
                pv = _value(val)
                luts.setdefault((x, y, n), {})
                if "perm" in luts[(x, y, n)]:
                    raise ValueError(f"fasmv2: LE {x},{y},{n}: LUT PERM given twice (Kepler #73 item 3)")
                luts[(x, y, n)]["perm"] = [(pv >> (2 * i)) & 3 for i in range(4)]
            elif f.startswith("CTRL."):
                out.append(f"CTRL {x} {y} {n} {f[5:]}")
            elif f == "OSEL.DIRECT_LINE":
                out.append(f"OSEL {x} {y} {n} direct_line")
            elif f.startswith("OSEL.SECOND_PATH"):
                out.append(f"OSEL2 {x} {y} {n} {f[len('OSEL.SECOND_PATH'):]}")
            elif f == "CIN.CHAIN":
                out.append(f"CARRYIN {x} {y} {n}")
            elif f in ("FFPAIR", "USED", "FEEDBACK"):
                out.append(f"{ {'FFPAIR': 'FFPAIR', 'USED': 'LEUSED', 'FEEDBACK': 'LEFEEDBACK'}[f] } {x} {y} {n}")
            elif f.split(".", 1)[0] in PORTS and "." in f:
                port, src = f.split(".", 1)
                out.append(f"LUTIN {src} {x} {y} {n} {port}")
            else:
                raise ValueError(f"fasmv2: unknown LE feature {f}")
        elif re.fullmatch(r"[A-Z0-9_]+_X\d+_Y\d+_N\d+_I\d+\.[A-Z0-9_]+_X\d+_Y\d+_N\d+_I\d+", name):
            v, u = name.split(".")
            out.append(f"PIP {u} {v}")
        else:
            raise ValueError(f"fasmv2: unknown feature {name}")
    for (x, y, n), d in luts.items():
        if "init" not in d or "perm" not in d:
            raise ValueError(f"fasmv2: LE {x},{y},{n}: LUT INIT and PERM must both be given")
        out.append(f"LUT {x} {y} {n} {d['init']} " + " ".join(map(str, d["perm"])))
    return "\n".join(out) + "\n"


def main() -> int:
    a = sys.argv[1:]
    conv = {"to-v2": to_v2, "to-v1": to_v1}[a[0]]
    text = conv(open(a[1]).read())
    if "-o" in a:
        open(a[a.index("-o") + 1], "w").write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.path[:0] = [__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))), d) for d in ("lib", "flow", "mapping", "nextpnr")]
    sys.exit(main())

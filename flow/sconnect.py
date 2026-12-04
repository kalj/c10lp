#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Decoder (goal C, R5), step 3: the circuit's connectivity read back from the bitstream, against the design's.

From the decoded switches (flow/sdecode.py), every LUT input is traced back to what drives it: its LUT-input mux
(a LAB line or an LE's local line), the LAB line's switch, and on through the routing to an LE buffer (an LE's
output) or a pin path.  The same is read from nextpnr's routed design (each net's driver, and the LUT-input
permutation pips that say which physical input it enters).  Every physical LUT input must have the same source LE
(or pin) in both.

  sconnect.py TOP [RBF]          (default RBF: out/ypnr_TOP.rbf)
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N(\d+)_I(\d+)$")


def design_inputs(top: str) -> dict:
    """(x, y, LE n, physical input i) -> ('le', x, y, m) or ('pin', name), from the routed nextpnr design."""
    r = json.load(open(os.path.join(OUT, f"npnr_{top}_routed.json")))
    mod = next(iter(r["modules"].values()))
    drv = {}
    for name, c in mod["cells"].items():
        bel = c.get("attributes", {}).get("NEXTPNR_BEL", "")
        m = re.match(r"X(\d+)Y(\d+)/LE(\d+)_(LUT|FF)$", bel)
        for port, bits in c["connections"].items():
            if c["port_directions"].get(port) == "output":
                for b in bits:
                    if m:
                        drv[b] = ("le", int(m[1]), int(m[2]), int(m[3]))
                    elif c["type"] == "IBUF":
                        drv[b] = ("pin", name)
    out = {}
    for _n, net in mod["netnames"].items():
        rt = net.get("attributes", {}).get("ROUTING", "")
        for pm in re.finditer(r"X(\d+)Y(\d+)/LE(\d+)_L\d/LE\d+_IN(\d)", rt):
            src = drv.get(net["bits"][0])
            if src:
                out[(int(pm[1]), int(pm[2]), int(pm[3]), int(pm[4]))] = src
    return out


def decoded_inputs(rbf: bytes) -> dict:
    import sdecode as SD
    d = SD.Decoder()
    r = d.decode(rbf)
    back = {}                                            # wire -> its source wire (real routing switches only)
    for (u, v) in r["switches"]:
        if isinstance(u, str):
            back[v] = u
    out = {}
    for (k, _dst) in r["switches"]:
        if isinstance(k, tuple) and k[0] == "feedback":  # the register's own output, hard-wired to input 0
            _t, x, y, n = k
            out[(x, y, n // 2, 0)] = ("le", x, y, n // 2)
        if isinstance(k, tuple) and k[0] == "lutin":
            _t, x, y, n, inp, kind, src = k
            if kind == "LL":                             # an LE's local line: that LE, in this LAB
                out[(x, y, n // 2, int(inp))] = ("le", x, y, int(src))
                continue
            w = f"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I{src}"
            seen = set()
            while w in back and w not in seen:
                seen.add(w)
                w = back[w]
            m = NODE.match(w)
            if m and m[1] == "LE_BUFFER":
                out[(x, y, n // 2, int(inp))] = ("le", int(m[2]), int(m[3]), int(m[5]) // 2)
            elif w.startswith(("IO_DATAIN", "IOIBUF", "IOPAD")) or (m and m[1] in ("C16", "R24") and int(m[3]) <= 1):
                out[(x, y, n // 2, int(inp))] = ("pin", w)
            else:
                out[(x, y, n // 2, int(inp))] = ("unresolved", w)
    return out


def main() -> int:
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    top = a[0]
    rbf = open(a[1] if len(a) > 1 else os.path.join(OUT, f"ypnr_{top}.rbf"), "rb").read()
    os.chdir(HERE)
    want, got = design_inputs(top), decoded_inputs(rbf)
    same = sum(1 for k, v in want.items() if k in got and (got[k][0] == v[0] == "pin" or got[k] == v))
    print(f"{top}: {len(want)} LUT inputs in the routed design, {len(got)} decoded; same source: {same}")
    for k in sorted(want):
        g = got.get(k)
        if not (g and (g[0] == want[k][0] == "pin" or g == want[k])):
            print(f"  LE X{k[0]}Y{k[1]} N{2 * k[2]} input {k[3]}: design {want[k]}, decoded {g}")
    for k in sorted(set(got) - set(want))[:8]:
        print(f"  decoded only: LE X{k[0]}Y{k[1]} N{2 * k[2]} input {k[3]}: {got[k]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

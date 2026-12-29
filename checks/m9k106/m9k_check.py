#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106 (F2): a design's block memories in FASM against its synthesis netlist.  Independent track: reads
docs/FASM_NAMES.md's M9K names and Yosys's JSON; imports nothing from the main flow, knows no bit position.

  m9k_check.py DESIGN.fasm NETLIST.json [--place CELL=M9K_X13_Y10 ...] [--json]

Memories are the netlist's cells whose type is in KNOWN (below).  A cell is matched to a block by --place, else by
equal contents.  Rules (exit 1 on any finding but R3):
  C2 contents
    R1 memory-block   a memory with no block, a used block with no memory, two memories on one block
    R2 contents       a contents bit of the block differs from the source's (first addresses listed); bits beyond
                      the memory's width * depth must be 0
    R3 x in source    init bits that are x in the source: counted with the value the FASM gives them (not an error:
                      the certificate must state what it assumed)
    R4 size           the block's WIDTH / DEPTH features are not the memory's
  C3 mode
    M1 mode           a mode feature the cell does not call for, or one it calls for that is missing
    M2 unknown        a memory cell type or parameter value with no entry in KNOWN: refused, never skipped
    M3 unknown name   an M9K_ feature this checker does not know (a new name must be added here before it can pass)
  C4 ports
    E10 pin           a pin the netlist connects to a signal has no source in the FASM, or an open / constant pin has one
    E11 two sources   a pin with two sources
    E12 open address  an address pin the netlist ties to 0 is left open (an open input reads 1: data/m9k_mode.json's
                      silicon note); a pin tied to x is reported the same way
    E13 clock         a used port without a clock source
The routes' bit codes are not checked here (they are PIPs: the strict table and the corpus sweep)."""
from __future__ import annotations

import collections
import json
import re
import sys

# cell type -> what it is.  width / abits come from the port widths.  Written from yosys/c10lp_m9k_bb.v's port list
# (the interface, not the mapping) and docs/FASM_NAMES.md.  RAM types are added when their primitives exist.
KNOWN = {
    "C10LP_M9K_ROM": {"mode": "ROM", "port": "A", "clk": "PORT_R_CLK", "addr": "PORT_R_ADDR", "dout": "PORT_R_RD_DATA",
                      "params": {"INIT"}},
}
WIDTHS = (1, 2, 4, 9, 18, 36)
PIN = re.compile(r"(ADDR|DATA)(\d+)$|(WE|RE|CLK|ENA)$")


def parse_fasm(path):
    blocks = collections.defaultdict(lambda: {"init": None, "feat": set(), "pins": collections.defaultdict(list),
                                              "unknown": []})
    raw = 0
    for line in open(path):
        line = line.split("#")[0].strip()
        if not line:
            continue
        if line.startswith("RAW."):
            raw += 1
            continue
        m = re.match(r"(M9K_X\d+_Y\d+)\.(.*)$", line)
        if not m:
            continue
        b, rest = blocks[m[1]], m[2]
        mi = re.match(r"INIT\[9215:0\]\s*=\s*9216'h([0-9a-fA-F_]+)$", rest)
        mp = re.match(r"PORT_([AB])\.([A-Z]+\d*)\.(.+)$", rest)
        if mi:
            b["init"] = int(mi[1].replace("_", ""), 16)
        elif re.fullmatch(r"PORT_[AB]\.(WIDTH\.X\d+|DEPTH\.D\d+)|DOUT\d+\.REGISTERED|MODE\.(ROM|SP|SDP)|RDW\.(NEW|OLD)_DATA", rest):
            b["feat"].add(rest)
        elif mp and PIN.match(mp[2]):
            b["pins"][(mp[1], mp[2])].append(mp[3])
        else:
            b["unknown"].append(rest)
    return blocks, raw


def memories(netlist, top=None):
    mods = netlist["modules"]
    m = mods[top] if top else next(v for v in mods.values() if not v.get("attributes", {}).get("blackbox"))
    out, unknown = {}, []
    for name, c in m["cells"].items():
        t = c["type"]
        if "M9K" not in t and "$mem" not in t:
            continue
        if t not in KNOWN:
            unknown.append(f"{name}: cell type {t}")
            continue
        k = KNOWN[t]
        extra = set(c.get("parameters", {})) - k["params"]
        if extra:
            unknown.append(f"{name}: parameter(s) {sorted(extra)} of {t}")
            continue
        con = c["connections"]
        w, ab = len(con[k["dout"]]), len(con[k["addr"]])
        init = c["parameters"].get("INIT", "")
        init = init if isinstance(init, str) else format(init, "b")
        out[name] = {"mode": k["mode"], "port": k["port"], "width": w, "abits": ab, "depth": 1 << ab,
                     "init": init.rjust(w << ab, "0")[-(w << ab):],            # MSB first, as Yosys writes it
                     "pins": {**{f"ADDR{i}": b for i, b in enumerate(con[k["addr"]])}, "CLK": con[k["clk"]][0]}}
    return out, unknown


def check(blocks, raw, mems, unknown, place=None):
    f = []
    place = dict(place or {})
    for u in unknown:
        f.append(("M2", u + ": no entry, refused"))
    vals = {}
    for n, m in mems.items():
        s = m["init"]
        vals[n] = (int(s.replace("x", "0").replace("z", "0"), 2), int("".join("1" if ch in "xz" else "0" for ch in s), 2))
    used = {b for b, e in blocks.items() if e["init"] is not None or e["feat"] or e["pins"]}
    free = set(used) - set(place.values())
    for n in mems:
        if n in place:
            continue
        v, xm = vals[n]
        c = [b for b in sorted(free) if blocks[b]["init"] is not None and (blocks[b]["init"] & ~xm) == v]
        if c:
            place[n] = c[0]
            free.discard(c[0])
    cnt = collections.Counter(place.values())
    for b, k in cnt.items():
        if k > 1:
            f.append(("R1", f"{b}: {k} memories on one block"))
    for n in mems:
        if n not in place:
            f.append(("R1", f"memory {n}: no block with its contents"))
    for b in sorted(used - set(place.values())):
        f.append(("R1", f"{b}: a used block that is no memory of the netlist"))
    xbits = 0
    for n, b in sorted(place.items()):
        if n not in mems or b not in blocks:
            f.append(("R1", f"--place {n}={b}: no such memory or block"))
            continue
        m, e = mems[n], blocks[b]
        v, xm = vals[n]
        w, d = m["width"], m["depth"]
        if w not in WIDTHS or w * d > 9216:
            f.append(("M2", f"{n}: {w} x {d} is no single-block layout, refused"))
            continue
        got = e["init"] or 0
        dif = (got ^ v) & ~xm
        if dif:
            bits = [k for k in range(9216) if (dif >> k) & 1]
            f.append(("R2", f"{b} ({n}): {len(bits)} contents bit(s) differ; first at address {bits[0] // w} bit {bits[0] % w}"
                            + ("" if bits[0] < w * d else " (beyond the memory: must be 0)")))
        xbits += bin(xm).count("1")
        want = {f"PORT_{m['port']}.WIDTH.X{w}", f"PORT_{m['port']}.DEPTH.D{d}", f"MODE.{m['mode']}"}
        size = {x for x in e["feat"] | want if ".WIDTH." in x or ".DEPTH." in x}
        for x in sorted((e["feat"] ^ want) & size):
            f.append(("R4", f"{b} ({n}): {x} {'missing' if x in want else 'set, not the memory size'}"))
        for x in sorted((e["feat"] ^ want) - size):
            f.append(("M1", f"{b} ({n}): {x} {'missing' if x in want else 'set, not called for'}"))
        for x in e["unknown"]:
            f.append(("M3", f"{b}: unknown feature {x}"))
        for (port, pin), srcs in sorted(e["pins"].items()):
            if len(srcs) > 1:
                f.append(("E11", f"{b}: PORT_{port}.{pin} has {len(srcs)} sources ({', '.join(sorted(srcs))})"))
            if port != m["port"] or pin not in m["pins"]:
                f.append(("E10", f"{b}: PORT_{port}.{pin} has a source; the netlist has no such pin"))
        for pin, net in sorted(m["pins"].items()):
            has = bool(e["pins"].get((m["port"], pin)))
            if isinstance(net, int):
                if not has:
                    f.append(("E13" if pin == "CLK" else "E10", f"{b} ({n}): {pin} is connected in the netlist and has no source"))
            elif pin == "CLK":
                f.append(("E13", f"{b} ({n}): the clock is the constant {net}"))
            elif has:
                f.append(("E10", f"{b} ({n}): {pin} is the constant {net} in the netlist and has a source"))
            elif net != "1":
                f.append(("E12", f"{b} ({n}): {pin} is tied to {net} and left open (an open input reads 1)"))
    return f, {"memories": len(mems), "blocks used": len(used), "x bits in the source (R3)": xbits, "RAW lines": raw}


def main() -> int:
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__)
        return 2
    blocks, raw = parse_fasm(a[0])
    mems, unknown = memories(json.load(open(a[1])))
    place = dict(x.split("=", 1) for i, x in enumerate(a) if i and a[i - 1] == "--place")
    f, info = check(blocks, raw, mems, unknown, place)
    if "--json" in a:
        print(json.dumps({"info": info, "findings": f}, indent=1))
    else:
        print(info)
        for r, t in f:
            print(r, t)
        print(f"{len(f)} finding(s)")
    return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main())

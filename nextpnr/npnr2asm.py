#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""nextpnr-himbaechel (c10lp uarch) result -> our route description -> asm.py -> RBF.

Reads the routed netlist (--write) and the sidecar of c10lp_netlist.py.  Placement: each LUT4 cell's bel
X<x>Y<y>/LE<n>_LUT is LE slot N = 2n.  Routing: each net's ROUTING attribute lists (wire, pip "tile/DST/SRC",
strength); walking back from every sink gives that sink's path in chip-database wires, translated to our node names:
  BUF<b> -> LE_BUFFER   LL<n> -> LOCAL_LINE   LINE<k> -> LOCAL_INTERCONNECT   NBW/NBE<b> -> the neighbour's LE_BUFFER
  R4_<w>_<k> at column x -> R4 wire of index w starting at column x - k
  C4_<w>_<a>_<r> at (x, y) -> C4 wire of index w starting at (x - a, y - r)
and the permutation pseudo-pip LE<n>_IN<i> -> LE<n>_L<j> gives the physical input i of logical LUT pin j.  The pin
paths (c10lp_netlist.py --io; the database's PW_<node> wires, from out/iopaths.json) map to their nodes: an input's
route from IO_DATAIN to the LAB line, the output's from the LE buffer to D5's I/O block.  The clock net (GCLK), and the output pin without
--io, are left to ypnr.emit, as in our own flow, which then assembles and writes
out/ypnr_TOP.{rcf,rbf,v} and out/ypnr_TOP_locs.qsf (for flow/ycheck.py --fresh).

  npnr2asm.py ROUTED.json SIDECAR.json TOP
"""
from __future__ import annotations

import collections
import functools
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import asm  # noqa: E402
import rcfforce as F  # noqa: E402
import switchmodel as S  # noqa: E402
import tablefp  # noqa: E402
import ypnr  # noqa: E402

OUT = os.path.join(HERE, "out")
INV = {v: k for k, v in asm.PHYS.items()}                # physical input -> .rcf port name
TW = re.compile(r"X(\d+)Y(\d+)/([\w-]+)$")
CTL = {"ENA": ("ena", 2, "ENA"), "ACLR": ("clrn", 0, "CLRN"), "SCLR": ("sclr", 2, "SCLR")}   # LAB control wire -> (design key, slot, .rcf port)


def node(x: int, y: int, w: str):
    """Our node name for chip-database tile wire w at (x, y), or None for LE-internal wires."""
    m = re.match(r"(BUF|NBW|NBE)(\d+)$", w)
    if m:
        dx = {"BUF": 0, "NBW": -1, "NBE": 1}[m[1]]
        return f"LE_BUFFER_X{x + dx}_Y{y}_N0_I{m[2]}"
    m = re.match(r"IL_(\d+)_(\d+)_(\d+)$", w)            # pin path library: a LAB line
    if m:
        return f"LOCAL_INTERCONNECT_X{m[1]}_Y{m[2]}_N0_I{m[3]}"
    if w.startswith("PW_"):                              # a pin path's wire, named after its node
        return w[3:]
    m = re.match(r"Q(\d)$", w)                           # M8: an M9K tile's data output / own lines
    if m:                                                # (M10: in the multiplier columns X18 / X34 its DSP_BUFFER)
        return f"DSP_BUFFER_X{x}_Y{y}_N0_I{m[1]}" if x in (18, 34) else f"M4K_BUFFER_X{x}_Y{y}_N0_I{m[1]}"
    m = re.match(r"RQ(\d+)$", w)                          # #106: a RAM's read data, port B's buffers
    if m:
        import m9kblock
        return f"M4K_BUFFER_X{x}_Y{y}_N0_I{m9kblock.buffer_of('ram', int(m[1]))}"
    m = re.match(r"DL(\d+)$", w)                         # M10: a multiplier column's own lines
    if m:
        return f"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I{m[1]}"
    m = re.match(r"ML(\d+)$", w)
    if m:
        return f"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I{m[1]}"
    m = re.match(r"LL(\d+)$", w)
    if m:
        return f"LOCAL_LINE_X{x}_Y{y}_N0_I{m[1]}"
    m = re.match(r"LINE(\d+)$", w)
    if m:
        return f"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I{m[1]}"
    m = re.match(r"R4_(\d+)_(-?\d+)$", w)
    if m:
        return f"R4_X{x - int(m[2])}_Y{y}_N0_I{m[1]}"
    m = re.match(r"C4_(\d+)_(\d+)_(-?\d+)$", w)
    if m:
        return f"C4_X{x - int(m[2])}_Y{y - int(m[3])}_N0_I{m[1]}"
    m = re.match(r"R24_(\d+)_(-?\d+)$", w)                 # M9: long wires
    if m:
        return f"R24_X{x - int(m[2])}_Y{y}_N0_I{m[1]}"
    m = re.match(r"C16_(\d+)_(\d+)_(-?\d+)$", w)
    if m:
        return f"C16_X{x - int(m[2])}_Y{y - int(m[3])}_N0_I{m[1]}"
    return None


def trim_pad(path):
    """An input pin's route from its IO_DATAIN on (the pad and input buffer are fixed configuration)."""
    i0 = next(i for i, nd in enumerate(path) if nd.startswith("IO_DATAIN"))
    return path[i0:]


def m9k_cells(rom_at: dict, rom_addr: list, sd: dict, rom_data=()):
    """M8: an M9K ROM's cells {(frame, byte, plane): value}, its clock destination and the contents writer: ROM-mode
    and global-clock cells (m9k_fixed.json), each address route's tap into the M9K line (m9k_taps.json) and the line's
    address-mux select (m9k_addr.json), all relative to the M9K column's first frame and the row anchor; the contents
    (m9kpatch.cell, data bits read only) with the M9K header weights."""
    if not rom_at:
        return {}, (), None
    import basegen as B
    import m9kaddr as MA
    import routegraph as G
    import routemap as R
    (sx, sy), rname = next(iter(rom_at.items()))
    f0 = R._col_frame(sx + 1) - 300
    anc = {y: l0 for (_x, y), _f, l0 in B.labs()}
    l0 = anc[sy]
    cells_v = {}

    def put(f, r, v):
        c = G.cell_of(f0 + f, l0 + r)
        if c is None:
            raise SystemExit(f"M9K X{sx}Y{sy}: no cell at ({f}, {r})")
        cells_v[c] = v
    fixed = json.load(open(os.path.join(OUT, "m9k_fixed.json")))
    if sd.get("rams"):
        # #106, in development (C10LP_RAM106=1): a RAM's configuration and its 28 input pins' codes (out/m9kram_ports.json)
        import m9kblock as MB
        site, table = f"X{sx}_Y{sy}", json.load(open(os.path.join(OUT, "m9kram_ports.json")))
        on, off = MB.block_cells(site, *(((18, 512), [0] * 512) if next(iter(sd["rams"].values()))["depth"] == 512 else (MB.X36, [0] * 256)), "BUF", "dual old")
        code = {MB.cell(site, tuple(o)) for o in table["write enable"]}
        at = {pin: re.match(r"LOCAL_INTERCONNECT_X\d+_Y\d+_N0_I(\d+)$", path[-1])[1] for _x, _y, pin, path in rom_addr}
        (ram,) = sd["rams"].values()
        if sorted(at) != sorted(p for p, a in ram["pins"].items() if a is not None) or set(table["ports"]) - set(ram["pins"]) - {f"D{k}" for k in range(9, 36)} or set(ram["pins"]) - set(table["ports"]) or len(set(at.values())) != len(at):
            raise SystemExit(f"M9K {site}: not every input pin of the RAM on a line of its own: {at}")
        for pin, ln in at.items():
            if ln not in table["ports"][pin]:
                raise SystemExit(f"M9K {site}: pin {pin} from line {ln}: no port code")
            code |= {MB.cell(site, tuple(o)) for o in table["ports"][pin][ln]}
        cells_v.update({c: 1 for c in on} | {c: 0 for c in off - code} | {c: 1 for c in code})
        for f, r, v in fixed["clk_global"]:
            put(f, r, v)
        return cells_v, [(sx, sy, f"\tdest = ( {rname}, CLK0 );")], m9k_contents(sx, sy, sd)
    if os.environ.get("C10LP_STRICT") == "1" and tablefp.rom_on():
        # #106, strict mode: the switches come from the model like any other; here only the block's own cells: its
        # configuration (lib/m9kblock.py: 512x9, global clock) and each address pin's port code (out/m9k_strict.json)
        import m9kblock as MB
        site = f"X{sx}_Y{sy}"
        on, off = MB.block_cells(site, (9, 512), [0] * 512, "BUF")
        cells_v.update({c: 1 for c in on} | {c: 0 for c in off})
        ports = json.load(open(os.path.join(OUT, "m9k_strict.json")))["sites"][site]["ports"]
        for _x, _y, j, path in rom_addr:
            code = ports[str(j)].get(path[-1].rsplit("_I", 1)[1])
            if code is None:
                raise SystemExit(f"M9K {site}: address bit {j} from {path[-1]}: no port code")
            cells_v.update({MB.cell(site, tuple(o)): 1 for o in code})
        for f, r, v in fixed["clk_global"]:
            put(f, r, v)
        return cells_v, [(sx, sy, f"\tdest = ( {rname}, CLK0 );")], m9k_contents(sx, sy, sd)
    for f, r, v in fixed["rom512x9"] + fixed["clk_global"]:
        put(f, r, v)
    taps = json.load(open(os.path.join(OUT, "m9k_taps.json")))["taps"]
    am = json.load(open(os.path.join(OUT, "m9k_addr.json")))
    for x, y, j, path in rom_addr:
        u, v = path[-2], path[-1]
        mu = re.match(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$", u)
        ln = int(v.rsplit("_I", 1)[1])
        key = f"{sx}|{sy % 4}|{ln}|{mu[1]}|{int(mu[4])}|{int(mu[2]) - sx}|{int(mu[3]) - sy}"
        if key not in taps:
            raise SystemExit(f"M9K tap {u} -> {v} not in m9k_taps.json")
        for f, r in taps[key]:
            put(f, r, 1)
        mc = MA.cells(am, j, ln)
        if mc is None:
            raise SystemExit(f"address bit {j} from M9K line {ln}: no mux code")
        for f, r in mc:
            put(f, r, 1)
    # data outputs: each route's first hop M4K_BUFFER -> R4 / C4 selects the buffer in the west LAB column (m9kdrv.py)
    drv = json.load(open(os.path.join(OUT, "m9k_drv.json")))
    wf = R._col_frame(sx - 1)
    for path in rom_data:
        mv = re.match(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$", path[1])
        key = f"{sx}|{sy % 4}|{path[0].rsplit('_I', 1)[1]}|{mv[1]}|{int(mv[4])}|{int(mv[2]) - sx}|{int(mv[3]) - sy}"
        if key not in drv:
            raise SystemExit(f"M9K output {path[0]} -> {path[1]} not in m9k_drv.json")
        for reg, f, r in drv[key]:                     # "W": the west LAB column's f0, "M": the M9K column's start
            c = G.cell_of((wf if reg == "W" else f0) + f, l0 + r)
            if c is None:                                # review T5: a None cell was stored
                raise SystemExit(f"M9K output {path[0]}: no cell at ({f}, {r})")
            cells_v[c] = 1
    return cells_v, [(sx, sy, f"\tdest = ( {rname}, CLK0 );")], m9k_contents(sx, sy, sd)


def m9k_contents(sx: int, sy: int, sd: dict):
    """The function that writes the ROM's contents (data bits read only) into the finished bytes."""
    import lutpatch
    import m9kpatch
    import rbfgeom
    if sd.get("rams"):                                   # every bit: it can be read after a write to another address, too
        (ram,) = sd["rams"].values()
        rom, rbits = dict(ram, addr=[]), list(range(36 if ram["x36"] else 9))
    else:
        (rom,) = sd["roms"].values()
    used = {q for q in rom["data"]} & {v for d in sd["design"].values() for v in d["inputs"].values()}
    if not sd.get("rams"):
        rbits = [k for k, q in enumerate(rom["data"]) if q in used]
    site = f"X{sx}_Y{sy}"

    def post(data: bytes) -> bytes:
        buf = bytearray(data)
        hs = lutpatch.header_sum(data)
        # unconnected (constant) address bits read 1, whatever the constant: the words with the constants' values in those bits,
        # the only ones the design can address, sit at w | those bits (Quartus does the same)
        ones = sum(1 << j for j, a_ in enumerate(rom["addr"]) if a_.startswith("1'b"))
        value = sum(1 << j for j, a_ in enumerate(rom["addr"]) if a_ == "1'b1")
        for w, val in enumerate(rom["init"]):
            if w & ones != value:
                continue
            for b in rbits:
                if val >> b & 1:
                    f, p, pl = m9kpatch.cell(site, w | ones, b, *([(36, 256)] if rom.get("x36") else []))
                    off = 32 + f * 255 + p
                    if not buf[off] >> pl & 1:
                        buf[off] |= 1 << pl
                        hs += m9kpatch.header_weight(f, p, pl)
        lutpatch.patch_crc(buf, rbfgeom.infer(data))
        lutpatch.set_header_sum(buf, hs % (1 << 32))
        return bytes(buf)
    return post


def dsp_cells(dsp_at: dict, dsp_in: list, dsp_out: list) -> dict:
    """M10: a multiplier's cells {(frame, byte, plane): 1}: its fixed cells for the learnt operand shape
    (dsp_fixed.json), each operand route's tap into the column's line (dsp_taps.json) and the line's port-mux select
    (dsp_port.json), each output route's select (dsp_drv.json); relative to the column start (f0 of the next LAB
    column - 28) and the row anchor."""
    import basegen as B
    import m9kaddr as MA
    import routegraph as G
    import routemap as R
    MA.BANKS = {"A": (-1, range(-8, -1)), "B": (0, range(-8, 0))}
    MA.bank_of = lambda port: "B" if port % 100 % 3 == 2 else "A"
    (sx, sy), = dsp_at
    f0 = R._col_frame(sx + 1) - 28
    l0 = {y: l for (_x, y), _f, l in B.labs()}[sy]
    out = {}

    def put(f, r, v=1):
        c = G.cell_of(f0 + f, l0 + r)
        if c is None:
            raise SystemExit(f"multiplier X{sx}Y{sy}: no cell at ({f}, {r})")
        out[c] = v
    for f, r, v in json.load(open(os.path.join(OUT, "dsp_fixed.json")))["mul18_u8x8"]:
        put(f, r, v)
    taps = json.load(open(os.path.join(OUT, "dsp_taps.json")))["taps"]
    pm = json.load(open(os.path.join(OUT, "dsp_port.json")))
    fixes = json.load(open(os.path.join(OUT, "hopfix.json")))
    for _x, _y, side, j, path in dsp_in:
        mu = re.match(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$", path[-2])
        ln = int(path[-1].rsplit("_I", 1)[1])
        key = f"{sx}|{sy % 4}|{ln}|{mu[1]}|{int(mu[4])}|{int(mu[2]) - sx}|{int(mu[3]) - sy}"
        hf = fixes.get(f"{path[-2]}->{path[-1]}")
        if hf and hf.get("cells"):                        # a cross-check's correction for this tap (absolute cells)
            out.update({tuple(c): 1 for c in hf["cells"]})
        elif key not in taps:
            raise SystemExit(f"multiplier tap {path[-2]} -> {path[-1]} not in dsp_taps.json")
        else:
            for f, r in taps[key]:
                put(f, r)
        c = MA.cells(pm, (0 if side == "A" else 100) + j, ln)
        if c is None:
            raise SystemExit(f"operand {side}{j} from line {ln}: no port-mux code")
        for f, r in c:
            put(f, r)
    drv = json.load(open(os.path.join(OUT, "dsp_drv.json")))
    for path in dsp_out:
        mv = re.match(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$", path[1])
        key = f"{sx}|{sy % 4}|{path[0].rsplit('_I', 1)[1]}|{mv[1]}|{int(mv[4])}|{int(mv[2]) - sx}|{int(mv[3]) - sy}"
        if key not in drv:
            raise SystemExit(f"multiplier output {path[0]} -> {path[1]} not in dsp_drv.json")
        for f, r in drv[key]:
            put(f, r)
    return out


def main() -> int:
    routed, side, top = sys.argv[1], sys.argv[2], sys.argv[3]
    sd = json.load(open(side))
    design = sd["design"]
    for i, d in design.items():                         # our netlist names (as ypnr): LUT le<k>, register r_le<k>
        d["src"] = i
        if d["registered"]:
            d["src_reg"] = f"r_{i}"
    mod = next(iter(json.load(open(routed))["modules"].values()))
    les = {}
    for name, c in mod["cells"].items():
        if c["type"] == "LUT4":
            m = re.match(r"X(\d+)Y(\d+)/LE(\d+)_LUT$", c["attributes"]["NEXTPNR_BEL"])
            les[name] = (int(m[1]), int(m[2]), 2 * int(m[3]))
    net_of_bit = {n["bits"][0]: name for name, n in mod["netnames"].items() if n["bits"]}
    rom_at, mems = {}, {}                               # M8: M9K site -> the ROM's .rcf name; -> (roms or rams, name, its record)
    order = [(kind, n_) for kind in ("rams", "roms") for n_ in sd.get(kind) or {}]      # block k of the check netlist
    for name, c in mod["cells"].items():
        if c["type"] in ("M9K_ROM", "M9K_RAM"):
            mm = re.match(r"X(\d+)Y(\d+)/(ROM|RAM)$", c["attributes"]["NEXTPNR_BEL"])
            at_, kind, n_ = (int(mm[1]), int(mm[2])), mm[3].lower() + "s", name[4:]                  # cells rom_<name>, ram_<name>
            if at_ in mems:
                raise SystemExit(f"two memories at M9K X{at_[0]}_Y{at_[1]}")
            r_ = sd[kind][n_]
            mems[at_] = kind, n_, r_
            k_ = order.index((kind, n_))
            rom_at[at_] = (ypnr.ram_name(r_["width"], r_["depth"], k_) if kind == "rams" else ypnr.rom_name(k_)) + "[0]"
    if len(mems) != len(order):
        raise SystemExit(f"{len(order)} memories, {len(mems)} placed")
    rom_addr = []
    dsp_at = {}                                         # M10: multiplier sites
    for name, c in mod["cells"].items():
        if c["type"] == "DSP_MUL":
            mm = re.match(r"X(\d+)Y(\d+)/MUL$", c["attributes"]["NEXTPNR_BEL"])
            dsp_at[(int(mm[1]), int(mm[2]))] = name
    dsp_in = []
    lib = json.load(open(os.path.join(OUT, "iopaths.json")))
    model = S.Model()
    in_port = {b[0]: p for p, b in sd["ports"].items() if sd["dirs"][p] == "input"}
    outpath, extra, rname = None, set(), {}
    blocks = collections.defaultdict(list)
    nroutes = 0
    for name, n in mod["netnames"].items():
        r = n.get("attributes", {}).get("ROUTING", "")
        if not r or name == sd["clock"]:
            continue
        parts = r.split(";")
        # keyed by node: a wire spanning tiles (R4, neighbour buffers) appears under different tile-wire names in
        # the pip into it and the pip out of it
        def canon(tw):
            mm = TW.match(tw)
            return node(int(mm[1]), int(mm[2]), mm[3]) or tw
        parent = {}
        for i in range(0, len(parts) - 2, 3):
            wire, pip = parts[i], parts[i + 1]
            if pip:
                t, dst, src = pip.split("/")
                parent[canon(f"{t}/{dst}")] = canon(f"{t}/{src}")
        # sinks: logical LUT pins LE<n>_L<j>
        for wire in parent:
            m = TW.match(wire)
            if m and m[3] == "D5_I":
                # the output pin: the route from the LE buffer to D5's I/O block line (pin path library hops)
                path, w = [], parent[wire]
                while w is not None:
                    if not TW.match(w) and (not path or path[-1] != w):
                        path.append(w)
                    w = parent.get(w)
                outpath = path[::-1] + ["BLOCK_INPUT_MUX_X6_Y0_N0_I10"]
                continue
            if m and m[3] in CTL:
                # clock enable / async clear: ... -> LAB line -> LAB_CONTROL_MUX slot 2 / 0 -> those registers
                x, y = int(m[1]), int(m[2])
                path, w, root = [], parent[wire], None
                while w is not None:
                    if not TW.match(w) and (not path or path[-1] != w):
                        path.append(w)
                    root, w = w, parent.get(w)
                path.reverse()
                if re.match(r"X\d+Y\d+/PIN_\w+$", root or ""):
                    path = trim_pad(path)
                    rname[name] = f"{in_port[name]}~input"
                key, slot, port = CTL[m[3]]
                regs_here = [i for i, (lx, ly, _n) in les.items() if (lx, ly) == (x, y) and design[i]["registered"]]
                if key == "ena" and any(not design[i].get("ena") for i in regs_here):
                    raise SystemExit(f"LAB X{x}Y{y}: enabled and free-running registers share the LAB's enable")
                if any(design[i].get("ena") for i in regs_here) and any(design[i].get("sclr") for i in regs_here):
                    raise SystemExit(f"LAB X{x}Y{y}: enable and sync clear both need slot 2 (slot 3 not mapped yet)")
                hit = 0
                for i in regs_here:
                    if design[i].get(key) == name:
                        blocks[name].append((path + [f"LAB_CONTROL_MUX_X{x}_Y{y}_N0_I{slot}"],
                                             f"\tdest = ( {design[i]['src_reg']}, {port} );"))
                        nroutes += 1
                        hit += 1
                if not hit:                              # review T5: a control route that reached no register was dropped
                    raise SystemExit(f"LAB X{x}Y{y}: control net {name} ({key}) routed but no register there uses it")
                continue
            dm = re.match(r"([AB])(\d+)$", m[3]) if m else None
            if dm and (int(m[1]), int(m[2])) in dsp_at:
                # M10: a multiplier operand: the route ends at the column's own line, then the port mux
                path, w, root = [], parent[wire], None
                while w is not None:
                    if not TW.match(w) and (not path or path[-1] != w):
                        path.append(w)
                    root, w = w, parent.get(w)
                path.reverse()
                if re.match(r"X\d+Y\d+/PIN_\w+$", root or ""):
                    path = trim_pad(path)
                    rname[name] = f"{in_port[name]}~input"
                dsp_in.append((int(m[1]), int(m[2]), dm[1], int(dm[2]), path))
                blocks[name].append((path, f"\tdest = ( o[0], DATA{dm[1]}[{dm[2]}] );"))
                nroutes += 1
                continue
            wm = re.match(r"RAM_(WE|[AB]\d|D\d+)$", m[3]) if m else None
            if wm:
                # #106: a RAM's input: the route ends at the block's own line; the write enable's goes on to its control input
                path, w, root = [], parent[wire], None
                while w is not None:
                    if not TW.match(w) and (not path or path[-1] != w):
                        path.append(w)
                    root, w = w, parent.get(w)
                path.reverse()
                if re.match(r"X\d+Y\d+/PIN_\w+$", root or ""):      # straight from an input pin
                    path = trim_pad(path)
                    rname[name] = f"{in_port[name]}~input"
                pin, node_ = wm[1], rom_at[int(m[1]), int(m[2])][:-3]
                rom_addr.append((int(m[1]), int(m[2]), pin, path))
                port, k = {"W": ("PORTAWE", 0), "A": (f"PORTAADDR[{pin[1]}]", 0), "B": (f"PORTBADDR[{pin[1]}]", 0), "D": ("PORTADATAIN[0]", pin[1:])}[pin[0]]
                blocks[name].append((path + ([f"M4K_LEFT_CONTROL_INPUT_X{m[1]}_Y{m[2]}_N0_I11"] if pin == "WE" else []), f"\tdest = ( {node_}[{k}], {port} );"))
                nroutes += 1
                continue
            am = re.match(r"A(\d)$", m[3]) if m else None
            if am and (int(m[1]), int(m[2])) in rom_at:
                # M8: an M9K address port: the route ends at the M9K's own line, then its address mux
                path, w, root = [], parent[wire], None
                while w is not None:
                    if not TW.match(w) and (not path or path[-1] != w):
                        path.append(w)
                    root, w = w, parent.get(w)
                path.reverse()
                if re.match(r"X\d+Y\d+/PIN_\w+$", root or ""):      # straight from an input pin
                    path = trim_pad(path)
                    rname[name] = f"{in_port[name]}~input"
                rom_addr.append((int(m[1]), int(m[2]), int(am[1]), path))
                blocks[name].append((path, f"\tdest = ( {rom_at[(int(m[1]), int(m[2]))]}, PORTAADDR[{am[1]}] );"))
                nroutes += 1
                continue
            lm = re.match(r"LE(\d+)_L(\d+)$", m[3]) if m else None
            if not lm:
                continue
            x, y, le, j = int(m[1]), int(m[2]), int(lm[1]), int(lm[2])
            phys = re.match(r"X\d+Y\d+/LE\d+_IN(\d+)$", parent[wire])
            inp = int(phys[1])
            path, w, root = [], parent.get(parent[wire]), None
            while w is not None:
                if not TW.match(w) and (not path or path[-1] != w):
                    path.append(w)                      # a node name (canon() keeps LE-internal tile wires)
                root, w = w, parent.get(w)
            path.reverse()
            if re.match(r"X\d+Y\d+/PIN_\w+$", root or ""):
                # from an input pin: the .rcf route starts at IO_DATAIN.  (The corpus's IOIBUF -> IO_DATAIN cells of
                # X3Y0's pads, 1-2 cells, are not set in Quartus's build of our routing: not written.)
                path = trim_pad(path)
                rname[name] = f"{in_port[name]}~input"
            inst = next(i for i, (lx, ly, ln) in les.items() if (lx, ly, ln) == (x, y, 2 * le))
            if path and path[-1].startswith(("LOCAL_INTERCONNECT", "LOCAL_LINE")):
                logical = asm.PORTS[j]
                # F1: an arithmetic LE whose sum nobody reads is named by Quartus after its carry-out net (cmp8's .rcf)
                ar_ = design[inst].get("arith") or {}
                dn_ = ar_["cout"] if ar_.get("sum_unused") and ar_.get("cout") else design[inst]["net"]
                dest = f"\tdest = ( {dn_}, {logical} ), route_port = {INV[inp]};"
                blocks[name].append((path, dest))
                nroutes += 1
            elif not path and inp == 0:
                pass                                    # own register feedback: hard-wired, nothing to route
            else:
                raise SystemExit(f"net {name}: unexpected path {path} into {inst} I{inp}")
    for at_, (_kind, _n, r_) in mems.items():
        for k, q in enumerate(r_["data"]):
            if q in blocks:
                rname[q] = rom_at[at_][:-3] + f"[{k}]"
    # (M10: the product nets keep our names; the check netlist assigns them from the mac_out's outputs)
    # .rcf text with labels and branch points, as router.py writes it
    text = []
    for s, bl in sorted(blocks.items()):
        written, out = [], []
        for path, dest in bl:
            share = max((next((i for i, (a, b) in enumerate(zip(q, path)) if a != b), min(len(q), len(path)))
                         for q in written), default=0)
            t = f"\tbranch_point = Label_{F.rcf_name(path[share - 1])};\n" if share else ""
            t += "".join(f"\tlabel = Label_{F.rcf_name(nd)}, {F.rcf_name(nd)};\n" for nd in path[share:])
            written.append(path)
            out.append(t + dest)
        text.append(f"signal_name = {rname.get(s, s)} {{\n" + "\n\n".join(out) + "\n}")
    # the pin paths are pseudo-pips to nextpnr: their wires must not be used twice
    owner = {}
    for s, bl in blocks.items():
        for path, _ in bl:
            for nd in path:
                if owner.setdefault(nd, s) != s:
                    raise SystemExit(f"{nd} used by nets {owner[nd]} and {s} (a pin path crosses another route)")
    for nd in (outpath or [])[1:]:
        if nd in owner and owner[nd] != sd["out_net"]:
            raise SystemExit(f"{nd}: the D5 path crosses net {owner[nd]}")
    rcf = "\n".join(text) + "\n"
    dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
    rom_data = [p for s_, bl in blocks.items() for p, _d in bl if p and p[0].startswith("M4K_BUFFER")]
    cells_v, sinks, posts = {}, [], []
    for at_, (kind, n_, r_) in mems.items():             # each block by itself
        one = dict(sd, rams={}, roms={}) | {kind: {n_: r_}}
        cells_, sink_, post_ = m9k_cells({at_: rom_at[at_]}, [x for x in rom_addr if x[:2] == at_], one, rom_data)
        if any(cells_v.get(c_, v_) != v_ for c_, v_ in cells_.items()):
            raise SystemExit(f"M9K X{at_[0]}_Y{at_[1]}: a cell that another block needs at the other value")
        cells_v.update(cells_)
        sinks += sink_
        posts.append(post_)
    post = (lambda data: functools.reduce(lambda d_, f_: f_(d_), posts, data)) if posts else None
    mul = None
    if dsp_at:
        cells_v.update(dsp_cells(dsp_at, dsp_in, [p for s_, bl in blocks.items() for p, _d in bl
                                                  if p and p[0].startswith("DSP_BUFFER")]))
        (mu_,) = sd["muls"].values()
        used_ = {v for d in design.values() for v in d["inputs"].values()}
        mul = dict(site=next(iter(dsp_at)), a=mu_["a"], b=mu_["b"], y=[q if q in used_ else None for q in mu_["y"]])
    rom = None
    used_ = {v for d in design.values() for v in d["inputs"].values()}
    for at_, (kind, n_, r_) in sorted(mems.items(), key=lambda x: order.index(x[1][:2])):
        rom = rom or []
        rom.append(dict(site=at_, init=r_["init"], data=[q if q in blocks else None for q in r_["data"]], pins=r_["pins"], width=r_["width"], depth=r_["depth"], x36=r_["x36"])
                   if kind == "rams" else
                   dict(site=at_, init=r_["init"], data=[q if q in used_ else None for q in r_["data"]], addr=[a_ if not a_.startswith("1'b") else None for a_ in r_["addr"]]))
    a = ypnr.emit(top, design, les, rcf, sd["ports"], sd["dirs"], set(sd["clocks"]), sd["out_net"], dw,
                  outpath=outpath, extra=extra, cells_v=cells_v, clock_sinks=sinks, post=post, rom=rom, mul=mul)
    print(f"{len(les)} LEs from nextpnr, {nroutes} LUT-input routes; not modelled: {dict(a.unknown)} -> out/ypnr_{top}.rbf")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Yosys netlist (synth_intel -family cyclone10lp; write_json) -> a netlist for nextpnr-himbaechel's c10lp uarch.

ynet.py packs the design into LEs; each LE becomes a LUT4 cell (and a DFF cell if registered).  LUT pin I[j] is
logical port j (DATAA..DATAD); the router chooses the physical input through the chip database's permutation
pseudo-pips (a register's own output can only reach physical input 0).  Constant inputs stay unconnected (the
assembler writes them into the mask).  The clock comes from a GCLK_DRV cell at X0Y0; the LE driving the output pin
is pinned to the LE with a measured path to D5 (ypnr.OUT_LE).  With --io, ports A..D (D1..D4) become IBUF cells and
Q (D5) an OBUF cell at the I/O tile, and nextpnr places every LE (pin path library, mapping/iopaths.py).
Writes the netlist and a sidecar JSON with each
LUT's physical-input assignment and the design dict, for the converter back to asm.py.

  c10lp_netlist.py NETLIST.json TOP OUT.json [--io [--out-le X,Y,N | --out-le auto]]

--out-le pins the output LE to slot N of LAB (X, Y): with the pin path library only some LE buffers reach D5, which
the placer can't see (nextpnr/npnr_flow.py --io tries the library's LEs nearest D5 in turn).
"""
from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import asm  # noqa: E402
import tablefp  # noqa: E402
import ynet  # noqa: E402
import ypnr  # noqa: E402

INPUTS = {"A": "N3", "B": "P3", "C": "R3", "D": "T3"}     # D1..D4 (xdev.VIDOR_PINS)
PAD = {"N3": (1, 0), "P3": (3, 0), "R3": (3, 0), "T3": (3, 0)}   # their pad tiles (c10lp_arch_gen.PAD_TILE)
RADIUS = 6                                                # LABs (Manhattan) around the output LE for pin-fed LUTs



def strict_rom() -> bool:
    """#106: ROMs in strict mode, with the M9K entry on (the default)."""
    return os.environ.get("C10LP_STRICT") == "1" and tablefp.rom_on()


def _certified_out_starts(ssp: str, lib_out: dict) -> set:
    """The output-path starts (x, y, LE/2) whose whole pin path is certified (every hop in ssp, the active mode's
    decoder cache). #88: loading the 41 MB table cost ~0.8 s per strict build; the answer is cached next to it, keyed by
    the content hash of the table and of the pin path library, written atomically."""
    import hashlib
    import re
    h = hashlib.sha256(open(ssp, "rb").read())
    h.update(json.dumps(lib_out, sort_keys=True).encode())
    key, cp = h.hexdigest(), ssp + ".outstarts.json"
    try:
        d = json.load(open(cp))
        if d.get("key") == key:
            return {tuple(t) for t in d["good"]}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    ok_ = set(json.load(open(ssp)))
    good = set()
    for b_, path_ in lib_out.items():
        m_ = re.match(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)$", b_)
        if m_ and all(f"{a_}->{c_}" in ok_ for a_, c_ in zip(path_, path_[1:])):
            good.add((int(m_[1]), int(m_[2]), int(m_[3]) // 2))
    tmp = f"{cp}.{os.getpid()}"
    json.dump({"key": key, "good": sorted(good)}, open(tmp, "w"))
    os.replace(tmp, cp)
    return good

def strict_sites(design: dict, rams: dict, roms: dict):
    """#106: a strict design's memory blocks: ({(kind, name): site}, the pass-through LUTs' and the address drivers' places as from strict_rom_site()).
    The first block is the C10LP_ROM_SKIP-th ready site from D5, each further one the free ready site nearest to the first; RAMs first, fewer
    sites can take one.  C10LP_ROM_SITE=X<x>_Y<y>[,..]: those, in that order."""
    pos = lambda s: tuple(map(int, re.match(r"X(\d+)_Y(\d+)$", s).groups()))  # noqa: E731
    far = lambda s, p: (abs(pos(s)[0] - p[0]) + abs(pos(s)[1] - p[1]), s)  # noqa: E731
    want = [s for s in os.environ.get("C10LP_ROM_SITE", "").split(",") if s]
    skip, at, exits, steer = int(os.environ.get("C10LP_ROM_SKIP", "0")), {}, {}, {}
    tables = {"ram": ram_table() if rams else {}, "rom": rom_table() if roms else {}}
    mems = [("ram", *x) for x in rams.items()] + [("rom", *x) for x in roms.items()]
    for i, (_kind, _name, mem) in enumerate(mems):       # an input straight from another block: through a LUT
        others = {q for x in mems for q in x[2]["data"] if x[2] is not mem}
        ins = mem["pins"] if "pins" in mem else mem["addr"]
        for k, a in list(ins.items() if "pins" in mem else enumerate(ins)):
            if a in others:
                design[f"m{i}_rb{k}"] = dict(mask=0xAAAA, inputs={"DATAA": a}, net=f"m{i}_block_{k}", registered=False, q=None, src=f"m{i}_block_{k}")
                ins[k] = f"m{i}_block_{k}"
    for i, (kind, name, mem) in enumerate(mems):
        wide = mem.get("width", 9) if kind == "ram" else 9        # #96: more than 9 bits only where those pins have a line and a way out
        ready = sorted((s for s in tables[kind] if s not in at.values() and tables[kind][s].get("wide", 9) >= wide), key=lambda s: far(s, pos(next(iter(at.values()))) if at else (6, 6)))
        named, n = want[i] if i < len(want) else None, 0 if at else skip
        if named and named not in ready or n >= len(ready):
            raise SystemExit(f"no ready M9K site for {kind.upper()} {name}: {named or n} ({' '.join(ready)})")
        at[kind, name] = named or ready[n]
        e, st = (strict_ram_site if kind == "ram" else strict_rom_site)(design, mem, tables[kind][at[kind, name]], f"m{i}_" if i else "", steer)
        exits |= e
        steer |= {k: v if k not in steer else [x for x in steer[k] if x in v] for k, v in st.items()}
    return at, exits, steer


def rom_table() -> dict:
    proven = json.load(open(os.path.join(HERE, "out", "entry106_seen.json")))["sites"]           # the decoder refuses the others
    if os.environ.get("C10LP_ROM_SITE_NEW") == "1":      # to collect the first evidence at a site
        proven = None
    return {s: x for s, x in json.load(open(os.path.join(HERE, "out", "m9k_strict.json")))["sites"].items() if x["ready"] and (proven is None or s in proven)}


def ram_table() -> dict:
    return {s: x for s, x in json.load(open(os.path.join(HERE, "out", "m9kram_strict.json")))["sites"].items() if x["ready"]}


def strict_rom_site(design: dict, rom: dict, here: dict, tag: str, steered: dict):
    """#106: {pass-through LUT: LABs} for a ROM of a strict design at a site (`here`: its table entry; `tag`: in the LUTs' names;
    `steered`: the drivers that the blocks before it placed).  A data bit that can only be read in a few LABs ("near": q7 and q8 at most sites have
    one way out) gets a pass-through LUT there, and its readers go anywhere.  An address bit that only a few LEs can drive ("from": bit 0, whose port
    pin has 1 to 6 lines) gets one in such an LE; the ROM's address net is changed to its output.  The LE
    that drives another address bit is placed where its output reaches the port's lines ("drive"), returned second."""
    exits, steer = {}, {}
    for k, q in enumerate(rom["data"]):
        readers = [(d, p) for d in design.values() for p, n in d["inputs"].items() if n == q]
        near = here["near"].get(str(k))
        if readers and near:
            for d, p in readers:
                d["inputs"][p] = f"{tag}romexit_{k}"
            design[f"{tag}rx{k}"] = dict(mask=0xAAAA, inputs={"DATAA": q}, net=f"{tag}romexit_{k}", registered=False, q=None, src=f"{tag}romexit_{k}")
            exits[f"{tag}rx{k}"] = near
    for k, a in enumerate(rom["addr"]):
        les = here["from"].get(str(k)) or (here["drive"] if here["drive"] and torn(design, a, here, steered) else None)
        if les and not a.startswith("1'b"):
            design[f"{tag}ra{k}"] = dict(mask=0xAAAA, inputs={"DATAA": a}, net=f"{tag}romentry_{k}", registered=False, q=None, src=f"{tag}romentry_{k}")
            rom["addr"][k], exits[f"{tag}ra{k}"] = f"{tag}romentry_{k}", les
        elif here["drive"]:
            steer |= {i: here["drive"] for i, d in design.items() if (d["q"] if d["registered"] else d["net"]) == a}
    return exits, steer


SHARED = 200


def torn(design: dict, a: str, here: dict, steered: dict) -> bool:
    """Is net a's driver placed for another block already (steered), with fewer than SHARED LEs that suit both?  (42 for the blocks at X13_Y11 and
    X25_Y11: the placer found no legal place there for five registers with a clock enable, PicoRV32, #96)"""
    return any(i in steered and len([x for x in steered[i] if x in here["drive"]]) < SHARED for i, d in design.items() if (d["q"] if d["registered"] else d["net"]) == a)


def strict_ram_site(design: dict, ram: dict, here: dict, tag: str, steered: dict):
    """#106, in development (C10LP_RAM106=1): strict_rom_site() for a RAM (out/m9kram_strict.json, same fields, "pins" for its 28 inputs).
    A pin that only a few LEs can drive gets a pass-through LUT in one of them, unless it has the same driver as another such pin."""
    exits, steer = {}, {}
    if os.environ.get("C10LP_RAM_SPREAD", "1") == "1":
        import ramspread                                 # #96: a wide RAM needs its hard lines: a LUT at an LE that reaches each
        here = dict(here, **{"from": {**here["from"], **ramspread.places(here, [p for p, a in ram["pins"].items() if a is not None], set(here["from"]))}})
    for k, q in enumerate(ram["data"]):
        readers = [(d, p) for d in design.values() for p, n in d["inputs"].items() if n == q]
        if readers and here["near"].get(str(k)):
            for d, p in readers:
                d["inputs"][p] = f"{tag}ramexit_{k}"
            design[f"{tag}rx{k}"] = dict(mask=0xAAAA, inputs={"DATAA": q}, net=f"{tag}ramexit_{k}", registered=False, q=None, src=f"{tag}ramexit_{k}")
            exits[f"{tag}rx{k}"] = here["near"][str(k)]
    for pin, a in ram["pins"].items():
        if a is None:                                    # a data or address pin that a smaller RAM doesn't need (ynet.rams): left unconnected, as Quartus does
            continue
        if a.startswith("1'b"):
            raise SystemExit(f"RAM pin {pin} is constant: not supported")
        twice = list(ram["pins"].values()).count(a) > 1
        if twice or a in ram["data"] or a not in {d["q"] if d["registered"] else d["net"] for d in design.values()} or here["from"].get(pin) or torn(design, a, here, steered):
            # from the block itself, from a pin of the chip, or where only a few LEs reach: through a LUT.  So is a signal two inputs share
            # (synthesis merges equal registers): each input needs a line of its own, the decoder accepts nothing else
            design[f"{tag}ri{pin}"] = dict(mask=0xAAAA, inputs={"DATAA": a}, net=f"{tag}ramentry_{pin}", registered=False, q=None, src=f"{tag}ramentry_{pin}")
            ram["pins"][pin], exits[f"{tag}ri{pin}"] = f"{tag}ramentry_{pin}", here["from"].get(pin) or here["drive"]
        elif here["drive"]:
            steer |= {i: here["drive"] for i, d in design.items() if (d["q"] if d["registered"] else d["net"]) == a}
    return exits, steer


def main() -> int:
    args = sys.argv[1:]
    io = "--io" in args
    auto = "--out-le" in args and args[args.index("--out-le") + 1] == "auto"
    ox0, oy0, ox1, oy1 = map(int, (args[args.index("--out-region") + 1] if "--out-region" in args else "4,5,8,8").split(","))
    # --pin-region X0,Y0,X1,Y1 (#53): pin-fed cells inside the design's own box (sorted by distance to its centre), not
    # near the output LE: with the output LE in a box of its own (C10LP_OUT_REGION), pin-fed logic near X6Y6 made every
    # net from a far design cross the die, and 16 of 18 big designs failed on one of them
    pin_box = "--pin-region" in args
    px0, py0, px1, py1 = map(int, args[args.index("--pin-region") + 1].split(",")) if pin_box else (0, 0, 0, 0)
    out_le = (tuple(map(int, args[args.index("--out-le") + 1].split(","))) if "--out-le" in args and not auto
              else None)
    path, top, out = [a for i, a in enumerate(args) if not a.startswith("--")
                      and (i == 0 or args[i - 1] not in ("--out-le", "--out-region", "--pin-region"))][:3]
    luts, regs, ports, dirs = ynet.read(path, top)
    carry = os.environ.get("C10LP_CARRY", "1") != "0"
    if carry:
        ynet.chains(luts, regs, ports)                   # F1 (#98): stops on a broken chain or a read carry-out
    design, clocks = ynet.pack(luts, regs, carry=carry, ports=ports, blocks=ynet.block_reads(path, top))
    roms = ynet.roms(path, top)
    rams = ynet.rams(path, top)
    if rams and not (strict_rom() and tablefp.ram_on()):
        raise SystemExit("a RAM in a memory block: C10LP_RAM106=1 in strict mode only (#106, in development)")
    rom_sites, rom_exits, rom_steer = strict_sites(design, rams, roms) if strict_rom() else ({}, {}, {})
    chain_pos, root_bel = {}, {}                        # F1: inst -> (its chain's start inst, position in the chain)
    if carry:
        by_src = {d["src"]: i for i, d in design.items()}
        for ch in ynet.chains(luts, regs, ports)[0]:
            extra = 1 if f"{ch[-1]}$cout" in by_src else 0         # a carry-out brought out by one more LE (ynet.pack)
            if len(ch) + extra > 48 and os.environ.get("C10LP_CARRY_LONG") != "1":
                # Kepler on #98 (point 3): chains are allowed as far as random validation covers them. Up to 32 LEs
                # (one LAB boundary): 824 identical designs; 33..48 (two boundaries): the wide batch
                # strictval_goald_f1long_wd20261229, 101 identical, 0 false. Three or more boundaries: refused until
                # validated (C10LP_CARRY_LONG=1: validation runs)
                raise SystemExit(f"a {len(ch) + extra}-LE carry chain (more than 48 LEs, three or more LAB boundaries): "
                                 "not validated yet (#98)")
            for k, nm_ in enumerate(ch + ([f"{ch[-1]}$cout"] if extra else [])):
                chain_pos[by_src[nm_]] = (by_src[ch[0]], k, len(ch) + extra)
    out_net = ports[[p for p, d in dirs.items() if d == "output"][0]][0]
    if len(clocks) > 1:
        # one global clock is all the flow supports: refuse rather than put every register on one of them (issue #14)
        raise SystemExit(f"{len(clocks)} clock nets ({', '.join(sorted(clocks))}): only one clock is supported")
    clk = sorted(clocks)[0] if clocks else None
    if clk and (dirs.get("K") != "input" or ports["K"][0] != clk):
        # the global clock is driven from the board's clock pin, K.  Any other clock (a data pin, a LUT, the falling edge) was
        # silently replaced by it, and the equivalence proof doesn't see clocks: a wrong circuit was certified (#108, 2026-12-31)
        raise SystemExit(f"the registers' clock ({clk}) isn't the rising edge of input K: only that clock is supported")
    if clk:
        # a register that samples its own clock, or a LUT that reads it, is a race; the proof steps registers once per cycle and
        # takes K as any input, so it can't judge that (Kepler, #108)
        data = {v for l in luts.values() for v in l["inputs"].values()} | {v for r in regs.values() for k, v in r.items() if k not in ("clk", "q")}
        if clk in data or any(clk in ports[p] for p, d in dirs.items() if d == "output"):
            raise SystemExit("the clock K is also used as data (read by logic, a register's input or control, or an output): not supported")
    if out_net not in {d[k] for d in design.values() for k in ("net", "q") if d.get(k)}:
        raise SystemExit("the output isn't driven by a LUT or a register (a constant, an input or nothing): not supported")
    bits = {}
    bit = lambda n: bits.setdefault(n, len(bits) + 2)        # yosys uses 0/1 for constants
    cells, phys_of, pinned = {}, {}, set()
    out_x, out_y, out_n = out_le or ((6, 6, 30) if auto else ypnr.OUT_LE)   # auto: X6Y6 is the region centre
    # C10LP_PIN_NETS=FILE: {net: [x, y, n]} pins the LUT driving that net (and its register) to LE slot n of LAB (x, y)
    # (issue #5: probe designs whose two LUTs sit where a chosen switch is the natural route between them)
    pin_nets = json.load(open(os.environ["C10LP_PIN_NETS"])) if os.environ.get("C10LP_PIN_NETS") else {}
    if pin_nets:                                         # Verilog net names -> the packed design's n<bit> names
        _nn = json.load(open(path))["modules"][top]["netnames"]
        pin_nets = {(f"n{_nn[k]['bits'][0]}" if k in _nn else k): loc for k, loc in pin_nets.items()}
    for inst, d in sorted(design.items()):
        # logical LUT pins in port order; the router picks the physical inputs (pseudo-pips IN<i> -> L<j>)
        conn = {}
        assign = {p: j for j, p in enumerate(asm.PORTS) if p in d["inputs"] and not d["inputs"][p].startswith("1'b")}
        for p, i in assign.items():
            conn[f"I[{i}]"] = [bit(d["inputs"][p])]
        conn["F"] = [bit(d["net"])]
        ar = d.get("arith")
        if ar:
            # F1 (#98): the dedicated carry: CIN from the previous LE's COUT (none at a chain start), COUT to the next;
            # the uarch keeps a chain together in consecutive LEs of one LAB (c10lp.cc)
            if ar["cin"]:
                conn["CIN"] = [bit(ar["cin"])]
            if ar["cout"]:
                conn["COUT"] = [bit(ar["cout"])]
        attrs = {}
        if (not io or out_le) and (d["net"] == out_net or (d["registered"] and d["q"] == out_net)):
            attrs["BEL"] = f"X{out_x}Y{out_y}/LE{out_n // 2}_LUT"
            pinned.add(inst)
        elif d["net"] in pin_nets or (d["registered"] and d["q"] in pin_nets):
            px, py, pn = pin_nets.get(d["net"]) or pin_nets[d["q"]]
            attrs["BEL"] = f"X{px}Y{py}/LE{pn // 2}_LUT"
            pinned.add(inst)
        if "BEL" in attrs and chain_pos.get(inst):
            # F1 (#98): a pinned LE inside a carry chain: nextpnr places a chain as one cluster from its start, so the
            # start is pinned instead, k LEs lower in the same LAB (and this cell left to the cluster)
            root, k, ln = chain_pos[inst]
            mb = re.match(r"X(\d+)Y(\d+)/LE(\d+)_LUT$", attrs["BEL"])
            bx, by_, bi = int(mb.group(1)), int(mb.group(2)), int(mb.group(3))
            if ln > 16:
                # a chain longer than a LAB starts at LE0 and continues one LAB down per 16 LEs (the uarch's rule)
                if bi != k % 16:
                    raise SystemExit(f"{inst}: pinned to LE{bi}, but as LE {k} of a {ln}-LE chain it sits at LE{k % 16}")
                root_bel[root] = f"X{bx}Y{by_ + k // 16}/LE0_LUT"
            elif bi < k:
                raise SystemExit(f"{inst}: pinned to LE{bi}, but it is LE {k} of its carry chain")
            else:
                root_bel[root] = f"X{bx}Y{by_}/LE{bi - k}_LUT"
            del attrs["BEL"]
        cells[inst] = dict(type="LUT4", parameters={"INIT": format(d["mask"], "016b")}, attributes=attrs,
                           port_directions={**{k: "input" for k in conn if k not in ("F", "COUT")}, "F": "output",
                                            **({"COUT": "output"} if "COUT" in conn else {})},
                           connections=conn)
        phys_of[inst] = assign
        if d["registered"]:
            # a pinned LUT's register is pinned too (nextpnr doesn't place a pinned cluster root's children)
            fattrs = {"BEL": attrs["BEL"].replace("_LUT", "_FF")} if "BEL" in attrs else {}
            conn_r = {"D": [bit(d["net"])], "CLK": [bit(clk)], "Q": [bit(d["q"])]}
            if d.get("ena"):
                conn_r["EN"] = [bit(d["ena"])]      # LAB-wide ENA wire (LAB_CONTROL_MUX slot 2)
            if d.get("clrn"):
                conn_r["CLRN"] = [bit(d["clrn"])]   # LAB-wide ACLR wire (slot 0)
            if d.get("sclr"):
                conn_r["SCLR"] = [bit(d["sclr"])]   # LAB-wide SCLR wire (slot 2, as the enable)
            cells[f"r_{inst}"] = dict(type="DFF", parameters={}, attributes=fattrs,
                                      port_directions={**{k: "input" for k in conn_r if k != "Q"}, "Q": "output"},
                                      connections=conn_r)
    # F1: a chain with a pinned member: every member (and its register) pinned at its LE, k LEs above the start (a
    # pinned cluster root's children aren't placed by nextpnr, as for the LUT-register pairs above)
    for inst, (root, k, ln) in chain_pos.items():
        if root in root_bel:
            mb = re.match(r"X(\d+)Y(\d+)/LE(\d+)_LUT$", root_bel[root])
            rx, ry, ri = int(mb.group(1)), int(mb.group(2)), int(mb.group(3))
            bel = (f"X{rx}Y{ry - k // 16}/LE{k % 16}_LUT" if ln > 16 else f"X{rx}Y{ry}/LE{ri + k}_LUT")
            cells[inst]["attributes"]["BEL"] = bel
            pinned.add(inst)
            if f"r_{inst}" in cells:
                cells[f"r_{inst}"]["attributes"]["BEL"] = bel.replace("_LUT", "_FF")
    # M8: M9K ROMs (yosys/c10lp_m9k.txt): a M9K_ROM cell; its contents go to the assembler through the side file.
    # Data bits 0..3 only (M4K_BUFFER 0..3, the routes the corpus has)
    used = {v for d in design.values() for v in d["inputs"].values()} | {out_net}
    for name, r in sorted(roms.items()):
        conn = {"CLK": [bit(r["clk"])]}
        if r["clk"] != clk:
            raise SystemExit(f"{name}: the ROM's clock must be the design's clock")
        tied = [j for j, a in enumerate(r["addr"]) if a.startswith("1'b")]
        if strict_rom() and tied != list(range(9 - len(tied), 9)):
            raise SystemExit(f"{name}: address bits {tied} are constant: only the top ones may be (a ROM of fewer words), Quartus "
                             "connects lower ones differently and there is no build to compare with")
        for j, a in enumerate(r["addr"]):
            if a.startswith("1'b"):
                # a constant address bit stays unconnected: an M9K address pin without a route reads 1, and Quartus
                # (rom design's check build) leaves it so and stores the words there (the assembler does the same)
                if a != "1'b0":
                    raise SystemExit(f"{name}: address bit {j} tied to 1 not supported")
                continue
            conn[f"A[{j}]"] = [bit(a)]
        for k, q in enumerate(r["data"]):
            if q in used:
                if k > 3 and not strict_rom():
                    raise SystemExit(f"{name}: data bit {k} read; the M9K routes cover bits 0..3")
                conn[f"Q[{k}]"] = [bit(q)]
        cells[f"rom_{name}"] = dict(type="M9K_ROM", parameters={}, attributes={},
                                    port_directions={k: "output" if k.startswith("Q") else "input" for k in conn},
                                    connections=conn)
    for name, r in rams.items():
        if r["clk"] != clk:
            raise SystemExit(f"{name}: the RAM's clock must be the design's clock")
        conn = {"CLK": [bit(clk)], **{pin if pin == "WE" else f"{pin[0]}[{pin[1:]}]": [bit(a)] for pin, a in r["pins"].items() if a is not None},
                **{f"Q[{k}]": [bit(q)] for k, q in enumerate(r["data"]) if q in used}}
        cells[f"ram_{name}"] = dict(type="M9K_RAM", parameters={}, attributes={}, connections=conn,
                                    port_directions={k: "output" if k.startswith("Q") else "input" for k in conn})
    # M10: embedded multipliers (yosys/c10lp_mul_map.v): a DSP_MUL cell at the multiplier site nearest the output
    # region; the operand shape the tables were learnt on: 8-bit unsigned operands (bits 8..17 constant 0, left
    # unrouted as Quartus does), product bits 0..3
    muls = ynet.muls(path, top)
    for name, mu in sorted(muls.items()):
        if mu["signed"] != (0, 0):
            raise SystemExit(f"{name}: signed multipliers not supported yet")
        conn = {}
        for side, opb in (("A", mu["a"]), ("B", mu["b"])):
            for j, n_ in enumerate(opb):
                if j >= 8:
                    if n_ != "1'b0":
                        raise SystemExit(f"{name}: operand {side} wider than 8 bits (the learnt shape)")
                    continue
                if n_.startswith("1'b"):
                    raise SystemExit(f"{name}: constant bit {side}{j} below 8 not supported yet")
                conn[f"{side}[{j}]"] = [bit(n_)]
        for k, q in enumerate(mu["y"]):
            if q in used:
                if k > 3:
                    raise SystemExit(f"{name}: product bit {k} read; the learnt routes cover bits 0..3")
                conn[f"Q[{k}]"] = [bit(q)]
        cells[f"mul_{name}"] = dict(type="DSP_MUL", parameters={}, attributes={},
                                    port_directions={k: "output" if k.startswith("Q") else "input" for k in conn},
                                    connections=conn)
    if clk:
        cells["gclk"] = dict(type="GCLK_DRV", parameters={}, attributes={"BEL": "X0Y0/GCLK_DRV"},
                             port_directions={"O": "output"}, connections={"O": [bit(clk)]})
    if io:
        for p, d_ in dirs.items():
            if d_ == "input" and ports[p][0] not in clocks:
                pin = INPUTS.get(p)
                if pin is None:
                    raise SystemExit(f"input {p}: the Vidor test inputs are A..D (D1..D4)")
                cells[f"ibuf_{p}"] = dict(type="IBUF", parameters={}, attributes={"BEL": f"X{PAD[pin][0]}Y{PAD[pin][1]}/IBUF_{pin}"},
                                          port_directions={"O": "output"}, connections={"O": [bit(ports[p][0])]})
            elif d_ == "output":
                if p != "Q":
                    raise SystemExit(f"output {p}: the Vidor test output is Q (D5)")
                cells["obuf_Q"] = dict(type="OBUF", parameters={}, attributes={"BEL": "X6Y0/OBUF_D5"},
                                       port_directions={"I": "input"}, connections={"I": [bit(out_net)]})
    regions = {}
    if io:
        # a LUT fed by input pins can only sit where the pin path library reaches from all of them: those LABs within
        # RADIUS of the output LE (nextpnr/region_row.py's C10LP_CELL_REGIONS; nextpnr chooses among them)
        lib = json.load(open(os.path.join(HERE, "out", "iopaths.json")))["input"]
        ctl = json.load(open(os.path.join(HERE, "out", "ctlmux.json")))
        ctl_lines = {s_: {int(k.split("|")[0]) for k, v in ctl.items() if not k.startswith("_") and k.endswith(f"|{s_}")
                          and 1 <= len(v) <= 2 and k not in ctl["_mirrored"]} for s_ in (0, 2)}   # as CTL_LINES
        reach, reach_ctl = {}, {0: {}, 2: {}}
        for k in lib:
            pin, line = k.split("|")
            mm = re.match(r"LOCAL_INTERCONNECT_X(\d+)_Y(\d+)_N0_I(\d+)", line)
            reach.setdefault(pin[4:], set()).add((int(mm[1]), int(mm[2])))
            for s_ in (0, 2):
                if int(mm[3]) in ctl_lines[s_]:
                    reach_ctl[s_].setdefault(pin[4:], set()).add((int(mm[1]), int(mm[2])))
        pin_of = {ports[p][0]: INPUTS[p] for p, d_ in dirs.items() if d_ == "input" and p in INPUTS}
        groups = {}
        # F1 (#98): the members of a carry chain in one LAB share one LAB set: every member gets the pins (and pin
        # controls) of all members in its LAB segment (the whole chain within a LAB; a longer one per 16 LEs), so the
        # members' sets meet; the start then gets them (below, shifted for longer chains). Without this, each member
        # took the few LABs nearest the box's centre for its own pins, and the sets of a comparison fed by two pins
        # didn't meet (8 of r3-295's 600 refused)
        seg_pins = {}
        for m, (r, k, ln) in chain_pos.items():
            key = (r, k // 16 if ln > 16 else 0)
            dm = design[m]
            seg_pins.setdefault(key, (set(), set()))
            seg_pins[key][0].update(pin_of[n] for n in dm["inputs"].values() if n in pin_of)
            seg_pins[key][1].update((pin_of[dm[c]], s_) for c, s_ in (("ena", 2), ("clrn", 0), ("sclr", 2))
                                    if dm.get(c) in pin_of)
        for inst, d in sorted(design.items()):
            pins = {pin_of[n] for n in d["inputs"].values() if n in pin_of}
            # a control from a pin (enable: slot 2, async clear: slot 0): its line must feed that slot
            cpins = [(pin_of[d[c]], s_) for c, s_ in (("ena", 2), ("clrn", 0), ("sclr", 2)) if d.get(c) in pin_of]
            if inst in chain_pos:
                r_, k_, ln_ = chain_pos[inst]
                sp_, sc_ = seg_pins[(r_, k_ // 16 if ln_ > 16 else 0)]
                pins, cpins = set(sp_), sorted(sc_)
            if not (pins or cpins) or (out_le and inst in pinned):
                continue
            labs = set.intersection(*([reach.get(p, set()) for p in pins] + [reach_ctl[s_].get(p, set())
                                                                              for p, s_ in cpins]))
            pins |= {p for p, _s in cpins}
            if not labs:
                raise SystemExit(f"{inst}: no LAB reached from all of {sorted(pins)} in the pin path library")
            # a LAB above the output LE reaches it over a downward C4, driven from its row L and starting at L - 4,
            # which the database lacks below row 2 (the bottom edge's C4s)
            # with --out-le auto: inside the placement rectangle (--out-region) as the output LE; a pin-fed register
            # the placer put at X9Y4 (in the radius-6 set, outside the rectangle) was the start of most unroutable nets
            near = (lambda ls: {l for l in ls if px0 <= l[0] <= px1 and py0 <= l[1] <= py1}) if pin_box else \
                (lambda ls: {l for l in ls if ox0 <= l[0] <= ox1 and oy0 <= l[1] <= oy1}) if auto else \
                (lambda ls: {l for l in ls if (l[1] <= out_y or l[1] - 4 >= 2)
                             and abs(l[0] - out_x) + abs(l[1] - out_y) <= RADIUS})
            ok = near(labs)
            if not ok:
                # no LAB reached from all of its pins: the pin paths are real wires in the database (merged into R4 /
                # C4 nodes), so a pin can continue through the fabric: the LABs reached from any of them, else none
                ok = near(set.union(*([reach.get(p, set()) for p in pins] + [reach_ctl[s_].get(p, set())
                                                                              for p, s_ in cpins])))
            if not ok:
                continue
            regions[inst] = sorted(ok)
            groups.setdefault((tuple(sorted(pins)), tuple(sorted(ok))), []).append(inst)
        # cells with the same pins share their nearest LABs: enough for the group (16 LEs a LAB) and three more (the
        # LAB control rule may keep some apart, e.g. enabled and free-running registers), so a counter with a pin
        # enable stays in a few LABs instead of spreading over every reachable one
        whole = {i: ok for (_p, ok), insts in groups.items() for i in insts}             # every LAB each of them can use
        cx_, cy_ = ((px0 + px1) / 2, (py0 + py1) / 2) if pin_box else (out_x, out_y)
        for (_p, ok), insts in groups.items():
            near = sorted(ok, key=lambda l: (abs(l[0] - cx_) + abs(l[1] - cy_), l))[:-(-len(insts) // 16) + 3]
            for inst in insts:
                regions[inst] = [list(l) for l in near]
        # registers whose enable / sync clear differ from the output register's can't share its LAB (the uarch's LAB
        # control rule), and HeAP's legaliser doesn't move them out of it again (rd114: "unable to find legal
        # placement"): their LAB sets leave the output LE's LAB out (region_row.py, "_avoid")
        oi = next((i for i in pinned if design[i]["registered"]), None)
        octl = (design[oi].get("ena"), design[oi].get("sclr")) if oi else (None, None)
        avoid = [i for i, d in design.items() if d["registered"] and i not in pinned
                 and (d.get("ena"), d.get("sclr")) != octl]
        for i in avoid:
            if i in regions:
                regions[i] = [l for l in regions[i] if tuple(l) != (out_x, out_y)] or regions[i]
        regions["_avoid"] = {"labs": [] if auto else [[out_x, out_y]], "cells": [] if auto else avoid}
        if auto:
            # --out-le auto: nextpnr chooses the output LE among the LEs whose buffer reaches D5 (pin path library),
            # within RADIUS of X6Y6; the LAB control rule keeps differently controlled registers apart by itself
            lib_out = json.load(open(os.path.join(HERE, "out", "iopaths.json")))["output"]
            # inside the placement region only (--out-region, default its first rectangle): an output LE the placer
            # pulls outside (X9Y4 N0) left 6 of 8 named unroutable nets of the stress test without a way in
            cand = sorted({(int(m_[1]), int(m_[2]), int(m_[3]) // 2) for b in lib_out
                           if (m_ := re.match(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)$", b))
                           and ox0 <= int(m_[1]) <= ox1 and oy0 <= int(m_[2]) <= oy1})
            # strict builds: only starts whose whole library path is certified in the active mode (the decoder's cache,
            # out/strict_switches.json, built for goal C or goal D): with a large region the placer otherwise picked an
            # uncertified start (X6Y6 N30, #53, 2026-12-16) and the output net couldn't be routed in the strict database
            # the active mode's cache, named as flow/sdecode.py names it; a strict build without it stops (2026-12-26, D5:
            # the filter was skipped when the file was missing, so a fresh clone placed differently, and goal D read
            # goal C's cache)
            ssp = os.path.join(HERE, "out", "strict_switches_goald.json" if os.environ.get("C10LP_GOALD") == "1"
                               else "strict_switches.json")
            if os.environ.get("C10LP_STRICT") == "1" and not os.path.exists(ssp):
                raise SystemExit(f"{os.path.relpath(ssp, HERE)} is missing: run python3 flow/sdecode.py build first "
                                 "(strict builds filter the output pin's paths with it)")
            if os.environ.get("C10LP_STRICT") == "1":
                good = _certified_out_starts(ssp, lib_out)
                cand = sorted(set(cand) & good) or cand
            if not cand:
                # no output start inside the region (X25-40 of rows 13-20 have none: the D5 library's paths don't start
                # there), and an empty set of places made nextpnr assert (DeterministicRNG::rng, n > 0) on every seed: the
                # starts nearest the region instead (certified ones first), so the output LE sits just outside it
                allst = sorted({(int(m_[1]), int(m_[2]), int(m_[3]) // 2) for b in lib_out
                                if (m_ := re.match(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)$", b))})
                if os.environ.get("C10LP_STRICT") == "1":
                    allst = sorted(set(allst) & good) or allst
                dist = lambda s_: max(ox0 - s_[0], s_[0] - ox1, 0) + max(oy0 - s_[1], s_[1] - oy1, 0)
                near = min(map(dist, allst))
                cand = [s_ for s_ in allst if dist(s_) == near]
                print(f"output LE: no start of the pin path library in the region; the {len(cand)} nearest ({near} LABs away)")
            oi_ = next(i for i, d in design.items() if d["net"] == out_net or (d["registered"] and d["q"] == out_net))
            regions[oi_] = [list(c) for c in cand]
            if oi_ in chain_pos:
                # F1 (#98): the output LE is a chain member (k LEs from the start): its candidates become the chain
                # start's (nextpnr places a chain from its start; a region on a member isn't met). A chain within a LAB
                # starts k LEs lower and must fit the LAB; a longer one starts at LE0, k / 16 LABs up, the output LE
                # at LE k % 16
                root, k, ln = chain_pos[oi_]
                if ln > 16:
                    rc = [[x, y + k // 16, 0] for x, y, n in cand if n == k % 16]
                else:
                    rc = [[x, y, n - k] for x, y, n in cand if n - k >= 0 and n - k + ln <= 16]
                if not rc:
                    raise SystemExit(f"the output LE is LE {k} of a {ln}-LE carry chain: no output-LE candidate allows "
                                     "the chain there")
                del regions[oi_]
                regions[root] = rc
            # all the output LE's candidates in one LAB (a small --out-region, e.g. a strict build): the LAB control rule
            # then needs the same avoidance as a fixed output LE (above), or a differently enabled register placed
            # there first leaves no room for the output register (lock in X20Y13-X21Y13, 2026-12-03)
            olabs = {(c[0], c[1]) for c in cand}
            if len(olabs) == 1 and design[oi_]["registered"]:
                (lx, ly), = olabs
                octl_ = (design[oi_].get("ena"), design[oi_].get("sclr"))
                av = [i for i, d in design.items() if d["registered"] and i != oi_
                      and (d.get("ena"), d.get("sclr")) != octl_]
                for i in av:
                    if i in regions:
                        regions[i] = [l for l in regions[i] if tuple(l[:2]) != (lx, ly)] or regions[i]
                regions["_avoid"] = {"labs": [[lx, ly]], "cells": [i for i in av if i not in regions]}
        if (roms or rams) and strict_rom():
            # #106: the site was chosen before packing (strict_rom_site), the pass-through LUTs of its data bits go where
            # their lines are
            regions.update(rom_exits)
            for i, les in rom_steer.items():             # a pin-fed or pinned LE keeps the places it has, those that fit
                fit = [e for e in les if i not in regions or [e[0], e[1]] in [list(x[:2]) for x in regions[i]]]
                if fit and i not in chain_pos and i not in pinned:
                    regions[i] = fit
            for (kind, rname), site in rom_sites.items():
                cells[f"{kind}_{rname}"]["attributes"]["BEL"] = f"{site.replace('_', '')}/{kind.upper()}"
                print(f"{kind.upper()} {rname} at M9K {site} (strict)", flush=True)
            print(f"{len(rom_exits)} pass-through LUTs at the memories", flush=True)
            for i, les in rom_exits.items():             # one place only: fixed, or the placer fills it with something else first (#96, PicoRV32)
                if len(les) == 1 and len(les[0]) == 3 and i in cells and "BEL" not in cells[i]["attributes"]:
                    cells[i]["attributes"]["BEL"] = f"X{les[0][0]}Y{les[0][1]}/LE{les[0][2]}_LUT"
                    regions.pop(i, None)
        elif roms:
            # M8: the ROM's site, from the M9K path library (m9kpaths.json): its address routes start at LE buffers
            # of certain LABs and its data routes end at lines of others, so the cells driving the address must sit
            # in the former (and, pin-fed, where the pin paths reach), the LUTs reading the data in the latter (the
            # output LUT also within its D5 candidates); the first site where every such set is non-empty
            m9 = json.load(open(os.path.join(HERE, "out", "m9kpaths.json")))
            starts, ends, sbank = {}, {}, {}
            maddr = json.load(open(os.path.join(HERE, "out", "m9k_addr.json")))
            for k in m9["address"]:
                site, s0, e = k.split("|")
                mm = re.match(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)", s0)      # LE n drives buffers 2n, 2n + 1
                le_ = (int(mm[1]), int(mm[2]), int(mm[3]) // 2)
                ln = e.rsplit("_I", 1)[1]
                starts.setdefault(site, set()).add(le_)
                for bk in ("A", "B"):                     # address bit 0's mux takes bank A lines, bits 1..8 bank B
                    if ln in maddr["lines"][bk]:
                        sbank.setdefault((site, bk), set()).add(le_)
            for k in m9["data"]:
                site, s0, e = k.split("|")
                mm = re.match(r"LOCAL_INTERCONNECT_X(\d+)_Y(\d+)", e)
                q_ = int(s0.rsplit("_I", 1)[1])               # M4K_BUFFER k carries data bit k
                ends.setdefault((site, q_), set()).add((int(mm[1]), int(mm[2])))
                ends.setdefault(site, set()).add((int(mm[1]), int(mm[2])))
            (rname, r), = roms.items() if len(roms) == 1 else (_ for _ in ()).throw(SystemExit("one ROM per design"))
            anets = {a for a in r["addr"] if not a.startswith("1'b")}
            dnets = {q for q in r["data"] if q in used}
            drv = [i for i, d in design.items() if (d["q"] if d["registered"] else d["net"]) in anets]
            # the bank each driver needs: bank A if it feeds address bit 0, B for the others (both: the constant)
            need = {i: {"A" if j == 0 else "B" for j, a in enumerate(r["addr"])
                        if a == (design[i]["q"] if design[i]["registered"] else design[i]["net"])} for i in drv}
            rd = [i for i, d in design.items() if set(d["inputs"].values()) & dnets]
            best = None
            skip = int(os.environ.get("C10LP_ROM_SKIP", "0"))   # C10LP_ROM_SKIP=k: the k-th next feasible site
            # nearest the pins and the output LE first (the rom2 counter: its pin-fed enable logic near D1..D4 and
            # its registers at X25_Y28 left a net unroutable), then the most address routes
            def dist(st):
                x_, y_ = map(int, re.match(r"X(\d+)_Y(\d+)$", st).groups())
                return abs(x_ - (ox0 + ox1) / 2) + abs(y_ - (oy0 + oy1) / 2)
            for site in sorted(set(starts) & {e for e in ends if isinstance(e, str)},
                               key=lambda st: (dist(st), -len(starts[st]))):
                if len(starts[site]) < len(drv):
                    continue
                sets_ = {}
                for i in drv:
                    # pin-fed: anywhere its pins' paths reach (not only the placement rectangle near the output)
                    pins_i = {pin_of[v] for v in design[i]["inputs"].values() if v in pin_of}
                    # and a control from a pin (rom2's counter enable): its LAB must get the pin on a line of that slot
                    cp_i = [(pin_of[design[i][c]], s_) for c, s_ in (("ena", 2), ("clrn", 0), ("sclr", 2))
                            if design[i].get(c) in pin_of]
                    sets_l = [reach.get(p_, set()) for p_ in pins_i] + [reach_ctl[s_].get(p_, set()) for p_, s_ in cp_i]
                    base = set.intersection(*sets_l) if sets_l else None
                    ok_ = set.intersection(*[sbank.get((site, bk), set()) for bk in need[i]])
                    sets_[i] = {c for c in ok_ if base is None or c[:2] in base}
                for i in rd:
                    # the LABs every data bit it reads reaches
                    bits_i = [k_ for k_, q in enumerate(r["data"]) if q in set(design[i]["inputs"].values())]
                    e_ = set.intersection(*[ends.get((site, k_), set()) for k_ in bits_i])
                    if i in regions and regions[i] and len(regions[i][0]) == 3:      # the output LE's candidates
                        sets_[i] = [c for c in regions[i] if (c[0], c[1]) in e_]
                    else:
                        base = {tuple(l) for l in regions.get(i, [])} if i in regions else None
                        sets_[i] = e_ & base if base is not None else e_
                if all(sets_.values()):
                    if skip:
                        skip -= 1
                        continue
                    best = (site, sets_)
                    break
            if not best:
                raise SystemExit("no M9K site whose library routes fit the ROM's address and data cells")
            site, sets_ = best
            sx, sy = map(int, re.match(r"X(\d+)_Y(\d+)$", site).groups())
            cells[f"rom_{rname}"]["attributes"]["BEL"] = f"X{sx}Y{sy}/ROM"
            # with the M9K on the fabric (c10lp_arch_gen.py C10LP_M9K_GENERAL, default on) the router finds the way
            # in and out; only the library mode constrains the address and data cells
            if os.environ.get("C10LP_M9K_GENERAL", "1") != "1":
                for i, st in sets_.items():
                    regions[i] = [list(c) for c in sorted(st)]
            print(f"ROM {rname} at M9K {site}: {len(drv)} address cells, {len(rd)} data readers", flush=True)
        if muls:
            # the multiplier site nearest the output region with learnt taps and output selects
            dt = json.load(open(os.path.join(HERE, "out", "dsp_taps.json")))["taps"]
            dd = json.load(open(os.path.join(HERE, "out", "dsp_drv.json")))
            sites = [(sx_, sy_) for sx_ in (18, 34) for sy_ in range(1, 29)
                     if any(k.startswith(f"{sx_}|{sy_ % 4}|") for k in dt) and any(k.startswith(f"{sx_}|{sy_ % 4}|") for k in dd)]
            force = os.environ.get("C10LP_DSP_SITE")
            sites.sort(key=lambda st: abs(st[0] - (ox0 + ox1) / 2) + abs(st[1] - (oy0 + oy1) / 2))
            for i_, mname in enumerate(sorted(muls)):
                sx_, sy_ = map(int, force.split(",")) if force else sites[i_]
                cells[f"mul_{mname}"]["attributes"]["BEL"] = f"X{sx_}Y{sy_}/MUL"
                print(f"multiplier {mname} at X{sx_}Y{sy_}", flush=True)
                # the cells driving its operands near it (within 6 columns / rows), pin-fed ones where their pins'
                # paths reach (the output region's rectangle put them 10+ columns away: unroutable)
                ops = {n_ for n_ in muls[mname]["a"] + muls[mname]["b"] if not n_.startswith("1'b")}
                prod = set(muls[mname]["y"][:4])
                box = {(x_, y_) for x_ in range(sx_ - 6, sx_ + 7) for y_ in range(sy_ - 6, sy_ + 7)
                       if 1 <= x_ <= 40 and 1 <= y_ <= 28 and x_ not in (13, 18, 25, 34)}   # LAB positions only
                for i, d in design.items():
                    if (d["q"] if d["registered"] else d["net"]) in ops or (set(d["inputs"].values()) & prod
                                                                             and not (i in regions and regions[i] and len(regions[i][0]) == 3)):
                        pins_i = {pin_of[v] for v in d["inputs"].values() if v in pin_of}
                        base = set.intersection(*[reach.get(p_, set()) for p_ in pins_i]) if pins_i else None
                        st = {l for l in box if base is None or l in base}
                        if st:
                            regions[i] = [list(l) for l in sorted(st)]
        # #87 (Kepler on #80): C10LP_PIN_LE=x,y,N (Quartus's N) pins one LE of the design to that LE (a plane-boundary LE, so its
        # cells are compared with Quartus there): the first cell without a constraint of its own (not the output LE,
        # not pin-fed); region_row.py reads an [x, y, n] entry as that one LE
        if os.environ.get("C10LP_PIN_LE"):
            px_, py_, pn_ = map(int, os.environ["C10LP_PIN_LE"].split(","))
            free = [i for i in sorted(design) if i not in regions and i not in pinned]
            if not free:
                raise SystemExit("C10LP_PIN_LE: no LE without a constraint of its own")
            regions[free[0]] = [[px_, py_, pn_ // 2]]      # N is Quartus's (0, 2, .. 30); region_row's LE index is N / 2
            print(f"pinned {free[0]} to LE X{px_}Y{py_} N{pn_} (C10LP_PIN_LE)", flush=True)
        if chain_pos:
            # F1 (#98): carry-chain cells may use LE13 / LE15, which strict placement otherwise leaves out (region_row.py):
            # a chain runs through consecutive LEs and crosses LABs from LE15. Their outputs leave over their own local
            # line or buffers; an output that can't be routed refuses the design
            regions["_chain"] = sorted(chain_pos)
            # #100: no sum at LE13 / LE15: a chain with pass elements (ynet.pass_carry) starts at LE0, one of up to 13 LEs where
            # it ends at LE12 or below; the others (too long for pass elements, C10LP_CARRY_PASS=0) start anywhere
            starts = {}
            if os.environ.get("C10LP_STRICT") == "1" and os.environ.get("C10LP_CARRY_PASS", "1") != "0":
                passed = {chain_pos[i][0] for i in chain_pos if design[i]["src"].endswith("$pass")}
                starts = {r: [0] if r in passed else list(range(14 - ln)) for r, k, ln in chain_pos.values() if k == 0 and (r in passed or ln <= 13)}
            # a region on a chain member that isn't the start (a pin-fed member's LABs; nextpnr places a chain from its
            # start and doesn't meet a child's region): every member's LAB set, shifted to the start's LAB (a chain
            # longer than a LAB starts k / 16 LABs above member k), intersected, becomes the start's; single-LE
            # entries (the output LE) were already moved to the start above
            for root in sorted({r for r, _k, _l in chain_pos.values()}):
                allow = every = None                     # every: from all the LABs a member can use, not the nearest ones only
                for m, (r, k, ln) in chain_pos.items():
                    if r != root or m not in regions:
                        continue
                    ent = regions[m]
                    if any(len(e) == 3 for e in ent):
                        if m != root:
                            raise SystemExit(f"{m}: an LE constraint on a carry chain member (internal)")
                        continue
                    dy = k // 16 if ln > 16 else 0
                    labs_m = {(e[0], e[1] + dy) for e in ent}
                    allow = labs_m if allow is None else allow & labs_m
                    labs_m = {(x_, y_ + dy) for x_, y_ in whole.get(m, [(e[0], e[1]) for e in ent])}
                    every = labs_m if every is None else every & labs_m
                    if m != root:
                        del regions[m]
                if allow is None:
                    continue
                if root in regions and any(len(e) == 3 for e in regions[root]):
                    keep = [e for e in regions[root] if (e[0], e[1]) in allow]
                    if not keep:
                        raise SystemExit(f"carry chain from {root}: no output-LE candidate in its pin-fed members' LABs")
                    regions[root] = keep
                else:
                    if not allow:
                        # the parts of a chain in different LABs kept the LABs nearest the centre each, and those don't meet
                        allow = set(sorted(every, key=lambda l: (abs(l[0] - cx_) + abs(l[1] - cy_), l))[:4])
                    if not allow:
                        raise SystemExit(f"carry chain from {root}: its pin-fed members share no reachable LAB")
                    regions[root] = [list(l) for l in sorted(allow)]
            for root, les in list(starts.items()):       # the output LE is in this chain: its candidates that fit the rule
                if any(len(e) == 3 for e in regions.get(root, [])):
                    fit = [e for e in regions[root] if e[2] in les]
                    if fit:
                        regions[root] = fit
                    del starts[root]
            regions["_starts"] = starts
        if os.environ.get("C10LP_STRICT") == "1" and os.environ.get("C10LP_TWO", "1") == "1":
            import twobuf                                # #96: an LE that hands out both its outputs goes where both buffers lead somewhere
            read = {b for c in cells.values() for q, bs in c["connections"].items() if c["port_directions"][q] == "input" for b in bs}
            two = [i for i, d in design.items() if d["registered"] and i not in chain_pos and bits.get(d["net"]) in read and bits.get(d["q"]) in read
                   and sum(bits[d["net"]] in c["connections"].get(q, []) for c in cells.values() for q in c["connections"] if c["port_directions"][q] == "input") > 1]
            if two:
                regions["_two"] = {"cells": two, "weak": twobuf.weak()}
                print(f"{len(two)} LEs hand out both outputs: kept to LEs whose two buffers both lead somewhere", flush=True)
        json.dump(regions, open(out.replace(".json", "_regions.json"), "w"), indent=1)
    netnames = {n: {"bits": [b], "hide_name": 0, "attributes": {}} for n, b in bits.items()}
    json.dump({"creator": "c10lp_netlist.py", "modules": {top: {"attributes": {"top": "00000000000000000000000000000001"},
               "ports": {}, "cells": cells, "netnames": netnames}}}, open(out, "w"), indent=1)
    json.dump({"design": design, "phys": phys_of, "out_net": out_net, "clock": clk, "ports": ports, "dirs": dirs,
               "clocks": sorted(clocks), "io": io, "roms": roms, "muls": muls, **({"rams": rams} if rams else {})}, open(out.replace(".json", "_side.json"), "w"),
              indent=1)
    print(f"{len(design)} LEs ({sum(d['registered'] for d in design.values())} registered) -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

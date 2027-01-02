#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Place, route and assemble a Yosys netlist without Quartus: Verilog -> yosys synth_intel -> this -> RBF.

  1. ynet.py: read and pack into LEs (LUT + its register).
  2. place: rank LEs by the number of register outputs in their logic cone (for a counter: the bit order); the LE whose
     register drives the output pin goes to OUT_LE (an LE with a measured output path to D5, outpath.py); the others
     fill LABS in rank order, 16 LEs per LAB.
  3. route: router.py over die-wide LUT-input codes and priced switches; the clock net by our clock rule
     (global -> spine -> row clock buffer -> the region's LAB clock line -> each LAB's clock buffer -> every register).
  4. assemble: asm.py with the output path (outpath.py) and the global E2 clock-tree cells (clockmodel.py --no-lab).
Writes out/ypnr_TOP.rbf, out/ypnr_TOP.rcf (the route description) and out/ypnr_TOP_locs.qsf (the placement).

  ypnr.py NETLIST.json TOP [--labs X,Y;X,Y;...]     (default X8-X10 Y3; must include the output LE's LAB X10Y3)
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import asm  # noqa: E402
import rcfforce as F  # noqa: E402
import router  # noqa: E402
import ynet  # noqa: E402

OUT = os.path.join(HERE, "out")
LABS = [(8, 3), (9, 3), (10, 3)]                 # default; --labs X,Y;X,Y;... (non-adjacent LABs route over wires)
MULTIHOP = False
OUT_LE = (10, 3, 30)
AVOID = os.path.join(OUT, "ypnr_avoid.json")    # resources the legality oracle (Quartus with our .rcf) rejected


def feasible(design: dict, les: dict, cand) -> bool:
    """Every LE has an assignment of its routed inputs to distinct physical inputs with a known candidate source."""
    import itertools
    for i, d in design.items():
        own = d["registered"] and d["q"] in d["inputs"].values()
        sigs = [s for s in d["inputs"].values() if not s.startswith("1'b") and not (d["registered"] and s == d["q"])]
        opts = [{inp for inp, _src in cand(s, les[i]) if not (own and inp == 0)} for s in sigs]
        if any(not o for o in opts):
            return False
        if not any(len(set(c)) == len(c) for c in itertools.product(*opts)):
            return False
    return True


def candidates(design: dict, les: dict):
    """(input, source) candidates per (signal, destination LE), as router.py builds them."""
    import glob
    import switchmodel as S
    dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
    m = S.Model()
    seen_nb = router.seen_neighbour_pairs() if hasattr(router, "seen_neighbour_pairs") else set()
    cache = {}
    avoid = set(json.load(open(AVOID))) if os.path.exists(AVOID) else set()    # rejected by the legality oracle

    def cand(sig, dloc):
        src = next((les[i] for i, d in design.items() if d["net"] == sig or (d["registered"] and d["q"] == sig)), None)
        if src is None:
            return []
        key = (sig, dloc, src)
        if key in cache:
            return cache[key]
        (sx, sy, sn), (dx, dy, dn) = src, dloc
        par = (dn // 2) % 2
        out = []
        if (sx, sy) == (dx, dy):
            out += [(inp, f"LL{sn // 2}") for inp in range(4) if f"LL|{sn // 2}|{inp}|{par}" in dw]
        if dy == sy and abs(dx - sx) <= 1:
            for b in (sn, sn + 1):
                for li in range(38):
                    if (b, dx - sx, li) in seen_nb and f"LE_BUFFER_X{sx}_Y{sy}_N0_I{b}" not in avoid and \
                            m.bits(f"LE_BUFFER_X{sx}_Y{sy}_N0_I{b}", f"LOCAL_INTERCONNECT_X{dx}_Y{dy}_N0_I{li}") is not None:
                        out += [(inp, f"LI{li}") for inp in range(4) if f"LI|{li}|{inp}|{par}" in dw]
        if MULTIHOP and dy == sy and (sx, sy) != (dx, dy):
            for b in (sn, sn + 1):
                for pth in router.wire_paths(m, f"LE_BUFFER_X{sx}_Y{sy}_N0_I{b}", dx, dy, frozenset(avoid)):
                    li = int(pth[-1].rsplit("_I", 1)[1])
                    out += [(inp, f"LI{li}") for inp in range(4) if f"LI|{li}|{inp}|{par}" in dw]
        cache[key] = out
        return out
    return cand


def place(design: dict, out_net: str, tries: int = 400, seed: int = 1):
    """Rank-ordered placement, then random slot shuffles within each LAB until every LE is feasible."""
    import random
    les = place_ranked(design, out_net)
    rnd = random.Random(seed)
    for t in range(tries):
        if feasible(design, les, candidates(design, les)):
            return les, t
        by_lab = collections.defaultdict(list)
        for i, loc in les.items():
            if loc != OUT_LE:
                by_lab[loc[:2]].append(i)
        new = dict(les)
        for lab, insts in by_lab.items():
            slots = [les[i] for i in insts] + [(*lab, n) for n in range(0, 32, 2)
                                               if (*lab, n) not in les.values() and (*lab, n) != OUT_LE]
            rnd.shuffle(slots)
            for i, sl in zip(insts, slots):
                new[i] = sl
        les = new
    raise SystemExit("no feasible placement found")


def place_ranked(design: dict, out_net: str):
    driver = {d["q"] if d["registered"] else d["net"]: i for i, d in design.items()}
    cone = {}

    def regs_in(net, seen):
        i = driver.get(net)
        if i is None or net in seen:
            return set()
        seen.add(net)
        d = design[i]
        out = {d["q"]} if d["registered"] and net == d["q"] else set()
        for v in d["inputs"].values():
            out |= regs_in(v, seen)
        return out

    for i, d in design.items():
        cone[i] = len(set().union(*(regs_in(v, set()) for v in d["inputs"].values())) | ({d["q"]} if d["registered"] else set()))
    out_le = driver[out_net]
    order = sorted((i for i in design if i != out_le), key=lambda i: (cone[i], i))
    slots = [(x, y, n) for x, y in LABS for n in range(0, 32, 2) if (x, y, n) != OUT_LE]
    if len(order) > len(slots):
        raise SystemExit(f"{len(design)} LEs don't fit in {len(LABS)} LABs")
    les = dict(zip(order, slots))
    les[out_le] = OUT_LE
    return les


def clock_block(design: dict, les: dict, sinks=()) -> str:
    """The clock net K~inputclkctrl: global -> spine -> per row: row clock buffer -> the region's LAB clock line ->
    each LAB's clock buffer -> every register.  Registers may span rows and LAB-clock regions: each spine (X12 for
    regions 0 / 13, X29 for 21 / 30) is a branch off GLOBAL_CLK_H, each row a branch off its spine (label on
    GLOBAL_CLK_V), each region of a row a branch off the row buffer.  sinks: further (x, y, dest line) clocked from
    BLK_CLK_BUF_X<x>_Y<y> I5 (the M9K's CLK0)."""
    region = lambda x: 0 if x <= 12 else 13 if x <= 20 else 21 if x <= 29 else 30  # noqa: E731
    spine = lambda x: 12 if x <= 20 else 29  # noqa: E731
    dests = {}
    for i, d in design.items():
        if d["registered"]:
            dests.setdefault(les[i][:2], []).append(f"\tdest = ( {d['src_reg']}, CLK );")
    for x, y, dl in sinks:
        dests.setdefault((x, y), []).append(dl)
    parts, first_h = [], True
    # a spine is two segments: GLOBAL_CLK_V at Y0 feeds rows 1..14, at Y15 rows 15..28 (Quartus's names, rom design)
    for sp, seg in sorted({(spine(x), 0 if y < 15 else 15) for x, y in dests}):
        gv = f"GLOBAL_CLK_V:X{sp}Y{seg}S0I4"
        first_row = True
        for y in sorted({y for x, y in dests if spine(x) == sp and (0 if y < 15 else 15) == seg}):
            rb = f"SCLK_TO_ROWCLK_BUF:X{sp}Y{y}S0I14"
            first_reg = True
            for rg in sorted({region(x) for x, yy in dests if yy == y and spine(x) == sp}):
                lc = f"LAB_CLK:X{rg}Y{y}S0I5"
                first_lab = True
                for (x, yy) in sorted(dests):
                    if yy != y or region(x) != rg or spine(x) != sp:
                        continue
                    bb = f"BLK_CLK_BUF:X{x}Y{y}S0I5"
                    for k, dl in enumerate(sorted(dests[(x, y)])):
                        if k:
                            parts.append(f"\tbranch_point = Label_{bb};\n{dl}")
                            continue
                        if first_lab and first_reg and first_row:
                            head = ("\tCLKBUF_OUT:X0Y14S32I0;\n\tlabel = Label_GLOBAL_CLK_H:X0Y14S0I4, "
                                    "GLOBAL_CLK_H:X0Y14S0I4;\n" if first_h else "\tbranch_point = Label_GLOBAL_CLK_H:X0Y14S0I4;\n")
                            head += f"\tlabel = Label_{gv}, {gv};\n\tlabel = Label_{rb}, {rb};\n\tlabel = Label_{lc}, {lc};\n"
                            first_h = False
                        elif first_lab and first_reg:
                            head = f"\tbranch_point = Label_{gv};\n\tlabel = Label_{rb}, {rb};\n\tlabel = Label_{lc}, {lc};\n"
                        elif first_lab:
                            head = f"\tbranch_point = Label_{rb};\n\tlabel = Label_{lc}, {lc};\n"
                        else:
                            head = f"\tbranch_point = Label_{lc};\n"
                        parts.append(head + f"\tlabel = Label_{bb}, {bb};\n{dl}")
                        first_lab = first_reg = first_row = False
                first_reg = False
            first_row = False
    return "signal_name = K~inputclkctrl {\n" + "\n\n".join(parts) + "\n}\n"


# Quartus's names of the block's output nets (the ending depends on the block's parameters: those in write_netlist)
ROM_NAME = "altsyncram:u|altsyncram_lqt:auto_generated|q_a"


RAM_NAMES = {512: "25d1 45d1 65d1 85d1 a5d1 c5d1 e5d1 g5d1 i5d1", 256: "a5d1 c5d1 e5d1 g5d1 i5d1 k5d1 m5d1 o5d1 q5d1",
             128: "45d1 65d1 85d1 a5d1 c5d1 e5d1 g5d1 i5d1 k5d1", 64: "02d1 22d1 42d1 62d1 82d1 a2d1 c2d1 e2d1 g2d1",
             32: "k1d1 m1d1 o1d1 q1d1 s1d1 u1d1 02d1 22d1 42d1", 16: "m1d1 o1d1 q1d1 s1d1 u1d1 02d1 22d1 42d1 62d1"}


def _nth(name: str, k: int) -> str:
    """The name of block 0's read data, for the design's block k: instance u<k>, contents rom<k>.mif.  Quartus's suffix is a checksum, four
    digits of 0-9a-v, lowest first, that grows by the codes of the characters added to the contents file's name (1 Jan, a build with seven blocks)."""
    return _grown(name, sum(map(ord, str(k))), k) if k else name


def _grown(name: str, by: int, k) -> str:
    m, dig = re.match(r"altsyncram:u\|altsyncram_(\w+):auto_generated\|(q_\w)$", name), "0123456789abcdefghijklmnopqrstuv"
    n = sum(dig.index(c) * 32 ** i for i, c in enumerate(m[1])) + by
    suffix = ""
    while n:
        n, r = divmod(n, 32)
        suffix += dig[r]
    return f"altsyncram:u{k}|altsyncram_{suffix}:auto_generated|{m[2]}"


def ram_name(width: int, depth: int = 512, k: int = 0) -> str:
    """Quartus's name of a RAM's read data; it depends on the size (read from builds of ramp:sdpnWxD, W = 1 to 9).  k: the design's k-th block"""
    if width <= 9:
        return _nth(f"altsyncram:u|altsyncram_{RAM_NAMES[depth].split()[width - 1]}:auto_generated|q_b", k)
    # the checksum has the width's characters in it twice: 54 of 54 names above, and 10 of 10 read from builds of 10 to 36 bits (#96)
    more = 2 * (sum(map(ord, str(width))) - ord("9"))
    return _nth(_grown(f"altsyncram:u|altsyncram_{RAM_NAMES[depth].split()[8]}:auto_generated|q_b", more, ""), k)


def rom_name(k: int = 0) -> str:
    return _nth(ROM_NAME, k)


def block_name(rom: dict, k: int) -> str:
    """for emit()'s memory `rom`, the design's k-th"""
    return ram_name(rom.get("width", 9), rom.get("depth", 512), k) if rom.get("pins") else rom_name(k)




def _block(rom: dict, i_: int, v, clk: str) -> str:
    """write_netlist()'s instance of the design's i_-th memory block"""
    L = []
    if rom.get("pins"):
        # #106: a RAM as the corpus's ramp:sdpold: design has it (write port a, read port b, old data)
        wide = rom.get("width", 9)                       # fewer than 9: the block's upper data pins stay unconnected, as in ramp:sdpnWx512
        q = [v(n) if n else f"rom{i_ or ''}_q{k}" for k, n in enumerate(rom["data"][:wide])]
        if any(not n for n in rom["data"][:wide]):
            L.append("  wire " + ", ".join(x for x, n in zip(q, rom["data"]) if not n) + ";")
        deep = rom.get("depth", 512)                     # fewer than 512: as in ramp:sdpnWxD, the block's address pins 1 and up
        na, first = deep.bit_length() - 1, int(deep < 512)
        bus = {p: "{" + ", ".join(v(rom["pins"][f"{p}{k}"]) for k in reversed(range(wide) if p == "D" else range(first, first + na))) + "}" for p in "ABD"}
        L.append(f"""  altsyncram #(.operation_mode("DUAL_PORT"), .read_during_write_mode_mixed_ports("OLD_DATA"), .width_b({wide}), .widthad_b({na}), .numwords_b({deep}),
    .outdata_reg_b("UNREGISTERED"), .address_reg_b("CLOCK0"), .width_a({wide}), .widthad_a({na}), .numwords_a({deep}), .lpm_type("altsyncram"),
    .ram_block_type("M9K"), .outdata_reg_a("UNREGISTERED"), .init_file("rom{i_ or ''}.mif"), .intended_device_family("Cyclone 10 LP")) u{i_ or ''} (
    .clock0({v(clk)}), .address_a({bus["A"]}), .wren_a({v(rom["pins"]["WE"])}), .data_a({bus["D"]}), .address_b({bus["B"]}),
    .q_b({{{", ".join(reversed(q))}}}));""")
    else:
        # M8: the ROM as the corpus's romx: design has it (same parameters, so Quartus names its nets alike:
        # altsyncram:u|altsyncram_lqt:auto_generated|q_a[k])
        q = [v(n) if n else f"rom{i_ or ''}_q{k}" for k, n in enumerate(rom["data"])]
        if any(not n for n in rom["data"]):
            L.append("  wire " + ", ".join(x for x, n in zip(q, rom["data"]) if not n) + ";")
        L.append(f"""  altsyncram #(.operation_mode("ROM"), .width_a(9), .widthad_a(9), .numwords_a(512),
    .lpm_type("altsyncram"), .ram_block_type("M9K"), .outdata_reg_a("UNREGISTERED"),
    .init_file("rom{i_ or ''}.mif"), .intended_device_family("Cyclone 10 LP")) u{i_ or ''} (
    .clock0({v(clk)}), .address_a({{{", ".join(v(a) if a else "1'b0" for a in reversed(rom["addr"]))}}}),
    .q_a({{{", ".join(reversed(q))}}}));""")
    return "\n".join(L)


def mifs(top: str) -> list:
    """(the name the check netlist has for it, the file) of each memory block's contents"""
    fs = {0: os.path.join(OUT, f"ypnr_{top}.mif")}
    fs |= {int(m[1]): f for f in glob.glob(os.path.join(OUT, f"ypnr_{top}.*.mif")) if (m := re.search(r"\.(\d+)\.mif$", f))}
    return [(f"rom{k or ''}.mif", f) for k, f in sorted(fs.items()) if os.path.exists(f)]


def write_netlist(design: dict, ports: dict, dirs: dict, clocks: set, path: str, rom=None, mul=None):
    """The packed design as a WYSIWYG netlist (module fuzz_top), so Quartus sees exactly our LEs: one lcell_comb per LE
    (dont_touch) and one dffeas per register, nets as wires.  Used only for the check build."""
    v = lambda n: n                                   # net names as in the routing description
    port_net = {p: bits[0] for p, bits in ports.items()}
    # the Vidor's test inputs A..D are always declared, used or not, as in the all-zero baseline: a Quartus build
    # with fewer configures the unused pads differently (frame 30), and its periphery would then differ from ours
    spare = [p for p in "ABCD" if p not in ports]
    L = ["module fuzz_top(" + ", ".join([f"{dirs[p]} wire {p}" for p in ports] + [f"input wire {p}" for p in spare]) + ");"]
    nets = set()
    for d in design.values():
        nets |= {x for x in d["inputs"].values() if not x.startswith("1'b")} | {d["net"]} | ({d["q"]} if d["q"] else set())
    nets |= set(clocks)
    L += [f"  wire {v(n)};" for n in sorted(nets)]
    for p, n in port_net.items():
        L.append(f"  assign {v(n)} = {p};" if dirs[p] == "input" else f"  assign {p} = {v(n)};")
    if len(clocks) > 1:                                  # one clock only: refuse, don't merge them (issue #14)
        raise SystemExit(f"{len(clocks)} clock nets ({', '.join(sorted(clocks))}): only one clock is supported")
    clk = next(iter(clocks))
    for i, d in sorted(design.items()):
        conns = ", ".join(f".{p.lower()}({v(x)})" for p, x in sorted(d["inputs"].items()))
        ar = d.get("arith")
        if ar:
            # F1 (#98): an arithmetic LE, as Quartus's own counters (templates/cnt4c): the sum's c from the carry-in,
            # the chain's carry nets on cin / cout (datad unconnected: the sum is the mask's upper half)
            # datad tied to 1 here: Quartus refuses a mask that depends on an unconnected input (error 14038), and its
            # own counters tie it so; in our bitstream d is left unconnected, which reads 1
            cc = (["\.datad(1'b1)"[1:]] if "DATAD" not in d["inputs"] else []) \
                + ([f".cin({v(ar['cin'])})"] if ar.get("cin") else []) + ([f".cout({v(ar['cout'])})"] if ar.get("cout") else [])
            conns = ", ".join(([conns] if conns else []) + cc)
        sumc = "cin" if ar else "datac"
        L.append(f"  cyclone10lp_lcell_comb #(.lut_mask(16'h{d['mask']:04X}), .sum_lutc_input(\"{sumc}\"), .dont_touch(\"on\"))"
                 f" {i} ({conns + ', ' if conns else ''}.combout({v(d['net'])}));")
        if d["registered"]:
            L.append(f"  dffeas {d['src_reg']} (.d({v(d['net'])}), .clk({v(clk)}), .q({v(d['q'])}), .ena({v(d.get('ena', "1'b1"))}), .clrn({v(d.get('clrn', "1'b1"))}),"
                     f" .prn(1'b1), .sclr({v(d.get('sclr', "1'b0"))}), .aload(1'b0), .asdata(1'b0), .sload(1'b0));")
    for i_, rom in enumerate(rom or []):
        L.append(_block(rom, i_, v, clk))
    if mul:
        # M10: the multiplier as the corpus's mulx: design has it (mac_mult "mm" -> o, mac_out "mo" -> po)
        L.append("  wire [35:0] o, po;")
        a = ", ".join(v(x) if not x.startswith("1'b") else "1'b0" for x in reversed(mul["a"]))
        b = ", ".join(v(x) if not x.startswith("1'b") else "1'b0" for x in reversed(mul["b"]))
        L.append(f"""  cyclone10lp_mac_mult #(.dataa_width(18), .datab_width(18), .dataa_clock("none"), .datab_clock("none"),
    .signa_clock("none"), .signb_clock("none")) mm (
    .dataa({{{a}}}), .datab({{{b}}}), .signa(1'b0), .signb(1'b0), .clk({v(clk)}), .aclr(1'b0), .ena(1'b1), .dataout(o));
  cyclone10lp_mac_out #(.dataa_width(36), .output_clock("none")) mo (.dataa(o), .clk({v(clk)}), .aclr(1'b0), .ena(1'b1), .dataout(po));""")
        for k, q in enumerate(mul["y"]):
            if q:
                L.append(f"  assign {v(q)} = po[{k}];")
    L.append("endmodule")
    open(path, "w").write("\n".join(L) + "\n")


def main() -> int:
    global LABS, MULTIHOP
    path, top = sys.argv[1], sys.argv[2]
    if "--labs" in sys.argv:
        LABS = [tuple(map(int, t.split(","))) for t in sys.argv[sys.argv.index("--labs") + 1].split(";")]
        if OUT_LE[:2] not in LABS:
            raise SystemExit(f"--labs must include the output LE's LAB {OUT_LE[:2]}")
        xs = sorted(x for x, _ in LABS)
        MULTIHOP = any(b - a > 1 for a, b in zip(xs, xs[1:]))
    luts, regs, ports, dirs = ynet.read(path, top)
    design, clocks = ynet.pack(luts, regs)
    for i, d in design.items():                       # our netlist names: LUT le<k>, register r_le<k>
        d["src"] = i
        if d["registered"]:
            d["src_reg"] = f"r_{i}"
    out_ports = [p for p, dr in dirs.items() if dr == "output"]
    out_net = ports[out_ports[0]][0]
    dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
    avoid = set(json.load(open(AVOID))) if os.path.exists(AVOID) else set()
    # a feasible placement (every input has a candidate) can still fail to route when signals compete for one wire:
    # then another placement (multi-hop only; the default flow keeps its one placement)
    for seed in range(1, 41 if MULTIHOP else 2):
        les, tries = place(design, out_net, seed=seed)
        print(f"placement feasible after {tries} shuffles (seed {seed})")
        rcf, choice = router.route(top, les, "", None, dw, insts=design, avoid=avoid, multihop=MULTIHOP)
        if rcf is not None:
            break
    if rcf is None:
        raise SystemExit("no routing with known switches and die-wide codes")
    a = emit(top, design, les, rcf, ports, dirs, clocks, out_net, dw)
    print(f"{len(design)} LEs placed in {len(LABS)} LABs; {len(choice)} LUT inputs routed; not modelled: {dict(a.unknown)}; "
          f"die-wide codes used: {a.used_dw} -> out/ypnr_{top}.rbf")
    return 0


def emit(top, design, les, rcf, ports, dirs, clocks, out_net, dw, outpath=None, extra=(), cells_v=None,
         clock_sinks=(), post=None, rom=None, mul=None):
    """From a placement and the LUT-input routes (.rcf text): add the output path and the clock, assemble, and write
    out/ypnr_TOP.{rcf,rbf,v} and out/ypnr_TOP_locs.qsf (also used by the nextpnr flow, nextpnr/npnr2asm.py).
    outpath: a D5 path from the pin path library (LE buffer ... I/O block line, BLOCK_INPUT_MUX) instead of OUT_LE's
    measured one; its hops are priced like any route, plus the block mux's line select (out/d5mux.json).  extra:
    further cells to set (the input pads' IOIBUF -> IO_DATAIN selects).  cells_v: {(frame, byte, plane): value} to
    write as well (the M9K's taps, address muxes, mode and clock); clock_sinks: further clock destinations (x, y,
    dest line) for clock_block; post: a function applied to the finished bytes (the M9K's contents, whose header
    weights differ); rom: a list of {"site": (x, y), "addr": [9 nets], "data": [9 nets or None], "init": [512 words]} for the
    check build's netlist (altsyncrams "u", "u1", .. at the sites, contents in ypnr_TOP.mif, ypnr_TOP.1.mif, ..); mul: {"site": (x, y), "a" / "b":
    [18 nets or 1'b0], "y": [36 nets or None]} for a multiplier (mac_mult "mm" + mac_out "mo" at the site)."""
    mux_clear = set()
    if outpath:
        mux = json.load(open(os.path.join(OUT, "d5mux.json")))
        sel = {tuple(c) for c in mux["select"][outpath[-2].rsplit("_I", 1)[1]]}
        op = {"path": outpath, "cells": sorted(sel | set(map(tuple, extra)))}
        mux_clear = {tuple(c) for c in mux["cells"]} - sel
    else:
        op = json.load(open(os.path.join(OUT, "outpath_%d_%d_%d.json" % OUT_LE)))
    path_ = [p for p in op["path"] if not p.startswith("LCCOMB")]
    branch = "".join(f"\t{F.rcf_name(n)};\n" for n in path_) + "\tdest = ( Q~output, I );\n"
    head = "signal_name = %s {\n" % out_net
    if head in rcf:
        # the output net already has routed branches (nextpnr: a register's own feedback over a buffer and a line):
        # one block per signal, or the parser keeps only the last.  If they already use the D5 path's buffer, branch
        # from its label (a resource listed twice is an RCF error: cnt_en, buffer 31)
        b0 = rcf.index(head)
        i = rcf.index("\n}", b0)
        # branch from the last resource of the D5 path's prefix already written in this block (not just its buffer:
        # a branch sharing the buffer and the next C4 listed that C4 twice, an RCF error that made Quartus reroute
        # the net: 2026-12-05/06, C4:X5Y9S0I22 and C4:X4Y9S0I22, eight cross-checks)
        blk = rcf[b0:i]
        share = 0
        while share < len(path_) and f"label = Label_{F.rcf_name(path_[share])}," in blk:
            share += 1
        if share:
            branch = (f"\tbranch_point = Label_{F.rcf_name(path_[share - 1])};\n"
                      + "".join(f"\t{F.rcf_name(n)};\n" for n in path_[share:]) + "\tdest = ( Q~output, I );\n")
        rcf = rcf[:i] + "\n\n" + branch.rstrip("\n") + rcf[i:]
    else:
        rcf += head + branch + "}\n"
    rcf += clock_block(design, les, clock_sinks)
    open(os.path.join(OUT, f"ypnr_{top}.rcf"), "w").write(rcf)
    aliases = {f"{p}~input": ports[p][0] for p in ports if dirs[p] == "input"}
    if mul:
        aliases.update({f"po[{k}]": q for k, q in enumerate(mul["y"]) if q})   # M10: the multiplier's outputs
    if rom:
        # the ROM's data nets go by Quartus's names in the .rcf (npnr2asm.py); the LUT inputs match by signal
        aliases.update({f"{block_name(r_, i_)}[{k}]": q for i_, r_ in enumerate(rom) for k, q in enumerate(r_["data"]) if q})
    a = asm.assemble(top, rcf, les, None, None, dw, insts=design, aliases=aliases)
    # #73: the output path as a feature (OUT_LE's measured path, or a pin-library path's D5 block-input line)
    a.outpath_feature = (("OUTPATH", "OUT_LE") if not outpath else
                         ("OUTPATH", "D5", outpath[-2].rsplit("_I", 1)[1]) if not extra else None)
    cells = {tuple(c) for c in op["cells"]}
    a.clear |= mux_clear
    glob_ = {(f, p, b): v for f, p, b, v in json.load(open(os.path.join(OUT, "clockmodel_blink24p_from_blink24q_global.json")))}
    for c, v_ in (cells_v or {}).items():              # M8: the M9K's cells (npnr2asm.py), decided like routes
        (a.set if v_ else a.clear).add(c)
    data = asm.finish(a, top, les, cells, glob_, {}, True)
    fasm_text = a.fasm_text
    if post:
        data = post(data)
        fasm_text += "# NOTE: a post-assembly patch was applied to the .rbf; it is not part of this list (#73)\n"
    open(os.path.join(OUT, f"ypnr_{top}.rbf"), "wb").write(data)
    open(os.path.join(OUT, f"ypnr_{top}.fasm"), "w").write(fasm_text)            # #73: the design's feature list
    write_netlist(design, ports, dirs, clocks, os.path.join(OUT, f"ypnr_{top}.v"), rom, mul)
    for _n, f_ in mifs(top):
        os.remove(f_)
    for i_, r_ in enumerate(rom or []):
        import xdev
        open(os.path.join(OUT, f"ypnr_{top}{f'.{i_}' if i_ else ''}.mif"), "w").write(
            xdev.rom_mif(r_["init"][256 - r_["depth"]:] if r_.get("x36") else r_["init"] if r_.get("depth", 512) == 512 else r_["init"][512 - 2 * r_["depth"]::2], r_.get("width", 9)))
    with open(os.path.join(OUT, f"ypnr_{top}_locs.qsf"), "w") as f:
        for i, (x, y, n) in sorted(les.items(), key=lambda kv: kv[1]):
            d = design[i]
            f.write(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{n} -to "{d["src"]}"\n')
            if d["registered"]:
                f.write(f'set_location_assignment FF_X{x}_Y{y}_N{n + 1} -to "{d["src_reg"]}"\n')
        for i_, r_ in enumerate(rom or []):
            f.write(f'set_location_assignment M9K_X{r_["site"][0]}_Y{r_["site"][1]}_N0 -to "u{i_ or ''}"\n')
        if mul:
            f.write(f'set_location_assignment DSPMULT_X{mul["site"][0]}_Y{mul["site"][1]}_N0 -to "mm"\n')
            f.write(f'set_location_assignment DSPOUT_X{mul["site"][0]}_Y{mul["site"][1]}_N2 -to "mo"\n')
    return a


if __name__ == "__main__":
    sys.exit(main())

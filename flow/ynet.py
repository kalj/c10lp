#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Read a Yosys netlist (synth_intel -family cyclone10lp -nodsp -nobram; write_json) and pack it into LEs.

Cells: cyclone10lp_lcell_comb (lut_mask, dataa..datad, combout), dffeas (d, q, clk, ena, clrn, sclr; prn/aload tied
off) and leftover $not (folded into a LUT, mask 5555 on dataa).  An LE is a LUT plus, optionally, the register its
combout drives when that is the LUT's only load.  Nets are named by Yosys bit numbers ("n123"); constants are "1'b0"
and "1'b1".  Output: a design dict in the form asm.py and router.py use for templates:
  {instance: {"mask": int, "inputs": {"DATAA": net, ...}, "net": LUT output net, "registered": bool, "q": reg net,
              "ena" / "clrn" / "sclr": clock enable / async clear / sync clear net (only when not tied off)}}
plus the clock net, the input and output ports.

  ynet.py NETLIST.json TOP
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys

PORT = {"dataa": "DATAA", "datab": "DATAB", "datac": "DATAC", "datad": "DATAD"}


def bitname(b):
    if b in ("0", "1"):
        return f"1'b{b}"
    if not isinstance(b, int):
        raise SystemExit(f"a connection to {b!r}: not a net, 0 or 1 (an undefined value in the source?)")
    return f"n{b}"


def read(path: str, top: str):
    m = json.load(open(path))["modules"][top]
    ports = {name: [bitname(b) for b in p["bits"]] for name, p in m["ports"].items()}
    dirs = {name: p["direction"] for name, p in m["ports"].items()}
    luts, regs = {}, {}
    for name, c in m["cells"].items():
        conn = {k: bitname(v[0]) for k, v in c["connections"].items() if v}
        if c["type"] == "cyclone10lp_lcell_comb":
            if c["parameters"].get("sum_lutc_input", "datac") != "datac":
                raise SystemExit(f"{name}: a LUT cell in arithmetic mode (sum_lutc_input) not supported")
            mask = c["parameters"]["lut_mask"]
            mask = int(mask, 2) if set(mask) <= {"0", "1"} else int(mask, 16)
            ins = {PORT[k]: v for k, v in conn.items() if k in PORT}
            # constant inputs folded into the mask (the LUT no longer depends on them): Quartus and our assembler
            # put a constant on different physical inputs when the others are permuted (rom design: datac/datad 1)
            for p_, v in list(ins.items()):
                if v in ("1'b0", "1'b1"):
                    k = "ABCD".index(p_[-1])
                    val = v == "1'b1"
                    mask = sum((mask >> ((i & ~(1 << k)) | (val << k)) & 1) << i for i in range(16))
                    del ins[p_]
            luts[name] = dict(mask=mask, inputs=ins, out=conn["combout"])
        elif c["type"] == "$not":
            luts[name] = dict(mask=0x5555, inputs={"DATAA": conn["A"]}, out=conn["Y"])
        elif c["type"] == "dffeas":
            if c["parameters"].get("power_up", "low") not in ("low", "dontcare"):
                # the device clears every register at configuration; the value was dropped silently, and the design certified (#108)
                raise SystemExit(f"{name}: a register that starts at 1 (power_up {c['parameters']['power_up']}): the device starts "
                                 "every register at 0; use a reset, or store the inverse")
            for tie, want in (("prn", "1'b1"), ("aload", "1'b0"), ("sload", "1'b0")):
                if conn.get(tie, want) != want:
                    raise SystemExit(f"{name}: {tie} = {conn[tie]} not supported yet")
            regs[name] = dict(d=conn["d"], q=conn["q"], clk=conn["clk"])
            for ctl, idle in (("ena", "1'b1"), ("clrn", "1'b1"), ("sclr", "1'b0")):   # enable, async / sync clear
                if conn.get(ctl, idle) != idle:
                    regs[name][ctl] = conn[ctl]
        elif c["type"] == "C10LP_ALU":
            # F1 (#98): one LE in arithmetic mode (yosys/c10lp_alu_sim.v): sum = M[8 + a + 2b + 4cin], carry-out =
            # M[a + 2b + 4cin]; a constant A / B is folded into the mask (both halves alike), CI is the chain's
            # dedicated carry (absent at a chain start), CO the dedicated carry-out
            mask = c["parameters"]["MASK"]
            mask = int(mask, 2) if set(mask) <= {"0", "1"} else int(mask, 16)
            ins = {}
            for k, port in ((0, "A"), (1, "B")):
                v = conn.get(port, "1'b0")
                if v in ("1'b0", "1'b1"):
                    val = v == "1'b1"
                    mask = sum((mask >> ((i & ~(1 << k)) | (val << k)) & 1) << i for i in range(16))
                else:
                    ins["DATA" + "AB"[k]] = v
            start = str(c["parameters"].get("CHAIN_START", "0")).strip("'") in ("1", "00000000000000000000000000000001")
            ci = conn.get("CI")
            luts[name] = dict(mask=mask, inputs=ins, out=conn["S"],
                              arith=dict(cin=None if start or ci in (None, "1'b0", "1'b1") else ci,
                                         cout=conn.get("CO"), start=start))
        elif c["type"] in ("C10LP_M9K_ROM", "C10LP_M9K_RAM", "C10LP_M9K_RAMW"):
            continue                                       # M8: an M9K ROM (yosys/c10lp_m9k.txt), read by roms(); a RAM (#106), by rams()
        elif c["type"] == "C10LP_MUL18":
            continue                                       # M10: an embedded multiplier (c10lp_mul_map.v), muls()
        else:
            raise SystemExit(f"cell type {c['type']} not supported yet")
    return luts, regs, ports, dirs


def chains(luts: dict, regs: dict, ports: dict) -> tuple[list, set]:
    """F1 (#98): the carry chains of a netlist read by read(): each chain as its arithmetic LEs in order (start first),
    and the carry-out nets read by anything other than the next LE's dedicated carry-in (those need the carry brought
    out through an extra LE in hardware).  Stops on a malformed chain (a carry-in driven by no carry-out, a branch)."""
    ar = {n: L for n, L in luts.items() if L.get("arith")}
    by_cout = {L["arith"]["cout"]: n for n, L in ar.items() if L["arith"]["cout"]}
    nxt = {}
    for n, L in ar.items():
        ci = L["arith"]["cin"]
        if ci is None:
            continue
        if ci not in by_cout:
            raise SystemExit(f"{n}: carry-in {ci} is driven by no carry-out (a chain must be fed from the chain)")
        prev = by_cout[ci]
        if prev in nxt:
            raise SystemExit(f"{prev}: carry-out feeds two carry-ins ({nxt[prev]}, {n}): a branching chain")
        nxt[prev] = n
    out, seen = [], set()
    for n, L in sorted(ar.items()):
        if L["arith"]["cin"] is None:
            ch = [n]
            while ch[-1] in nxt:
                ch.append(nxt[ch[-1]])
            out.append(ch); seen |= set(ch)
    if seen != set(ar):
        raise SystemExit(f"carry chain without a start: {sorted(set(ar) - seen)[:3]}")
    read_by = {v for L in luts.values() for v in L["inputs"].values()} | {r["d"] for r in regs.values()} \
        | {v for r in regs.values() for k, v in r.items() if k in ("ena", "clrn", "sclr")} \
        | {b for bits in ports.values() for b in bits}
    used = {c for c in by_cout if c in read_by}
    return out, used


PASS_LES = (13, 15)                                        # LEs whose output buffers have few certified exits (#100)


LUT_IN = {("C10LP_ALU", "A"), ("C10LP_ALU", "B"), *(("cyclone10lp_lcell_comb", f"data{x}") for x in "abcd")}


def drop_idle(path: str, top: str) -> int:
    """#96: a carry chain's first elements that have constant inputs (the low bits of a program counter + 4) are left out; the
    next element starts the chain, with the constant carry folded into its mask.  In Yosys's netlist itself, as pass_carry(), so the source check
    sees it.  Besides the LEs, this avoids a form in which Quartus counts the carry's alternating polarity otherwise than flow/asm.py (the same
    function, but every mask of the chain differs: PicoRV32, 1 Jan 2027).  -> the number of elements left out."""
    net = json.load(open(path))
    mod = net["modules"][top]
    cells = mod["cells"]
    alus = {n: c for n, c in cells.items() if c["type"] == "C10LP_ALU"}
    if not alus:
        return 0
    used = {}                                            # {net bit: readers}
    for n, c in cells.items():
        for q, bs in c["connections"].items():
            if c["port_directions"][q] == "input":
                for b in bs:
                    used.setdefault(b, []).append((n, q))
    pins = {b for p in mod["ports"].values() if p["direction"] == "output" for b in p["bits"]}
    gone = 0
    for n in [n for n, c in alus.items() if int(c["parameters"]["CHAIN_START"], 2)]:
        while True:
            c = cells[n]
            con = c["connections"]
            a, b = con["A"][0], con["B"][0]
            s_, co = con["S"][0], con["CO"][0]
            if a not in ("0", "1") or b not in ("0", "1") or s_ in pins or co in pins or len(used.get(co, ())) != 1 or used[co][0][1] != "CI":
                break
            nxt = used[co][0][0]
            if cells[nxt]["type"] != "C10LP_ALU":
                break
            # its sum is a constant too, which Yosys couldn't see: the LUTs that read it get the constant (read() folds it into their masks)
            reads = used.get(s_, [])
            if any((cells[k]["type"], q) not in LUT_IN for k, q in reads):
                break
            for k, q in reads:
                cells[k]["connections"][q] = [str(int(c["parameters"]["MASK"], 2) >> (8 | int(a) | int(b) << 1) & 1)]
            v = int(c["parameters"]["MASK"], 2) >> (int(a) | int(b) << 1) & 1      # a chain start's mask doesn't depend on its carry-in
            m = int(cells[nxt]["parameters"]["MASK"], 2)
            cells[nxt]["parameters"]["MASK"] = format(sum((m >> (i & ~4 | v << 2) & 1) << i for i in range(16)), "016b")
            cells[nxt]["parameters"]["CHAIN_START"] = format(1, "032b")
            cells[nxt]["connections"]["CI"] = ["0"]
            del cells[n]
            gone += 1
            n = nxt
    if gone:
        json.dump(net, open(path, "w"), indent=1)
    return gone


def pass_carry(path: str, top: str, max_len: int = 48, skip_output: bool = False) -> int:
    """#100: long carry chains skip LE13 / LE15, whose sums rarely route over certified switches: an element that only
    passes the carry on (carry-out = carry-in for any a, b; its sum read by nothing) is put there, in Yosys's netlist
    itself, so the source check, the decompile proof and Quartus's build all see it.  Chains of up to 13 LEs stay as they
    are (c10lp_netlist.py keeps them off the two LEs), and so does one that would grow past max_len, the longest chain
    validated.  skip_output: nor the chain with a member that drives an output pin (few LEs reach the pin, and the shifted
    member may miss them all).  Rewrites the file; -> the number of elements added."""
    luts, regs, ports, dirs = read(path, top)
    pins = {b for p, bits in ports.items() if dirs[p] == "output" for b in bits}
    pins |= {r["d"] for r in regs.values() if r["q"] in pins}
    if not any(L.get("arith") for L in luts.values()):
        return 0
    net = json.load(open(path))
    mod = net["modules"][top]
    cells, names = mod["cells"], mod["netnames"]
    top_bit = max([b for n in names.values() for b in n["bits"] if isinstance(b, int)]
                  + [b for c in cells.values() for v in c["connections"].values() for b in v if isinstance(b, int)])
    read_by = {v for L in luts.values() for v in L["inputs"].values()} | {r["d"] for r in regs.values()} \
        | {v for r in regs.values() for k, v in r.items() if k in ("ena", "clrn", "sclr")}
    added = 0
    for ch in chains(luts, regs, ports)[0]:
        n = len(ch) + (luts[ch[-1]]["arith"]["cout"] in read_by)      # a carry-out read by logic takes one more LE (pack())
        slots = [s for s in range(2 * n + 2) if s % 16 not in PASS_LES][:n]
        if slots[-1] + 1 > max_len or (skip_output and pins & {luts[c]["out"] for c in ch}):
            continue
        for i, s in enumerate(slots[:-1]):
            if slots[i + 1] == s + 1:
                continue
            # the element takes over the old carry-out net, so whatever reads it (the next LE, logic) needs no change
            prev, old = cells[ch[i]], cells[ch[i]]["connections"]["CO"]
            carry, total = top_bit + 1, top_bit + 2
            top_bit += 2
            prev["connections"]["CO"] = [carry]
            name = f"{ch[i]}$pass"
            cells[name] = dict(hide_name=1, type="C10LP_ALU", attributes={}, parameters={"MASK": format(0xF0F0, "016b"), "CHAIN_START": "0" * 32},
                               port_directions={"A": "input", "B": "input", "CI": "input", "S": "output", "CO": "output"},
                               connections={"A": ["0"], "B": ["0"], "CI": [carry], "S": [total], "CO": old})
            for net_, b in ((f"{name}_ci", carry), (f"{name}_s", total)):
                names[net_] = dict(hide_name=1, bits=[b], attributes={})
            added += 1
    if added:
        json.dump(net, open(path, "w"), indent=1)
    return added


def buffer_output(path: str, top: str) -> int:
    """#100: an output pin driven by a member of a carry chain (a counter's top bit) gets an LE of its own that only passes the
    signal on.  Few LEs reach the pin, and the member's place in its chain is fixed, so it may be none of them.  Rewrites Yosys's
    netlist, as pass_carry(); -> the number of LEs added."""
    luts, regs, ports, dirs = read(path, top)
    chained = {L["out"] for L in luts.values() if L.get("arith")}
    chained |= {r["q"] for r in regs.values() if r["d"] in chained}
    net = json.load(open(path))
    mod = net["modules"][top]
    top_bit = max([b for n in mod["netnames"].values() for b in n["bits"] if isinstance(b, int)]
                  + [b for c in mod["cells"].values() for v in c["connections"].values() for b in v if isinstance(b, int)])
    added = 0
    for p, bits in ports.items():
        if dirs[p] != "output" or not chained & set(bits):
            continue
        old = list(mod["ports"][p]["bits"])
        for i, b in enumerate(bits):
            if b not in chained:
                continue
            top_bit += 1
            mod["cells"][f"{p}_{i}$pass"] = dict(
                hide_name=1, type="cyclone10lp_lcell_comb", attributes={}, parameters={"lut_mask": format(0xFF00, "016b"), "sum_lutc_input": "datac"},
                port_directions={"dataa": "input", "datab": "input", "datac": "input", "datad": "input", "combout": "output"},
                connections={"dataa": ["1"], "datab": ["1"], "datac": ["1"], "datad": [old[i]], "combout": [top_bit]})
            mod["ports"][p]["bits"][i] = top_bit
            added += 1
        # the pin's name goes with the pin; the chain's net keeps a name, for the proofs' pairing of registers
        mod["netnames"][f"{p}$chain"] = dict(hide_name=1, bits=old, attributes=mod["netnames"].get(p, {}).get("attributes", {}))
        mod["netnames"][p] = dict(hide_name=0, bits=list(mod["ports"][p]["bits"]), attributes={})
    if added:
        json.dump(net, open(path, "w"), indent=1)
    return added


def roms(path: str, top: str) -> dict:
    """M8: the netlist's M9K ROMs: {name: {"init": 512 words of 9 bits (x = 0), "addr": [9 nets or 1'b0/1'b1],
    "clk": net, "data": [9 nets or None]}}."""
    m = json.load(open(path))["modules"][top]
    out = {}
    for name, c in m["cells"].items():
        if c["type"] != "C10LP_M9K_ROM":
            continue
        init = c["parameters"]["INIT"].replace("x", "0")
        bits = [int(b) for b in reversed(init)]           # LSB first: word w bit k = bits[9 * w + k]
        words = [sum(bits[9 * w + k] << k for k in range(9)) for w in range(512)]
        con = c["connections"]
        out[name] = dict(init=words, addr=[bitname(b) for b in con["PORT_R_ADDR"]],
                         clk=bitname(con["PORT_R_CLK"][0]), data=[bitname(b) for b in con["PORT_R_RD_DATA"]])
    return out


def _readers(mod: dict, cell: dict) -> set:
    """every net bit that a port or a cell names, `cell`'s own read data left out"""
    used = {b for p in mod["ports"].values() for b in p["bits"]}
    return used | {b for c in mod["cells"].values() for p, bits in c["connections"].items() if c is not cell or p != "PORT_R_RD_DATA" for b in bits}


def pack_unread(path: str, top: str) -> int:
    """Rewrite the netlist at `path`: a RAM's data bits that nothing reads are taken out and the others move down, as Quartus does (#96, benny's 480
    builds with 12 of 36 bits unread); otherwise its build of our netlist has other columns.  The proof against the source runs on the result.
    Returns the number of bits taken out."""
    d, n = json.load(open(path)), 0
    mod = d["modules"][top]
    for c in mod["cells"].values():
        if c["type"] not in ("C10LP_M9K_RAM", "C10LP_M9K_RAMW"):
            continue
        con, used = c["connections"], _readers(mod, c)
        q, w = con["PORT_R_RD_DATA"], con["PORT_W_WR_DATA"]
        keep = [k for k, b in enumerate(q) if b in used]
        out = [k for k in range(len(q)) if k not in keep]
        live = [k for k in out if not isinstance(w[k], str)]
        if not keep or not live and keep == list(range(len(keep))):
            continue
        words = (256 if len(q) == 36 else 512)
        init = c["parameters"]["INIT"].rjust(len(q) * words, "x")[::-1]           # bit 0 first
        c["parameters"]["INIT"] = "".join("".join(init[len(q) * a + k] for k in keep) + "x" * len(out) for a in range(words))[::-1]
        con["PORT_R_RD_DATA"], con["PORT_W_WR_DATA"] = [q[k] for k in keep + out], [w[k] for k in keep] + ["x"] * len(out)
        n += len(out)
    if n:
        json.dump(d, open(path, "w"))
    return n


def ram_width(cell: dict, mod: dict) -> int:
    """How many data pins of a C10LP_M9K_RAM (or RAMW, 36 bits) cell the design needs, counted from pin 0: above them every data input is constant or undefined and
    nothing reads the output, so those columns of the block can't matter (#106)."""
    d, q = (cell["connections"][p] for p in ("PORT_W_WR_DATA", "PORT_R_RD_DATA"))
    used = _readers(mod, cell)
    w = len(d)
    while w > 1 and isinstance(d[w - 1], str) and q[w - 1] not in used:
        w -= 1
    return w


def rams(path: str, top: str) -> dict:
    """#106: the netlist's M9K RAMs (one write port, one read port): {name: {"init": 512 words of 9 bits (x = 0), "clk": net, "pins": {"A0".."A8"
    the write address, "B0".."B8" the read address, "D0".."D8" the data, "WE"}: nets or 1'b0 / 1'b1, "data": [9 nets], "width": data pins
    used, "depth": words}}.  Pins and words are the block's: with fewer than 512 words some address pins are None.  One clock, or stop.  A data pin above the width is None, its column of the contents 0."""
    # C10LP_M9K_RAMW (#96): up to 36 data pins, "init" the 256 words of 36 bits as the block has them, "x36" true.
    out = {}
    mod = json.load(open(path))["modules"][top]
    for name, c in mod["cells"].items():
        if c["type"] not in ("C10LP_M9K_RAM", "C10LP_M9K_RAMW"):
            continue
        big = c["type"] == "C10LP_M9K_RAMW"
        full, na = (36, 8) if big else (9, 9)
        con, bits = c["connections"], [int(b) for b in reversed(c["parameters"]["INIT"].replace("x", "0"))]
        clocks = {bitname(con[p][0]) for p in ("CLK_C", "PORT_R_CLK", "PORT_W_CLK")}
        if len(clocks) != 1:
            raise SystemExit(f"{name}: a RAM with more than one clock ({', '.join(sorted(clocks))}) isn't supported")
        wide = ram_width(c, mod)
        pins = {f"{p}{k}": None if p == "D" and k >= wide else bitname(b)
                for p, port in (("A", "PORT_W_ADDR"), ("B", "PORT_R_ADDR"), ("D", "PORT_W_WR_DATA")) for k, b in enumerate(con[port])}
        bits += [0] * (full * (1 << na) - len(bits))
        init = [sum(bits[full * w + k] << k for k in range(wide)) for w in range(1 << na)]
        # a memory of 256 words or fewer, its top address bits 0: the block's other layout (lib/m9kblock.py X36_MODES)
        n = max([k + 1 for p in "AB" for k in range(na) if pins[f"{p}{k}"] != "1'b0"], default=0)
        if n < 9:
            if n < 4:
                raise SystemExit(f"{name}: a RAM of {1 << n} words: 16 is the fewest supported")
            pins.update({f"{p}{k}": pins[f"{p}{k - 1}"] if 1 <= k <= n else None for p in "AB" for k in reversed(range(9))})
            init = [init[w - 256 + (1 << n)] if w >= 256 - (1 << n) else 0 for w in range(256)] if big else \
                [init[(w - 512 + (2 << n)) // 2] if w >= 512 - (2 << n) and w % 2 == 0 else 0 for w in range(512)]
        out[name] = dict(init=init, clk=clocks.pop(), width=wide, depth=1 << n, x36=big,
                         pins={**pins, "WE": bitname(con["PORT_W_WR_EN"][0])}, data=[bitname(b) for b in con["PORT_R_RD_DATA"]])
    return out


def block_reads(path: str, top: str) -> set:
    """The nets that memory blocks and multipliers read (their clocks left out), for pack()."""
    return {bitname(b) for c in json.load(open(path))["modules"][top]["cells"].values()
            if c["type"] in ("C10LP_M9K_ROM", "C10LP_M9K_RAM", "C10LP_M9K_RAMW", "C10LP_MUL18")
            for p, bits in c["connections"].items() if p not in ("PORT_R_RD_DATA", "Y") and "CLK" not in p for b in bits if isinstance(b, int)}


def pack(luts: dict, regs: dict, carry: bool = False, ports: dict | None = None, blocks: set = frozenset()):
    """blocks: block_reads().  Without them a carry chain's sum that only a memory's address reads was built without its sum half (SERV with its
    registers in a RAM, 1 Jan: the proof refused it)."""
    # F1 (#98): arithmetic LEs (carry chains) only where the caller supports them; elsewhere stop, so a chain is never
    # built as plain LUTs (its carry-in would be lost)
    if not carry:
        ar = [n for n, L in luts.items() if L.get("arith")]
        if ar:
            raise SystemExit(f"{len(ar)} carry-chain LE(s) (e.g. {ar[0]}): carry chains aren't supported by this stage yet "
                             "(#98); build with carry chains on (the default; C10LP_CARRY=0 turns them off)")
    if carry:
        # F1 (#98): a carry-out read by logic (a comparison's result) can't leave the chain except through one more LE:
        # as Quartus does, the chain gets an extra arithmetic LE whose sum is its carry-in (mask: sum = c, the upper
        # half's c = 1 entries, 0xF000), and the logic reads that LE's output. Only at a chain's end: a carry-out read
        # by logic and by the next LE would need the chain split there (refused)
        ar = {n: L for n, L in luts.items() if L.get("arith")}
        nxt_ci = {L["arith"]["cin"] for L in ar.values() if L["arith"]["cin"]}
        read = {v for L in luts.values() for v in L["inputs"].values()} | {r["d"] for r in regs.values()} \
            | {v for r in regs.values() for k, v in r.items() if k in ("ena", "clrn", "sclr")}
        luts, regs = dict(luts), {k: dict(v) for k, v in regs.items()}
        for n, L in sorted(ar.items()):
            co = L["arith"]["cout"]
            if co and co in blocks:
                raise SystemExit(f"{n}: its carry-out feeds a memory block or multiplier directly: not supported yet")
            if not co or co not in read:
                continue
            if co in nxt_ci:
                raise SystemExit(f"{n}: its carry-out feeds the next LE and logic: a chain split isn't supported (#98)")
            new = f"{co}$co"
            for m, M in list(luts.items()):
                if co in M["inputs"].values():
                    luts[m] = dict(M, inputs={p: (new if v == co else v) for p, v in M["inputs"].items()})
            for r in regs.values():
                for k in ("d", "ena", "clrn", "sclr"):
                    if r.get(k) == co:
                        r[k] = new
            luts[f"{n}$cout"] = dict(mask=0xF000, inputs={}, out=new, arith=dict(cin=co, cout=None, start=False))
        # an arithmetic LE whose sum nobody reads (a comparison's chain): Quartus stores only its carry half, the sum
        # half 0 (docs/RESULTS.md "Arithmetic mode"); marked so the assembler writes it that way (cmp8: bit-identical)
        read2 = blocks | {v for L in luts.values() for v in L["inputs"].values()} | {r["d"] for r in regs.values()} \
            | {v for r in regs.values() for k, v in r.items() if k in ("ena", "clrn", "sclr")}
        # (only with the ports known: a sum driving an output pin is read; without them nothing is marked)
        port_bits = {b for bits in ports.values() for b in bits} if ports is not None else None
        for n in [n for n, L in luts.items() if port_bits is not None and L.get("arith") and L["out"] not in read2
                  and L["out"] not in port_bits and not n.endswith("$cout")]:
            luts[n] = dict(luts[n], arith=dict(luts[n]["arith"], sum_unused=True))
    loads = collections.Counter()
    for l in luts.values():
        for v in l["inputs"].values():
            loads[v] += 1
    for r in regs.values():
        loads[r["d"]] += 1
    by_out = {l["out"]: n for n, l in luts.items()}
    design, used_regs = {}, set()
    for i, (name, l) in enumerate(sorted(luts.items())):
        inst = f"le{i}"
        reg = next((rn for rn, r in regs.items() if r["d"] == l["out"] and loads[l["out"]] == 1), None)
        design[inst] = dict(mask=l["mask"], inputs=dict(l["inputs"]), net=l["out"], registered=reg is not None,
                            q=regs[reg]["q"] if reg else None, src=name)
        if l.get("arith"):                                # F1: the LE's carry-in / carry-out nets (chains())
            design[inst]["arith"] = dict(l["arith"])
        for ctl in ("ena", "clrn", "sclr"):               # LAB_CONTROL_MUX slot 2 / 0 / 2 (ctlmux.json)
            if reg and ctl in regs[reg]:
                design[inst][ctl] = regs[reg][ctl]
        if reg:
            used_regs.add(reg)
    left = set(regs) - used_regs
    # a register fed straight from a pin, a ROM output or a shared net: a pass-through LUT (DATAA) in its LE
    for k, rn in enumerate(sorted(left)):
        r = regs[rn]
        inst = f"pt{k}"
        # (the net name as a Verilog identifier: a register fed by a constant gave "1'b1_pt0", which Quartus rejects in
        # the cross-check's netlist, rd45093)
        # a register fed by a constant (rst <= 1): the LUT is all ones or all zeros and reads nothing; an input tied to a
        # constant isn't measured (certify.py refuses it)
        const = {"1'b1": 0xFFFF, "1'b0": 0x0000}.get(r["d"])
        design[inst] = dict(mask=0xAAAA if const is None else const, inputs={"DATAA": r["d"]} if const is None else {}, net="pt_" + re.sub(r"\W", "_", f"{r['d']}_{k}"),
                            registered=True, q=r["q"],
                            src=rn)
        for ctl in ("ena", "clrn", "sclr"):
            if ctl in r:
                design[inst][ctl] = r[ctl]
    clocks = {r["clk"] for r in regs.values()}
    return design, clocks


def main() -> int:
    luts, regs, ports, dirs = read(sys.argv[1], sys.argv[2])
    design, clocks = pack(luts, regs)
    print(f"{len(luts)} LUTs, {len(regs)} registers -> {len(design)} LEs ({sum(d['registered'] for d in design.values())} "
          f"with a register); clock nets {clocks}; ports {dirs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())


def muls(path: str, top: str) -> dict:
    """M10: the netlist's embedded multipliers: {name: {"a": [18 nets or 1'b0/1'b1], "b": [...], "y": [36 nets],
    "signed": (A_SIGNED, B_SIGNED)}}."""
    m = json.load(open(path))["modules"][top]
    out = {}
    for name, c in m["cells"].items():
        if c["type"] != "C10LP_MUL18":
            continue
        con, par = c["connections"], c["parameters"]
        out[name] = dict(a=[bitname(b) for b in con["A"]], b=[bitname(b) for b in con["B"]],
                         y=[bitname(b) for b in con["Y"]],
                         signed=(int(str(par.get("A_SIGNED", "0")), 2), int(str(par.get("B_SIGNED", "0")), 2)))
    return out

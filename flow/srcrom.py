# SPDX-License-Identifier: GPL-3.0-or-later
"""ROMs in the proof of the synthesised netlist against its Verilog source (Kepler, #106 point 1a).  With the contents as logic on
both sides, wrong contents ended as "no proof in time": a word the simulation doesn't reach, a proof that can't finish.  So, as
flow/m9kproof.py does for the bitstream, the memory array is cut out of both sides:
  - contents: compared here, exactly, over every address its address inputs can form (an undefined word counts as 0, as the flow writes it);
  - data: one free input per bit, the same for both sides;
  - address: outputs of both sides, to be proven equal like the design's own.
Only the array is cut.  What holds the data after it (the block's own output register, in the source the register that reads the
array) stays in both sides as registers, so its clock, enable, clear and starting value are part of the proof.
Why that is enough: in the netlist every data bit passes the block's register, so its address in a cycle depends only on data of earlier
cycles.  If the data were equal until then, the addresses are equal in that cycle (proven for all data), and with equal contents so is
the data.  The step from power-up is included (flow/eqproof.py).
A ROM of the netlist without a counterpart: no comparison (Unpaired), and the design is refused.

A RAM (cell C10LP_M9K_RAM, #106, in development) the same way, with its write port: what it holds in a cycle follows from the contents at
power-up (compared here), the clock (compared here) and the writes of earlier cycles.  So the write enables, and the write address and the data
while a write is enabled, are outputs of both sides too, proven equal for all read data.  By the same induction over the cycles the contents, and
so the read data, stay equal.  Only blocks of up to 512 words of 1 to 9 bits or up to 256 of 1 to 36, one write and one read port, every address input a signal; a read of the
word being written gives the old data, and what the source wants instead stays in as logic around the array.  A bit of the words whose output nothing reads is taken out of the array first,
on each side by itself (read_columns()): it is written from its own input and read at its own output only, so it can't matter."""
from __future__ import annotations

import copy
import itertools
import json
import os
import subprocess

READ = "hierarchy -top {top}; proc; flatten; opt_clean; memory_dff; memory_collect; memory_nordff; opt_clean; "
# The model of the RAM block (yosys/c10lp_m9kram_sim.v) has an x of Yosys's own: the write address and data in a cycle without a write.
# Taken out there, and only there, so that eqproof.undriven() finds no x but the design's.
RAMS = ("C10LP_M9K_RAM", "C10LP_M9K_RAMW")               # 512 x 9, 256 x 36
MODEL_X = "opt_expr -mux_undef *C10LP_M9K_RAM*; "


class Unpaired(ValueError):
    pass


def _num(v) -> int:
    return int(v, 2) if isinstance(v, str) else int(v)


def arrays(mod: dict) -> dict:
    """{(cell, read port): (columns, address bits, data bits)} of the arrays nothing writes, up to 9 address inputs.  Constant address
    inputs drop out, and so do data bits that are the same at every address (they are in `columns` as "0" / "1"); a column is
    the data bit's value at every address, address 0 first."""
    out = {}
    for n, c in mod["cells"].items():
        if c["type"] != "$mem_v2":
            continue
        p = {k: v for k, v in c["parameters"].items()}
        if _num(p["WR_PORTS"]):
            continue
        ports, abits, width, size, offset = (_num(p[k]) for k in ("RD_PORTS", "ABITS", "WIDTH", "SIZE", "OFFSET"))
        init = p["INIT"]
        if set(init) - set("01xz") or len(init) > size * width:
            raise Unpaired(f"{n}: contents that aren't a bit string of the array's size")
        init = init.rjust(size * width, "x").replace("x", "0").replace("z", "0")[::-1]          # bit 0 first
        for r in range(ports):
            if "1" in str(p["RD_CLK_ENABLE"])[::-1][r:r + 1]:
                raise Unpaired(f"{n}: a read register that could not be taken out of the array")
            addr = c["connections"]["RD_ADDR"][r * abits:(r + 1) * abits]
            data = c["connections"]["RD_DATA"][r * width:(r + 1) * width]
            if set(b for b in addr if isinstance(b, str)) - {"0", "1"}:
                raise Unpaired(f"{n}: an address input is undefined")
            var = [k for k, b in enumerate(addr) if not isinstance(b, str)]
            if len(var) > 9 or any(isinstance(b, str) for b in data) or len(set(data)) != width:
                continue
            fixed = sum(1 << k for k, b in enumerate(addr) if b == "1")
            words = [fixed + sum(1 << k for i, k in enumerate(var) if a >> i & 1) - offset for a in range(1 << len(var))]
            cols = tuple("".join(init[w * width + k] if 0 <= w < size else "0" for w in words) for k in range(width))
            out[n, r] = cols, tuple(addr[k] for k in var), tuple(data)
    return out


def copies(mod: dict) -> dict:
    """The module with each written array of one write port and r > 1 read ports as r arrays, one per read port, all written alike: they start equal
    and get the same writes, so each holds what the one held.  A RAM block has one read port, and synthesis makes such copies too."""
    mod = copy.deepcopy(mod)
    for n, c in list(mod["cells"].items()):
        if c["type"] != "$mem_v2" or _num(c["parameters"]["WR_PORTS"]) != 1 or (r := _num(c["parameters"]["RD_PORTS"])) < 2:
            continue
        wide = {k: _num(c["parameters"][k]) for k in ("ABITS", "WIDTH")}
        if _num(c["parameters"]["RD_CLK_ENABLE"]) or _num(c["parameters"]["RD_WIDE_CONTINUATION"]):
            continue                                     # not taken apart: no block matches it then
        del mod["cells"][n]
        for i in range(r):
            x, name = copy.deepcopy(c), f"{n}_read{i}"
            if name in mod["cells"]:
                raise Unpaired(f"the design already has a cell named {name}")
            p, con = x["parameters"], x["connections"]
            for k, v in p.items():
                if k.startswith("RD_") and k != "RD_PORTS":                    # per port: 1 bit, or the width of its values
                    w = wide["WIDTH"] if k.endswith("_VALUE") else 1
                    if len(v) != w * r:
                        raise Unpaired(f"{n}: parameter {k} has {len(v)} bits for {r} read ports")
                    p[k] = v[len(v) - w * (i + 1):len(v) - w * i]
            p["RD_PORTS"] = f"{1:032b}"
            for k in con:
                if k.startswith("RD_"):
                    w = {"RD_ADDR": wide["ABITS"], "RD_DATA": wide["WIDTH"]}.get(k, 1)
                    con[k] = con[k][w * i:w * (i + 1)]
            mod["cells"][name] = x
    return mod


def read_columns(mod: dict) -> dict:
    """The module with the written arrays narrowed to the data bits something reads."""
    mod = copy.deepcopy(mod)
    used = {b for x in mod["ports"].values() for b in x["bits"]}
    for c in mod["cells"].values():
        used |= {b for p, bits in c["connections"].items() if (c["type"], p) != ("$mem_v2", "RD_DATA") for b in bits}
    for c in mod["cells"].values():
        p, con = c["parameters"], c["connections"]
        if c["type"] != "$mem_v2" or [_num(p[k]) for k in ("WR_PORTS", "RD_PORTS")] != [1, 1]:
            continue
        w, size = _num(p["WIDTH"]), _num(p["SIZE"])
        keep = [k for k in range(w) if con["RD_DATA"][k] in used]
        if not keep or len(keep) == w or set(p["INIT"]) - set("01xz") or len(p["INIT"]) > w * size:
            continue
        init = p["INIT"].rjust(w * size, "x")[::-1]      # bit 0 first
        p["INIT"] = "".join(init[w * a + k] for a in range(size) for k in keep)[::-1]
        p["WIDTH"] = f"{len(keep):032b}"
        for port in ("RD_DATA", "WR_DATA", "WR_EN"):
            con[port] = [con[port][k] for k in keep]
        for k_ in ("RD_ARST_VALUE", "RD_SRST_VALUE", "RD_INIT_VALUE"):          # of the read register, which is outside (RD_CLK_ENABLE 0)
            if k_ in p:
                p[k_] = "x" * len(keep)
    return mod


def deepen(mod: dict) -> dict:
    """The module with each written array of 2, 4, .. 256 words, all its addresses in range, as one of 512 words whose spare address bits are 0:
    the added words can be neither written nor read, so nothing changes."""
    mod = copy.deepcopy(mod)
    for c in mod["cells"].values():
        p, con = c["parameters"], c["connections"]
        if c["type"] != "$mem_v2" or [_num(p[k]) for k in ("WR_PORTS", "RD_PORTS", "OFFSET")] != [1, 1, 0]:
            continue
        bits, width = _num(p["ABITS"]), _num(p["WIDTH"])
        if not 1 <= bits < 9 or _num(p["SIZE"]) != 1 << bits or len(p["INIT"]) > width << bits:
            continue
        p["INIT"] = p["INIT"].rjust(width << bits, "x").rjust(512 * width, "0")
        p["ABITS"], p["SIZE"] = f"{9:032b}", f"{512:032b}"
        for port in ("RD_ADDR", "WR_ADDR"):
            con[port] = con[port] + ["0"] * (9 - bits)
    return mod


def early_reads(mod: dict) -> dict:
    """The module (the source's) with each written array that is read at a registered address read one cycle earlier, as the block does it: the
    block has that register inside.  With A the address register, N its next value and M the contents, the data in the next cycle is
    M_next[A_next] = (the bit is written now at the address N) ? the data being written : M[N].  So: the array is read at N, the written
    bit goes round it, and a register holds the result.  At power-up that register holds the word at A's starting value.
    Only for a read whose address bits are constants and registers ($dff) on the write port's clock, and whose data isn't
    registered already; any other stays as it is (PicoRV32's register file, #96)."""
    mod = copy.deepcopy(mod)
    used = [b for x in (*mod["ports"].values(), *mod["netnames"].values()) for b in x["bits"]]
    used += [b for c in mod["cells"].values() for bits in c["connections"].values() for b in bits]
    free = itertools.count(max((b for b in used if not isinstance(b, str)), default=1) + 1)
    start = {b: v for x in mod["netnames"].values() if "init" in x.get("attributes", {})
             for b, v in zip(x["bits"], reversed(str(x["attributes"]["init"])))}
    flop, readers = {}, {}
    for c in mod["cells"].values():
        if c["type"] == "$dff":
            con = c["connections"]
            flop |= {q: (d, con["CLK"][0], _num(c["parameters"]["CLK_POLARITY"])) for q, d in zip(con["Q"], con["D"])}
        for port, bits in c["connections"].items():
            if c["port_directions"][port] == "input":
                for b in bits:
                    readers.setdefault(b, set()).add((c["type"], port))
    for x in mod["ports"].values():
        if x["direction"] != "input":
            for b in x["bits"]:
                readers.setdefault(b, set()).add(("port", ""))

    def cell(name, kind, width, **ports):
        y = [next(free) for _ in range(width)]
        par = {"WIDTH": f"{width:032b}"} if kind == "$mux" else \
            {**{f"{q}_{k}": f"{v:032b}" for q, bits in ports.items() for k, v in (("WIDTH", len(bits)), ("SIGNED", 0))}, "Y_WIDTH": f"{width:032b}"}
        mod["cells"][name] = {"hide_name": 0, "type": kind, "parameters": par, "attributes": {},
                              "port_directions": {**{q: "input" for q in ports}, "Y": "output"}, "connections": {**ports, "Y": y}}
        return y
    for n, c in list(mod["cells"].items()):
        p, con = c["parameters"], c["connections"]
        if c["type"] != "$mem_v2" or [_num(p[k]) for k in ("WR_PORTS", "RD_PORTS", "OFFSET", "WR_CLK_ENABLE", "RD_CLK_ENABLE")] != [1, 1, 0, 1, 0]:
            continue
        addr, data, edge = con["RD_ADDR"], con["RD_DATA"], (con["WR_CLK"][0], _num(p["WR_CLK_POLARITY"]))
        regs = [b for b in addr if not isinstance(b, str)]
        if not regs or any(b not in flop or flop[b][1:] != edge for b in regs) or set(b for b in addr if isinstance(b, str)) - {"0", "1"}:
            continue
        if any(isinstance(b, str) for b in data) or all(readers.get(b, set()) <= {("$dff", "D")} for b in data):
            continue
        width, size = _num(p["WIDTH"]), _num(p["SIZE"])
        if size != 1 << _num(p["ABITS"]) or len(p["INIT"]) > width * size:
            continue
        zero = lambda v: "1" if v == "1" else "0"  # noqa: E731
        first = sum(1 << k for k, b in enumerate(addr) if zero(b if isinstance(b, str) else start.get(b)) == "1")
        word = "".join(map(zero, p["INIT"].rjust(width * size, "x")[::-1][first * width:(first + 1) * width]))      # bit 0 first
        near = [b if isinstance(b, str) else flop[b][0] for b in addr]
        raw = [next(free) for _ in data]
        con["RD_ADDR"], con["RD_DATA"] = near, raw
        hit = cell(f"{n}_same_address", "$eq", 1, A=near, B=list(con["WR_ADDR"]))
        go = cell(f"{n}_write_through", "$and", width, A=list(con["WR_EN"]), B=hit * width)
        nxt = [cell(f"{n}_round_{k}", "$mux", 1, A=[raw[k]], B=[con["WR_DATA"][k]], S=[go[k]])[0] for k in range(width)]
        mod["cells"][f"{n}_read_register"] = {
            "hide_name": 0, "type": "$dff", "parameters": {"CLK_POLARITY": f"{edge[1]:032b}", "WIDTH": f"{width:032b}"}, "attributes": {},
            "port_directions": {"CLK": "input", "D": "input", "Q": "output"}, "connections": {"CLK": [edge[0]], "D": nxt, "Q": list(data)}}
        mod["netnames"][f"{n}_read_register_q"] = {"hide_name": 0, "bits": list(data), "attributes": {"init": word[::-1]}}
    return mod


def rams(mod: dict) -> dict:
    """{cell: what must be the same on both sides, exactly} of the arrays that are written.  One that isn't of the block's form is left out:
    in the source it stays in as logic, in the netlist it is an error (loads())."""
    clocks = {b: n for n, x in mod["ports"].items() if x["direction"] == "input" for b in x["bits"]}
    out = {}
    for n, c in mod["cells"].items():
        p, con = c["parameters"], c["connections"]
        if c["type"] != "$mem_v2" or not _num(p["WR_PORTS"]):
            continue
        form = [_num(p[k]) for k in ("WR_PORTS", "RD_PORTS", "ABITS", "WIDTH", "SIZE", "OFFSET", "WR_CLK_ENABLE", "RD_CLK_ENABLE")]
        wide = form[3]
        if form != [1, 1, 9, wide, 512, 0, 1, 0] or not 1 <= wide <= 36 or con["WR_CLK"][0] not in clocks:
            continue
        if any(b in ("x", "z") for port in ("RD_ADDR", "WR_ADDR") for b in con[port]) or any(isinstance(b, str) for b in con["RD_DATA"]) or len(set(con["RD_DATA"])) != wide:
            continue
        init = p["INIT"]
        if set(init) - set("01xz") or len(init) > 512 * wide:
            raise Unpaired(f"{n}: contents that aren't a bit string of the array's size")
        out[n] = (wide, init.rjust(512 * wide, "x").replace("x", "0").replace("z", "0"), clocks[con["WR_CLK"][0]], _num(p["WR_CLK_POLARITY"]))
    return out


def cut_rams(mod: dict, order: list, side: str) -> dict:
    """The module with the RAMs `order` replaced by ports: ram<i>_d the read data (input); ram<i>_a the read address, ram<i>_we the write
    enable of each bit, ram<i>_wa and ram<i>_wd the write address and data, 0 while no write is enabled (outputs).  `side` is in the names of
    the cells that do that: with one name on both sides their inputs would be compared too, also in cycles without a write."""
    mod = copy.deepcopy(mod)
    mod.get("attributes", {}).pop("top", None)
    used = [b for x in (*mod["ports"].values(), *mod["netnames"].values()) for b in x["bits"]]
    used += [b for c in mod["cells"].values() for bits in c["connections"].values() for b in bits]
    free = itertools.count(max(b for b in used if not isinstance(b, str)) + 1)

    def cell(name, kind, **ports):
        y = [next(free) for _ in range(ports.pop("width"))]
        par = {f"{p}_{k}": f"{v:032b}" for p, bits in ports.items() for k, v in (("WIDTH", len(bits)), ("SIGNED", 0))}
        mod["cells"][name] = {"hide_name": 0, "type": kind, "parameters": {**par, "Y_WIDTH": f"{len(y):032b}"}, "attributes": {},
                              "port_directions": {**{p: "input" for p in ports}, "Y": "output"}, "connections": {**ports, "Y": y}}
        return y
    for i, n in enumerate(order):
        con = mod["cells"].pop(n)["connections"]
        we = con["WR_EN"]
        some = cell(f"ram{i}_some_{side}", "$reduce_or", A=we, width=1)
        new = {f"ram{i}_d": ("input", con["RD_DATA"]), f"ram{i}_a": ("output", con["RD_ADDR"]), f"ram{i}_we": ("output", we),
               f"ram{i}_wa": ("output", cell(f"ram{i}_and_a_{side}", "$and", A=con["WR_ADDR"], B=some * 9, width=9)),
               f"ram{i}_wd": ("output", cell(f"ram{i}_and_d_{side}", "$and", A=con["WR_DATA"], B=we, width=len(we)))}
        for name, (d, bits) in new.items():
            if name in mod["ports"] or name in mod["netnames"]:
                raise Unpaired(f"the design already has a net named {name}")
            mod["ports"][name] = {"direction": d, "bits": list(bits)}
            mod["netnames"][name] = {"hide_name": 0, "bits": list(bits), "attributes": {}}
    return mod


def ram_pairings(gold: dict, gate: dict, limit: int = 12):
    """Every RAM of the netlist with one of the source that has the same contents at power-up and the same clock."""
    keys = sorted(gate)
    fits = [[g for g in sorted(gold) if gold[g] == gate[t]] for t in keys]
    for t, f in zip(keys, fits):
        if not f:
            raise Unpaired(f"the memory block {t} matches no 512-word memory of the source (contents at power-up, clock, form)")
    yield from itertools.islice((list(zip(w, keys)) for w in itertools.product(*fits) if len(set(w)) == len(w)), limit)


def _same(cols: tuple) -> tuple:
    return tuple(c for c in cols if len(set(c)) > 1)


def pairings(gold: dict, gate: dict, limit: int = 12):
    """Every array of the netlist with one of the source: the same number of address inputs, the same columns in the same order.  Arrays of
    the source that are left over were made into logic: they stay in."""
    keys = sorted(gate)
    fits = [[g for g in sorted(gold) if (len(gold[g][1]), _same(gold[g][0])) == (len(gate[t][1]), _same(gate[t][0]))] for t in keys]
    for t, f in zip(keys, fits):
        if not f:
            raise Unpaired(f"the contents of the memory block {t[0]} are those of no memory in the source")
    ways = (list(zip(w, keys)) for w in itertools.product(*fits) if len(set(w)) == len(w))
    yield from itertools.islice(ways, limit)


def cut(mod: dict, order: list, found: dict) -> dict:
    """The module with the arrays `order` replaced by ports rom<i>_a (address, output) and rom<i>_d (data, input)."""
    mod = copy.deepcopy(mod)
    mod.get("attributes", {}).pop("top", None)
    con = {}
    for i, key in enumerate(order):
        cols, addr, data = found[key]
        for name, d, bits in ((f"rom{i}_a", "output", addr), (f"rom{i}_d", "input", [b for b, c in zip(data, cols) if len(set(c)) > 1])):
            if name in mod["ports"] or name in mod["netnames"]:
                raise Unpaired(f"the design already has a net named {name}")
            if bits:
                mod["ports"][name] = {"direction": d, "bits": list(bits)}
                mod["netnames"][name] = {"hide_name": 0, "bits": list(bits), "attributes": {}}
        con |= {b: c[0] for b, c in zip(data, cols) if len(set(c)) == 1}
    for n in {n for n, _r in order}:
        c = mod["cells"][n]
        if {r for m, r in order if m == n} != set(range(_num(c["parameters"]["RD_PORTS"]))):
            raise Unpaired(f"{n}: only some of its read ports are in the netlist's blocks")
        del mod["cells"][n]
    fix = lambda bits: [con.get(b, b) for b in bits]  # noqa: E731
    for c in mod["cells"].values():
        c["connections"] = {p: fix(b) for p, b in c["connections"].items()}
    for x in (*mod["ports"].values(), *mod["netnames"].values()):
        x["bits"] = fix(x["bits"])
    return mod


def without_constant_names(mod: dict) -> dict:
    """The module without the names of internal bits that synthesis made constant: a counter's upper bits nothing reads are 0 in the
    netlist and still count in the source, and equiv_make compares whatever has the same name.  An internal name is only a help for the
    proof; the outputs, the addresses among them, stay compared."""
    mod = copy.deepcopy(mod)
    for n, x in list(mod["netnames"].items()):
        if n not in mod["ports"] and any(isinstance(b, str) for b in x["bits"]):
            del mod["netnames"][n]
            for i, b in enumerate(x["bits"]):
                if not isinstance(b, str):
                    mod["netnames"].setdefault(f"{n}[{i + int(x.get('offset', 0))}]", {"hide_name": x.get("hide_name", 0), "bits": [b], "attributes": {}})
    return mod


def loads(models: str, src: str, top: str, net: str, td: str, timeout: int, early: bool = False):
    """For every pairing: (Yosys commands that leave the modules gold (source) and gate (netlist), their ROM arrays cut out; is it the
    last form of this pairing?).  Two forms: with all internal names, and without_constant_names().
    early: early_reads() on the source, for the joint proof only (#96): the usual one closes more often without it (tests/test_srcram.py)."""
    mods = {}
    kinds = [c["type"] for c in json.load(open(net))["modules"][top]["cells"].values()]
    # the registers bit by bit, so that the ones behind an unread data bit go
    n_rams = sum(k in RAMS for k in kinds)
    bitwise = "splitcells; opt_clean; " if n_rams else ""
    read_ = lambda side: READ.format(top=top).replace("proc; ", "proc; " + MODEL_X, 1 if side == "gate" and bitwise else 0)  # noqa: E731
    for side, read in (("gold", f"read_verilog -overwrite {src}"), ("gate", f"read_json {net}; {models}")):
        f = os.path.join(td, f"{side}.json")
        p = subprocess.run(["yosys", "-q", "-p", f"{models if side == 'gold' else ''}{read}; {read_(side)}{bitwise}write_json {f}"],
                           capture_output=True, text=True, timeout=timeout)
        if p.returncode:
            raise Unpaired("Yosys can't read the " + ("source: " if side == "gold" else "netlist: ") + p.stderr.strip()[-200:])
        mods[side] = json.load(open(f))["modules"][top]
    found = {s: arrays(m) for s, m in mods.items()}
    if n_rams:
        mods = {s: deepen(read_columns(early_reads(copies(m)) if early and s == "gold" else copies(m))) for s, m in mods.items()}
        held = {s: rams(m) for s, m in mods.items()}
        written = sum(c["type"] == "$mem_v2" and _num(c["parameters"]["WR_PORTS"]) > 0 for c in mods["gate"]["cells"].values())
        if not len(held["gate"]) == written == n_rams:
            raise Unpaired(f"{n_rams} RAM blocks in the netlist, {len(held['gate'])} of {written} written arrays have the block's form")
        if len(found["gate"]) != kinds.count("C10LP_M9K_ROM"):
            raise Unpaired(f"{kinds.count('C10LP_M9K_ROM')} ROM blocks in the netlist, {len(found['gate'])} arrays found")
        both = itertools.product(pairings(found["gold"], found["gate"]) if found["gate"] else [[]], list(ram_pairings(held["gold"], held["gate"])))
        for i, (ro, way) in enumerate(itertools.islice(both, 12)):
            gold, gate = (cut(mods[s], [x[k] for x in ro], found[s]) if ro else mods[s] for k, s in enumerate(("gold", "gate")))
            gold, gate = cut_rams(gold, [g for g, _ in way], "gold"), cut_rams(gate, [t for _, t in way], "gate")
            for last, side in ((False, gate), (True, without_constant_names(gate))):
                f = os.path.join(td, f"pair{i}{'n' * last}.json")
                json.dump({"modules": {"gold": gold, "gate": side}}, open(f, "w"))
                yield f"read_json {f}; memory -nomap; memory_map; opt_clean; splitnets; ", last
        return
    blocks = kinds.count("C10LP_M9K_ROM")
    if len(found["gate"]) != blocks:
        raise Unpaired(f"{blocks} memory blocks in the netlist, {len(found['gate'])} arrays found")
    for i, way in enumerate(pairings(found["gold"], found["gate"])):
        gold, gate = cut(mods["gold"], [g for g, _ in way], found["gold"]), cut(mods["gate"], [t for _, t in way], found["gate"])
        for last, side in ((False, gate), (True, without_constant_names(gate))):
            f = os.path.join(td, f"pair{i}{'n' * last}.json")
            json.dump({"modules": {"gold": gold, "gate": side}}, open(f, "w"))
            yield f"read_json {f}; memory -nomap; memory_map; opt_clean; splitnets; ", last

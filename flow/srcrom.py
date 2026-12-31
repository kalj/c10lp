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
A ROM of the netlist without a counterpart: no comparison (Unpaired), and the design is refused."""
from __future__ import annotations

import copy
import itertools
import json
import os
import subprocess

READ = "hierarchy -top {top}; proc; flatten; opt_clean; memory_dff; memory_collect; memory_nordff; opt_clean; "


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


def loads(models: str, src: str, top: str, net: str, td: str, timeout: int):
    """For every pairing: (Yosys commands that leave the modules gold (source) and gate (netlist), their ROM arrays cut out; is it the
    last form of this pairing?).  Two forms: with all internal names, and without_constant_names()."""
    mods = {}
    for side, read in (("gold", f"read_verilog -overwrite {src}"), ("gate", f"read_json {net}; {models}")):
        f = os.path.join(td, f"{side}.json")
        p = subprocess.run(["yosys", "-q", "-p", f"{models if side == 'gold' else ''}{read}; {READ.format(top=top)}write_json {f}"],
                           capture_output=True, text=True, timeout=timeout)
        if p.returncode:
            raise Unpaired("Yosys can't read the " + ("source: " if side == "gold" else "netlist: ") + p.stderr.strip()[-200:])
        mods[side] = json.load(open(f))["modules"][top]
    found = {s: arrays(m) for s, m in mods.items()}
    blocks = sum(c["type"] == "C10LP_M9K_ROM" for c in json.load(open(net))["modules"][top]["cells"].values())
    if len(found["gate"]) != blocks:
        raise Unpaired(f"{blocks} memory blocks in the netlist, {len(found['gate'])} arrays found")
    for i, way in enumerate(pairings(found["gold"], found["gate"])):
        gold, gate = cut(mods["gold"], [g for g, _ in way], found["gold"]), cut(mods["gate"], [t for _, t in way], found["gate"])
        for last, side in ((False, gate), (True, without_constant_names(gate))):
            f = os.path.join(td, f"pair{i}{'n' * last}.json")
            json.dump({"modules": {"gold": gold, "gate": side}}, open(f, "w"))
            yield f"read_json {f}; memory -nomap; memory_map; opt_clean; splitnets; ", last

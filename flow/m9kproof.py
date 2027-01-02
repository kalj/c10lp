#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106 (F2): equivalence of two netlists with M9K ROMs (cell C10LP_M9K_ROM).  Yosys has no SAT model for the block, so
it is cut out of both sides:
  - contents: compared here, all 512 words, exactly, in the data bits that are read (an x bit in the source is read as
    0, as the flow writes it); both sides must read the same bits.  A data bit that nothing reads can't change anything;
  - outputs: one free input per ROM bit, the same for both sides;
  - clock and address: outputs of both sides, to be proven equal like the design's own outputs.
Why that is enough: the block is synchronous, its output after a clock edge depends only on contents and on clock and
address before it.  With equal contents, and equal outputs up to a step, equal clocks and addresses at that step (proven
for every value of the free inputs) give equal outputs after it.  The first outputs, before any clock edge, are free,
so nothing is assumed about them beyond both sides being the same block.  "Up to a step" includes the first steps from
power-up, all registers 0: flow/eqproof.py.
A RAM (cell C10LP_M9K_RAM, one write and one read port, one clock) is cut out the same way, and more strictly:
  - starting contents: all 512 words in all nine bits, whether read or not; an x bit counts as 0 here too;
  - its write address, write data (all nine bits) and write enable are outputs to be proven equal, like the clocks and the read address.
Its state is the contents and the output register.  Both are equal at power-up, and equal inputs at a clock edge change them equally,
so the argument above holds: equal outputs up to a step and equal inputs at that step give equal state and outputs after it.
Which data a read of the word being written gives isn't part of the proof: it is the block's mode, and the decoder has to
name the cell C10LP_M9K_RAM only for the mode that cell describes (old data).  Constant pins of a RAM are compared as they are.
Data bit k goes in at pin k, is kept in column k and comes out at pin k, nowhere else.  So a bit that
the synthesised netlist leaves without a data signal, and that nothing reads on either side, can't matter, and is left out (narrow())."""
from __future__ import annotations

import copy
import itertools
import json
import os
import re
import subprocess
import tempfile

import eqproof

ROM = "C10LP_M9K_ROM"
RAM, RAMW = "C10LP_M9K_RAM", "C10LP_M9K_RAMW"            # 512 x 9; 256 x 36 (#96, the same argument)
WORD, ABITS = {ROM: 9, RAM: 9, RAMW: 36}, {ROM: 9, RAM: 9, RAMW: 8}
PINS = {"PORT_R_CLK": 1, "PORT_R_ADDR": 9, "PORT_R_RD_DATA": 9}
RAM_PINS = {**PINS, "CLK_C": 1, "PORT_W_CLK": 1, "PORT_W_ADDR": 9, "PORT_W_WR_EN": 1, "PORT_W_WR_DATA": 9}
RAMW_PINS = {**RAM_PINS, "PORT_R_ADDR": 8, "PORT_W_ADDR": 8, "PORT_R_RD_DATA": 36, "PORT_W_WR_DATA": 36}
SHORT = {"PORT_R_CLK": "clk", "PORT_R_ADDR": "addr", "PORT_R_RD_DATA": "q", "CLK_C": "clkc", "PORT_W_CLK": "wclk", "PORT_W_ADDR": "waddr",
         "PORT_W_WR_EN": "we", "PORT_W_WR_DATA": "d"}


def _init(cell: dict) -> str:
    v, n = cell["parameters"]["INIT"], WORD[cell["type"]] << ABITS[cell["type"]]
    if not isinstance(v, str) or not re.fullmatch(r"[01xz]*", v) or len(v) > n:
        raise ValueError(f"m9kproof: INIT isn't a bit string of at most {n} bits")
    return v.replace("x", "0").replace("z", "0").rjust(n, "0")


def _read_bits(mod: dict, name: str) -> tuple:
    """The data bits of ROM cell `name` that a port or any cell's connection (its own inputs included) also names."""
    used = {b for p in mod["ports"].values() for b in p["bits"]}
    for n, c in mod["cells"].items():
        for pin, bits in c["connections"].items():
            if n != name or pin != "PORT_R_RD_DATA":
                used |= set(bits)
    q = mod["cells"][name]["connections"]["PORT_R_RD_DATA"]
    if len(set(q)) != WORD[mod["cells"][name]["type"]] or any(isinstance(b, str) for b in q):
        raise ValueError(f"m9kproof: {name}: data pins tied together or to a constant")
    return tuple(k for k, b in enumerate(q) if b in used)


def roms(mod: dict) -> dict:
    """{cell name: (data bits read, contents with every other bit 0)}, every ROM cell checked: exactly the known pins,
    all at full width."""
    out = {}
    for n, c in mod["cells"].items():
        if c["type"] == ROM:
            if {p: len(b) for p, b in c["connections"].items()} != PINS or set(c["parameters"]) != {"INIT"}:
                raise ValueError(f"m9kproof: {n}: not the ROM cell's pins and parameters")
            rd, v = _read_bits(mod, n), _init(c)          # v: bit 4607 first; word w bit k = v[4607 - (9 * w + k)]
            out[n] = rd, "".join(x if (4607 - i) % 9 in rd else "0" for i, x in enumerate(v))
        elif c["type"] in (RAM, RAMW):
            if {p: len(b) for p, b in c["connections"].items()} != (RAM_PINS if c["type"] == RAM else RAMW_PINS) or set(c["parameters"]) != {"INIT"}:
                raise ValueError(f"m9kproof: {n}: not the RAM cell's pins and parameters")
            _read_bits(mod, n)                            # its data pins: separate nets
            out[n] = c["type"], _init(c)                      # never equal to a ROM's entry, so the two kinds are never paired
    return out


def narrow(gold: dict, gate: dict) -> tuple[dict, dict]:
    """RAMs narrower than the block: the data bits whose input is constant or undefined and whose output nothing reads, with contents and input at 0.
    Each RAM of each side by itself: what such a bit holds can't be seen, so its side stays the same function."""
    gold, gate = copy.deepcopy(gold), copy.deepcopy(gate)
    for m in (gold, gate):
        roms(m)                                          # the cells' pins and parameters checked
        for n in [n for n, c in m["cells"].items() if c["type"] in (RAM, RAMW)]:
            c, v = m["cells"][n], _init(m["cells"][n])
            d = c["connections"]["PORT_W_WR_DATA"]
            w = WORD[c["type"]]
            free = {k for k in range(w) if isinstance(d[k], str)} - set(_read_bits(m, n))
            c["parameters"]["INIT"] = "".join("0" if (len(v) - 1 - i) % w in free else x for i, x in enumerate(v))
            c["connections"]["PORT_W_WR_DATA"] = ["0" if k in free else b for k, b in enumerate(d)]
    return gold, gate


def constant_pins(mod: dict) -> dict:
    """The module with every constant address pin at 1: the word read then is moved to where that address points, and the words
    no address reaches are 0.  (The same function; an unconnected pin of the block reads 1, so the bitstream's side has them at 1.)"""
    mod = copy.deepcopy(mod)
    for n, c in mod["cells"].items():
        if c["type"] == ROM:
            a = c["connections"]["PORT_R_ADDR"]
            const = {k: b for k, b in enumerate(a) if isinstance(b, str)}
            if set(const.values()) - {"0", "1"}:
                raise ValueError(f"m9kproof: {n}: an address pin is undefined")
            if const and len(a) == 9:
                v, mask, val = _init(c), sum(1 << k for k in const), sum(1 << k for k, b in const.items() if b == "1")
                word = lambda w: v[4608 - 9 * (w + 1):4608 - 9 * w]  # noqa: E731
                c["parameters"]["INIT"] = "".join(word(w & ~mask | val) if w & mask == mask else "0" * 9 for w in reversed(range(512)))
                c["connections"]["PORT_R_ADDR"] = ["1" if k in const else b for k, b in enumerate(a)]
        elif c["type"] in (RAM, RAMW):
            # both ports constant on the same pins, with the same values: the other pins, in order, become the lowest ones, the constants 0
            r, w = (c["connections"][p] for p in ("PORT_R_ADDR", "PORT_W_ADDR"))
            const = {k: b for k, b in enumerate(r) if isinstance(b, str)}
            if const and const == {k: b for k, b in enumerate(w) if isinstance(b, str)} and not set(const.values()) - {"0", "1"} and len(r) == len(w) == ABITS[c["type"]]:
                v, free, wd = _init(c), [k for k in range(len(r)) if k not in const], WORD[c["type"]]
                base = sum(1 << k for k, b in const.items() if b == "1")
                at = [base + sum(1 << k for i, k in enumerate(free) if a >> i & 1) for a in range(1 << len(free))]
                c["parameters"]["INIT"] = "0" * wd * ((1 << len(r)) - len(at)) + "".join(v[len(v) - wd * (a + 1):len(v) - wd * a] for a in reversed(at))
                for p, bits in (("PORT_R_ADDR", r), ("PORT_W_ADDR", w)):
                    c["connections"][p] = [bits[k] for k in free] + ["0"] * len(const)
    return mod


def pairings(gold: dict, gate: dict, limit: int = 24):
    """The ways to pair the ROMs with equal contents (one, unless two ROMs have the same contents), at most `limit`."""
    by = {}
    for n, v in gold.items():
        by.setdefault(v, ([], []))[0].append(n)
    for n, v in gate.items():
        by.setdefault(v, ([], []))[1].append(n)
    if any(len(a) != len(b) for a, b in by.values()):
        return
    groups = [(sorted(a), sorted(b)) for a, b in by.values()]
    ways = itertools.product(*(itertools.permutations(b) for _a, b in groups))
    for w in itertools.islice(ways, limit):
        yield [(g, t) for (a, _b), p in zip(groups, w) for g, t in zip(a, p)]


def cut(mod: dict, order: list[str]) -> dict:
    """The module with its ROMs (all of them, in this order) replaced by ports m9k<i>_clk, m9k<i>_addr, m9k<i>_q."""
    mod = copy.deepcopy(mod)
    mod.get("attributes", {}).pop("top", None)           # two modules marked top: hierarchy would drop one
    if sorted(order) != sorted(roms(mod)):
        raise ValueError("m9kproof: the order must name every ROM once")
    for i, n in enumerate(order):
        con = mod["cells"].pop(n)["connections"]
        for pin in con:                                  # roms() has checked that they are exactly the known ones
            p, d = f"m9k{i}_{SHORT[pin]}", "input" if pin == "PORT_R_RD_DATA" else "output"
            if p in mod["ports"] or p in mod["netnames"]:
                raise ValueError(f"m9kproof: the design already has a net named {p}")
            mod["ports"][p] = {"direction": d, "bits": con[pin]}
            mod["netnames"][p] = {"hide_name": 0, "bits": con[pin], "attributes": {}}
    return mod


PROVE = ("equiv_make gold gate equiv; hierarchy -top equiv; async2sync; {simple}equiv_induct -seq {k}; "
         "equiv_status -assert")                         # the induction step; its base case is eqproof.base(k)
# (depth, all points at once: without equiv_simple, eqproof.commands()); SERV with its registers in a RAM needs the second kind
STEPS = ((2, False), (1, True), (4, True), (10, False))


def prove(gold: dict, gate: dict, load: str = "") -> tuple[bool, str]:
    """Two modules (Yosys JSON, same ports) -> (proven, how or why not).  `load`: Yosys commands that read the
    simulation models of the other cells.  Raises if Yosys ends in anything but a proof or unproven points."""
    gold, gate = narrow(constant_pins(gold), constant_pins(gate))
    a, b = roms(gold), roms(gate)
    last = f"contents: {len(a)} ROMs against {len(b)}, no pairing with equal contents"
    for way in pairings(a, b):
        with tempfile.TemporaryDirectory() as td:
            f = os.path.join(td, "pair.json")
            json.dump({"modules": {"gold": cut(gold, [g for g, _ in way]), "gate": cut(gate, [t for _, t in way])}}, open(f, "w"))
            for k, joint in STEPS:
                start = f"read_json {f}; {load} hierarchy; proc; flatten; opt_clean; "
                flat = os.path.join(td, "flat.json")
                cmd = f"{start}write_json {flat}; " + PROVE.format(k=k, simple="" if joint else f"equiv_simple -seq {k}; ")
                p = subprocess.run(["yosys", "-p", cmd], capture_output=True, text=True)
                m = re.findall(r"Of those cells (\d+) are proven and (\d+) are unproven", p.stdout)
                if not m or (p.returncode != 0) != (int(m[-1][1]) > 0):
                    raise RuntimeError("m9kproof: Yosys did not finish the proof: " + (p.stderr.strip() or p.stdout[-300:])[-300:])
                last = f"{m[-1][1]} points unproven"
                if p.returncode == 0:
                    mods = {n: m_ for n, m_ in json.load(open(flat))["modules"].items() if n in ("gold", "gate")}
                    if bad := eqproof.one_clock(mods):
                        return False, f"clock: {bad}"
                    if loose := eqproof.undriven(mods["gate"]):
                        return False, f"undriven: {loose}"
                    b = subprocess.run(["yosys", "-p", start + eqproof.base(k)], capture_output=True, text=True)
                    if b.returncode == 0:
                        return True, f"{len(way)} ROMs with equal contents, {m[-1][0]} points proven, depth {k}{', all at once' if joint else ''}"
                    if "proof did fail" not in b.stderr + b.stdout:
                        raise RuntimeError("m9kproof: Yosys did not finish the base case: " + (b.stderr.strip() or b.stdout[-300:])[-300:])
                    last = f"the two sides differ within {k} cycles of power-up"
                    break
    return False, last

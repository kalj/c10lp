#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A proof for designs where source and netlist keep the same information in different registers (#96: PicoRV32, whose one-hot state and decoded
instruction flags synthesis recodes), so that no pairing of registers closes the usual proof.  Three parts:

  miter()    gold (source) and gate (netlist) become one circuit whose outputs are 1 when the two differ                 trusted
  search     flow/jointsearch.py simulates it and collects relations between registers that hold and keep themselves      NOT trusted
  check()    the relations hold at power-up, every clock step keeps them, and they force every output of the miter to 0   trusted

A fault in the search can only leave a design unproven.  Off by default: C10LP_JOINT=1 (flow/snetlist.py).  With memory blocks, flow/srcrom.py also changes
the two sides before miter() (cuts the arrays out, moves reads at a registered address): trusted too, tests/test_earlyreads.py.

What a proof means, besides "equal from power-up on, for every input":
  - a register without a starting value counts as 0 on both sides, what the device gives it;
  - where the source reads an undefined value (x), any value of the netlist is accepted, also one that depends on the state; the answer says when.

  jointproof.py MITER.aag REL.json      exit 0: no output of MITER can ever be 1

MITER: an ASCII AIGER file, every register 0 at the start.  REL.json, registers by their index in the latch list:
  never: lists of [register, inverted]; the literals of one list are never all 1 at once
  equal: [a, b]                         the two registers are always equal
  mux:   [g, t, c, e]                   g = c ? t : e"""
import collections
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


PLAIN = ("$dff", "$dffe", "$sdff", "$sdffe", "$sdffce")      # the registers without an asynchronous control


ANY, DIFF = "$joint$any_value", "$joint$diff$"              # the signals miter() adds: names that no Verilog identifier can have


class Unfit(ValueError):
    """these two circuits can't be compared this way, and why"""


def _yosys(cmd: str, limit: float) -> None:
    p = subprocess.run(["yosys", "-q", "-p", cmd], capture_output=True, text=True, timeout=limit)
    if p.returncode:
        raise Unfit("Yosys: " + (p.stderr.strip() or p.stdout.strip())[-300:])


def _resets(side: str, mod: dict) -> None:
    """an asynchronous reset that is tied off goes; any other has no place in the one-clock model"""
    for n, c in mod["cells"].items():
        if c["type"] == "$adff":
            con, par = c["connections"], c["parameters"]
            if con["ARST"] != [str(1 - int(str(par["ARST_POLARITY"]), 2))]:
                raise Unfit(f"{side}: {n}: an asynchronous reset in use")
            c["type"] = "$dff"
            del con["ARST"], c["port_directions"]["ARST"], par["ARST_POLARITY"], par["ARST_VALUE"]
        elif c["type"] not in PLAIN and re.search(r"ff|latch|^\$_?sr(_|$)", c["type"], re.I):
            raise Unfit(f"{side}: {n} ({c['type']}): not a plain register")


def _clock_read(side: str, mod: dict) -> None:
    clk = {c["connections"]["CLK"][0] for c in mod["cells"].values() if "CLK" in c["connections"]}
    for n, c in mod["cells"].items():
        for p, bits in c["connections"].items():
            if p != "CLK" and c["port_directions"][p] == "input" and clk & set(bits):
                raise Unfit(f"{side}: {n}.{p} reads the clock as data")
    if any(clk & set(x["bits"]) for x in mod["ports"].values() if x["direction"] == "output"):
        raise Unfit(f"{side}: an output is the clock")


def _undefined(gold: dict, gate: dict) -> dict:
    """Where the source reads x, any value will do: it gets what the netlist has at the same place, if a name tells which that is, else 0.
    -> {gate bit: gold's new input bit}.  Any choice is allowed here, so a poor one only costs the proof."""
    at = {}
    for n, x in gate["netnames"].items():
        if not x["hide_name"]:
            at.update({(n, i): b for i, b in enumerate(x["bits"])})
    names = collections.defaultdict(list)
    for n, x in gold["netnames"].items():
        if not x["hide_name"]:
            for i, b in enumerate(x["bits"]):
                names[b].append((n, i))
    data = {q: d for c in gate["cells"].values() if "dff" in c["type"].lower() for q, d in zip(c["connections"]["Q"], c["connections"]["D"])}
    use = collections.defaultdict(list)
    for cn, c in gold["cells"].items():
        for p, bits in c["connections"].items():
            if c["port_directions"][p] == "input":
                for i, b in enumerate(bits):
                    use[b].append((cn, p, i))

    def choose(cn, p, i, depth=0):
        c = gold["cells"][cn]
        if "dff" in c["type"].lower() and p == "D":
            return next((data[at[nm]] for nm in names[c["connections"]["Q"][i]] if at.get(nm) in data), None)
        if c["type"] not in ("$mux", "$pmux", "$_MUX_") or p not in "AB" or depth > 60:
            return None
        y = c["connections"]["Y"][i % len(c["connections"]["Y"])]
        for nm in names.get(y, []):
            if nm in at:
                return at[nm]
        return next((r for u in use[y] if (r := choose(*u, depth + 1)) is not None), None)
    free = 1 + max(b for x in gold["netnames"].values() for b in x["bits"] if isinstance(b, int))
    free = max([free] + [b + 1 for c in gold["cells"].values() for bits in c["connections"].values() for b in bits if isinstance(b, int)])
    given = {}
    for cn, c in gold["cells"].items():
        for p, bits in c["connections"].items():
            if c["port_directions"][p] == "input":
                for i, b in enumerate(bits):
                    if b in ("x", "z"):
                        g = choose(cn, p, i)
                        if not isinstance(g, int):
                            bits[i] = g if g in ("0", "1") else "0"
                            continue
                        if g not in given:
                            given[g] = free
                            free += 1
                        bits[i] = given[g]
    return given


def miter(load: str, td: str, limit: float = 600) -> str:
    """Yosys commands that leave gold and gate, flat and processed -> path of the miter, TD/secn.aag.  Raises Unfit."""
    sys.path.insert(0, os.path.join(HERE, "flow"))
    import eqproof
    a = os.path.join(td, "pair.json")
    _yosys(f"{load.rstrip().rstrip(';')}; write_json {a}", limit)
    d = json.load(open(a))
    gold, gate = d["modules"]["gold"], d["modules"]["gate"]
    for side, m in (("source", gold), ("netlist", gate)):
        left = sorted({c["type"] for c in m["cells"].values() if not c["type"].startswith("$") or c["type"].startswith("$mem")})
        if left:
            raise Unfit(f"{side}: not flat, cells of type {', '.join(left)}")
        m["cells"] = {n: c for n, c in m["cells"].items() if c["type"] != "$scopeinfo"}
    if bad := eqproof.one_clock({"source": gold, "netlist": gate}):
        raise Unfit(f"clock: {bad}")
    if loose := eqproof.undriven(gate):
        raise Unfit(f"the netlist reads a signal that nothing drives: {loose}")
    for side, m in (("source", gold), ("netlist", gate)):
        _resets(side, m)
        _clock_read(side, m)
    outs = [{p: len(x["bits"]) for p, x in m["ports"].items() if x["direction"] != "input"} for m in (gold, gate)]
    if outs[0] != outs[1] or not outs[0]:
        raise Unfit(f"different outputs: {sorted(set(outs[0].items()) ^ set(outs[1].items()))[:6]}")
    if any(x["direction"] == "inout" for m in (gold, gate) for x in m["ports"].values()):
        raise Unfit("an inout port")
    wide = {p: len(x["bits"]) for p, x in gold["ports"].items() if x["direction"] == "input"}
    if other := [p for p, x in gate["ports"].items() if x["direction"] == "input" and wide.get(p, len(x["bits"])) != len(x["bits"])]:
        raise Unfit(f"inputs of different widths: {other[:6]}")
    # the names this function adds: a port of the design with one of them would be replaced, and a difference there never seen (#96, Kepler)
    mine = {ANY} | {DIFF + p for p in outs[0]}
    if taken := sorted(mine & {p for m in (gold, gate) for p in m["ports"]} | {n for m in (gold, gate) for n in m["netnames"] if n == ANY}):
        raise Unfit(f"the design already has a signal named {taken[0]}")
    blank = sum(b in ("x", "z") for x in gold["ports"].values() if x["direction"] == "output" for b in x["bits"])
    for p, x in gold["ports"].items():                   # an output that is x: any value, 0
        x["bits"] = ["0" if b in ("x", "z") and x["direction"] == "output" else b for b in x["bits"]]
    blank += sum(b in ("x", "z") for c in gold["cells"].values() for p, bits in c["connections"].items() if c["port_directions"][p] == "input" for b in bits)
    json.dump(blank, open(os.path.join(td, "undefined.json"), "w"))
    given = _undefined(gold, gate)
    for m, side, bits in ((gold, "input", list(given.values())), (gate, "output", list(given))):
        if given:
            m["ports"][ANY] = {"direction": side, "bits": bits}
            m["netnames"][ANY] = {"hide_name": 0, "bits": bits, "attributes": {}}
    bit = [10]

    def new(n):
        bit[0] += n
        return list(range(bit[0] - n, bit[0]))
    top = {"attributes": {}, "ports": {}, "cells": {}, "netnames": {}}
    con = {"gold": {}, "gate": {}}
    for side, m in (("gold", gold), ("gate", gate)):
        for p, x in m["ports"].items():
            if x["direction"] == "input" and p != ANY:
                if p not in top["ports"]:
                    top["ports"][p] = {"direction": "input", "bits": new(len(x["bits"]))}
                    top["netnames"][p] = {"hide_name": 0, "bits": top["ports"][p]["bits"], "attributes": {}}
                con[side][p] = top["ports"][p]["bits"]
            elif x["direction"] == "output":
                con[side][p] = new(len(x["bits"]))
    if given:
        con["gold"][ANY] = con["gate"][ANY]
    for i, p in enumerate(outs[0]):
        w, y = outs[0][p], new(outs[0][p])
        par = {"A_SIGNED": 0, "B_SIGNED": 0, "A_WIDTH": w, "B_WIDTH": w, "Y_WIDTH": w}
        top["cells"][f"ux_{i}"] = {"hide_name": 0, "type": "$xor", "parameters": {k: format(v, "032b") for k, v in par.items()}, "attributes": {},
                                   "port_directions": {"A": "input", "B": "input", "Y": "output"},
                                   "connections": {"A": con["gold"][p], "B": con["gate"][p], "Y": y}}
        top["ports"][DIFF + p] = {"direction": "output", "bits": y}
        top["netnames"][DIFF + p] = {"hide_name": 0, "bits": y, "attributes": {}}
    for side, m in (("gold", gold), ("gate", gate)):
        top["cells"][f"u_{side}"] = {"hide_name": 0, "type": side, "parameters": {}, "attributes": {},
                                     "port_directions": {p: x["direction"] for p, x in m["ports"].items()}, "connections": con[side]}
    # by what was built, not by names: each input bit of a side is an input of the whole (or the other side's any_value), each output pair is compared
    free = {b for x in top["ports"].values() if x["direction"] == "input" for b in x["bits"]} | set(con["gate"].get(ANY, []))
    for side, m in (("gold", gold), ("gate", gate)):
        if lost := [p for p, x in m["ports"].items() if x["direction"] == "input" and not set(con[side][p]) <= free]:
            raise Unfit(f"the comparison lost the input {lost[0]}")
    seen = [x["connections"] for n, x in top["cells"].items() if n.startswith("ux_")]
    shown = {b for x in top["ports"].values() if x["direction"] == "output" for b in x["bits"]}
    if any(not any(x["A"] == con["gold"][p] and x["B"] == con["gate"][p] and set(x["Y"]) <= shown for x in seen) for p in outs[0]):
        raise Unfit("the comparison lost an output")
    b, f = os.path.join(td, "both.json"), os.path.join(td, "secn.aag")
    json.dump({"modules": {"gold": gold, "gate": gate, "top": top}}, open(b, "w"))
    _yosys(f"read_json {b}; hierarchy -check -top top; flatten; techmap; opt_clean; dfflegalize -cell $_DFF_P_ 0; techmap; opt_clean; abc -g AND; "
           f"techmap; opt_clean; setundef -init -zero; write_aiger -zinit -ascii -symbols {f}", limit)
    # what Yosys made of it (Kepler, #96): as many inputs and outputs as went in
    _aag, _m, ni, _nl, no, _na = open(f).readline().split()
    width = sum(len(x["bits"]) for x in top["ports"].values() if x["direction"] == "input")
    if int(no) != sum(outs[0].values()) or int(ni) != width:
        raise Unfit(f"{no} outputs and {ni} inputs in the miter, {sum(outs[0].values())} and {width} went in")
    return f


def read(f):
    L = open(f).read().split("\n")
    h = L[0].split()
    if h[0] != "aag" or len(h) != 6:
        raise SystemExit("not a plain ASCII AIGER file")
    _m, ni, nl, no, na = map(int, h[1:])
    p = 1
    inp = [int(x) for x in L[p:p + ni]]
    p += ni
    lat = [tuple(map(int, x.split())) for x in L[p:p + nl]]
    p += nl
    if any(len(q) > 2 and q[2] != 0 for q in lat):
        raise SystemExit("a register doesn't start at 0")
    out = [int(x) for x in L[p:p + no]]
    p += no
    return inp, [q[:2] for q in lat], out, [tuple(map(int, x.split())) for x in L[p:p + na]]


def check(miter, rel, limit=3000):
    inp, lat, out, ands = read(miter)
    if not out:
        return False, "nothing is compared: no outputs"
    if set(rel) - {"_about", "never", "equal", "mux"}:
        return False, "unknown kind of relation"
    never, equal, mux = rel["never"], rel["equal"], rel["mux"]
    used = [r for t in never for r, _ in t] + [r for e in equal for r in e] + [r for m in mux for r in m]
    if any(not isinstance(r, int) or not 0 <= r < len(lat) for r in used) or any(len(t) < 1 or any(s not in (0, 1) for _, s in t) for t in never):
        return False, "a relation names no register"
    # (1) the start state: every register 0, so a literal is 1 exactly when it is inverted; equal and mux hold by themselves
    if any(all(s for _, s in t) for t in never):
        return False, "a relation doesn't hold at the start"
    # one circuit: the registers' present values become inputs; the miter's own gates follow unchanged
    top = [max([x >> 1 for a in ands for x in a] + [x >> 1 for x in inp] + [q >> 1 for q, _ in lat] + [0])]
    gates = list(ands)

    def AND(a, b):
        top[0] += 1
        gates.append((2 * top[0], a, b))
        return 2 * top[0]

    def tree(x):
        x = list(x) or [1]
        while len(x) > 1:
            x = [AND(x[i], x[i + 1]) if i + 1 < len(x) else x[i] for i in range(0, len(x), 2)]
        return x[0]

    def same(a, b):
        return AND(AND(a, b) ^ 1, AND(a ^ 1, b ^ 1) ^ 1) ^ 1

    def hold(v):                                         # one literal: all relations hold for the register values v
        x = [tree(v[r] ^ s for r, s in t) ^ 1 for t in never] + [same(v[a], v[b]) for a, b in equal]
        return tree(x + [same(v[g], AND(AND(v[c], v[t]) ^ 1, AND(v[c] ^ 1, v[e]) ^ 1) ^ 1) for g, t, c, e in mux])
    now, nxt = [q for q, _ in lat], [n for _, n in lat]
    bad = AND(hold(now), AND(hold(nxt), tree(o ^ 1 for o in out)) ^ 1)
    ids = {0: 0}
    for x in inp + now:
        ids[x >> 1] = len(ids)
    if len(ids) != len(inp) + len(now) + 1:
        raise SystemExit("an input or register is named twice")
    made = set(ids)
    todo = {o >> 1: (o, a, b) for o, a, b in gates}
    if len(todo) != len(gates) or made & set(todo) or any(o & 1 for o, _, _ in gates):
        raise SystemExit("a gate is defined twice")
    order = []
    st = [bad >> 1]                                      # only what the question needs, in topological order
    path = set()
    while st:
        v = st[-1]
        if v in ids:
            st.pop()
            continue
        if v not in todo:
            raise SystemExit("a gate reads a signal that nothing drives")
        need = [x >> 1 for x in todo[v][1:] if x >> 1 not in ids]
        if need:
            if v in path:
                raise SystemExit("a loop of gates")
            path.add(v)
            st += need
        else:
            ids[v] = len(ids)
            order.append(todo[v])
            st.pop()
    z = lambda x: 2 * ids[x >> 1] + (x & 1)  # noqa: E731
    with tempfile.TemporaryDirectory() as td:
        with open(f"{td}/q.aag", "w") as h:
            n = len(inp) + len(now)
            h.write(f"aag {n + len(order)} {n} 0 1 {len(order)}\n" + "".join(f"{2 * i + 2}\n" for i in range(n)) + f"{z(bad)}\n")
            h.writelines(f"{z(o)} {max(z(a), z(b))} {min(z(a), z(b))}\n" for o, a, b in order)
        r = subprocess.run(["yosys", "-q", "-p", f"read_aiger {td}/q.aag; write_aiger {td}/q.aig"], capture_output=True, text=True)
        if r.returncode:
            return False, "yosys: " + r.stderr[-200:]
        try:
            q = subprocess.run(["yosys-abc", "-c", f"read_aiger {td}/q.aig; print_stats; dsat -C 0 -I 0; print_status"], capture_output=True, text=True,
                               timeout=limit).stdout
        except subprocess.TimeoutExpired:
            return False, "out of time"
    q = re.sub(r"\x1b\[[0-9;]*m", "", q)
    if re.search(r"\bUNSATISFIABLE\b", q) and not re.search(r"(?<!UN)SATISFIABLE|UNDECIDED", q):
        return True, f"{len(never)} never, {len(equal)} equal, {len(mux)} mux; {len(out)} outputs"
    return False, "not proved: " + " ".join(q.split())[-160:]


def ports(mod: dict) -> dict:
    return {p: (x["direction"], len(x["bits"])) for p, x in mod["ports"].items()}


def prove(load: str, limit: float = 1200, design: dict | None = None) -> tuple:
    """Are the modules gold and gate that `load` leaves equal?  -> (True, how), or (False, why it isn't proven: nothing about a difference)
    design: {"gold": the source's ports, "gate": the netlist's} as ports() gives them before anything was renamed, cut or moved; both sides must
    still have them all.  (Cutting a memory out adds ports.)"""
    with tempfile.TemporaryDirectory() as td:
        try:
            f = miter(load, td, limit)
            for side, want in (design or {}).items():
                have = ports(json.load(open(os.path.join(td, "pair.json")))["modules"][side])
                if lost := sorted(p for p in want if have.get(p) != want[p]):
                    raise Unfit(f"{side} lost the design's port {lost[0]} on the way")
        except Unfit as e:
            return False, str(e)
        except subprocess.TimeoutExpired:
            return False, "out of time (building the comparison)"
        try:
            p = subprocess.run([sys.executable, os.path.join(HERE, "flow", "jointsearch.py"), td], capture_output=True, text=True, timeout=limit)
        except subprocess.TimeoutExpired:
            return False, "out of time (search for relations)"
        rel = os.path.join(td, "rel.json")
        if p.returncode or not os.path.exists(rel):
            return False, "the search found no relations that keep themselves: " + (p.stderr.strip() or p.stdout.strip() or "-").split("\n")[-1][-160:]
        try:
            good, why = check(f, json.load(open(rel)), limit)
            if good and (n := json.load(open(os.path.join(td, "undefined.json")))):
                why += f"; the source reads undefined values at {n} places, where any value is accepted"
            return good, why
        except SystemExit as e:
            return False, str(e)


if __name__ == "__main__":
    ok, why = check(sys.argv[1], json.load(open(sys.argv[2])))
    print("PROVED" if ok else "REFUSED", why)
    sys.exit(0 if ok else 1)

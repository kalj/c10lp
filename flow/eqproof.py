# SPDX-License-Identifier: GPL-3.0-or-later
"""Yosys commands that prove two modules `gold` and `gate` equivalent from power-up.

equiv_induct alone proves only that two circuits which have agreed at every compared point for DEPTH cycles never diverge.  A wrong
circuit can pass: with an output stuck at 1 where the source has a bit of a shift register whose all-ones state repeats, DEPTH
cycles of agreement force that state (found 2026-12-31 by mapping/ptcontrol.py, #106).  So the base case is proven too: with
every register 0, as the device powers up, all compared points agree in the first DEPTH cycles for every input.

These commands don't see clocks: they let every register step together, so a register on the falling edge or on another signal
would pass as one on the clock (Kepler, #108).  one_clock() checks that apart from the proof: all registers of both modules on the
rising edge of one input port, the same for both."""
import json
import os
import random
import re
import subprocess
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_MAKE = "equiv_make gold gate equiv; hierarchy -top equiv; async2sync; "


def one_clock(mods: dict) -> str | None:
    """None if every register of these modules (Yosys JSON, after proc and flatten) steps on the rising edge of the same
    input port, else what's wrong."""
    seen = set()
    for mod, m in mods.items():
        port = {b: n for n, p in m["ports"].items() if p["direction"] == "input" for b in p["bits"]}
        for name, c in m["cells"].items():
            if not re.search(r"ff|latch|sr|mem", c["type"], re.I) or c["type"] in ("$shr", "$sshr"):
                continue
            fine = re.fullmatch(r"\$_(?:|SD|AL|D)FF(?:|E|CE|SR|SRE)_([PN])[PN01]*_", c["type"])
            if fine:                                     # Yosys's gate-level registers: $_DFFE_PP_, the first letter is the clock's edge
                pol, clk = "01"[fine[1] == "P"], c["connections"].get("C")
            else:
                pol, clk = c["parameters"].get("CLK_POLARITY"), c["connections"].get("CLK")
            if pol is None or clk is None or len(clk) != 1:
                return f"{mod}: {name} ({c['type']}): not a register with a clock"
            if int(str(pol), 2) != 1:
                return f"{mod}: {name}: on the falling edge"
            if clk[0] not in port:
                return f"{mod}: {name}: its clock isn't an input port"
            seen.add(port[clk[0]])
    return f"registers on {len(seen)} clocks: {', '.join(sorted(seen))}" if len(seen) > 1 else None


def undriven(mod: dict) -> str | None:
    """None, or an input of a cell or an output port of this module (Yosys JSON) that nothing drives, or that is the constant x or z.  The
    proof takes such an input as 0 (Kepler, #118); what the chip reads there is for the flow and the silicon to say: an unconnected
    address pin of a memory block reads 1.  Names that nothing reads don't matter."""
    ports = list(mod["ports"].items())
    cells = [(n, c, p, bits) for n, c in mod["cells"].items() for p, bits in c["connections"].items()]
    driven = {b for _, p in ports if p["direction"] != "output" for b in p["bits"]} | {
        b for _, c, p, bits in cells if c["port_directions"][p] != "input" for b in bits}
    read = [(f"{n}.{p}", b) for n, c, p, bits in cells if c["port_directions"][p] == "input" for b in bits]
    for where, b in read + [(n, b) for n, p in ports if p["direction"] == "output" for b in p["bits"]]:
        if b not in driven and b not in ("0", "1"):
            return f"{where} reads {b if isinstance(b, str) else next((n for n, x in mod['netnames'].items() if b in x['bits']), 'a net')}"
    return None


def run(load: str, cmd: str, **kw) -> subprocess.CompletedProcess:
    """yosys -q on `load` (leaves the modules gold and gate, processed and flat) and the proof `cmd`; returncode 1 also if the
    clocks don't pass one_clock(), or gate, the circuit to be built, reads something undriven().  Gold may: an x in the source means that any
    value will do, and gate has chosen 0."""
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "loaded.json")
        p = subprocess.run(["yosys", "-q", "-p", f"{load.rstrip().rstrip(';')}; write_json {f}; {cmd}"], capture_output=True, text=True, **kw)
        if p.returncode == 0:
            mods = json.load(open(f))["modules"]
            left = sorted({c["type"] for n in ("gold", "gate") for c in mods[n]["cells"].values() if not c["type"].startswith("$")})
            bad = f"not flat, cells of type {', '.join(left)}" if left else one_clock({n: mods[n] for n in ("gold", "gate")})
            if bad:
                return subprocess.CompletedProcess(p.args, 1, p.stdout, p.stderr + f"clock: {bad}\n")
            if loose := undriven(mods["gate"]):
                return subprocess.CompletedProcess(p.args, 1, p.stdout, p.stderr + f"undriven: {loose}\n")
        return p


def _feeds(cell: dict, k: int, width: int) -> list:
    """The input bits that bit k of a cell's output can depend on: in a sum the bits up to k, in a bitwise cell, a multiplexer or a register bit
    k, else all.  Used to choose the points worth comparing, never to excuse an output, so a slip here can only leave a proof open."""
    t, out = cell["type"], []
    for p, bits in cell["connections"].items():
        if cell["port_directions"].get(p) == "output":
            continue
        if t in ("$add", "$sub", "$neg"):
            out += bits[:k + 1]
        elif len(bits) == width and width > 1 and (t in ("$and", "$or", "$xor", "$xnor", "$not", "$pos", "$mux") or t.endswith(("dff", "dffe", "dffsr", "dffce"))):
            out += bits[k:k + 1]
        else:
            out += bits
    return out


def pairs_by_simulation(load: str, clock: str, rounds: int = 40, removed: bool = False, quiet: bool = False, **kw) -> list:
    """[(net of gold, net of gate)]: registers with the same values in a simulation of both modules with the same pseudo-random
    inputs, where that trace belongs to one register on each side.  The first simulation starts from power-up; the next ones start the
    registers paired so far at 1, or at random values, the same on both sides, so that the high bits of a counter move too.  Only a hint
    for the proof (Kepler, #108): a wrong pair is a compared point that fails.
    removed: only the registers of gold without a net of that name in gate, which synthesis removed (SERV, #96): [(net of gold, "1'0", "1'1" or
    a net of gate, "~" before it: inverted)], the constant it stays at from power-up on, or a register it is always equal to, or always the
    inverse of (a register that starts at 1 is stored inverted, #114); and (net of both, None): no output of
    gold depends on it, so synthesis may have put anything there, or nothing drives it in gate: no point to compare.  Never a port.
    quiet: ten times as many random cycles (a word of a memory that isn't written in them looks constant, #114), then 20,000 cycles of all
    inputs at 0: random inputs can hold a design in its reset for good (SERV's board program: 16,384 cycles without all four pins high)."""
    with tempfile.TemporaryDirectory() as td:
        f, w, vcd = (os.path.join(td, x) for x in ("loaded.json", "sim.v", "sim.vcd"))
        subprocess.run(["yosys", "-q", "-p", f"{load.rstrip().rstrip(';')}; write_json {f}"], check=True, capture_output=True, **kw)
        design = json.load(open(f))
        mods = design["modules"]
        ins = [(n, len(p["bits"])) for n, p in mods["gold"]["ports"].items() if p["direction"] == "input" and n != clock]
        # a 31-bit shift register feeds the inputs, each from taps of its own.  In 16 phases of 20 cycles (100 in the first simulation)
        # every input is mostly 0 or mostly 1 (7 cycles of 8), input i by bit i % 4 of the phase: a counter with a clear also gets to count
        pin = lambda k: f"!q & ((&{{s[{(7 * k + 3) % 31}], s[{(11 * k + 5) % 31}], s[{(5 * k + 1) % 31}]}}) ^ p[{k % 4}])"  # noqa: E731
        con = "".join(f", .{n}({{{', '.join(pin(i + k) for k in range(width))}}})" for i, (n, width) in enumerate(ins))
        bit_of, names = {}, {}                           # (module, net) -> its register's output bit; the other way round, all nets
        for m in ("gold", "gate"):
            q = {b for c in mods[m]["cells"].values() if re.search(r"ff", c["type"], re.I) for b in c["connections"]["Q"]}
            for n, net in mods[m]["netnames"].items():
                if len(net["bits"]) == 1 and net["bits"][0] in q and not re.search(r"\s", n):
                    bit_of[m, n] = net["bits"][0]
                    names.setdefault((m, net["bits"][0]), []).append(n)

        def start(m, bit, v):                            # the starting value of one register, on every net that has it
            for net in mods[m]["netnames"].values():
                if bit in net["bits"]:
                    old = net.setdefault("attributes", {}).get("init", "x" * len(net["bits"])).rjust(len(net["bits"]), "0")
                    net["attributes"]["init"] = "".join(v if b == bit else o for b, o in zip(reversed(net["bits"]), old))

        def simulate(phase, quiet=0, rounds=1):
            """{(module, register's bit): its values, as (time, value) changes}"""
            json.dump(design, open(f, "w"))
            open(w, "w").write(f"module simtop(input clk); reg [30:0] s; initial s = 31'h2ACE1357; reg [6:0] c; initial c = 0; reg [3:0] p; initial p = 0; reg [3:0] r; initial r = 0; reg q; initial q = 0;\n"
                               "always @(negedge clk) begin s <= {s[23:0], s[30:24] ^ s[27:21]}; "
                               f"if (c == {phase - 1}) begin c <= 0; p <= p + 1; if (&p) begin r <= r + 1; if (r == {rounds - 1} & {int(bool(quiet))}) q <= 1; end end else c <= c + 1; end\n"
                               + "".join(f"  {m} u_{m} (.{clock}(clk){con});\n" for m in ("gold", "gate")) + "endmodule\n")
            subprocess.run(["yosys", "-q", "-p", f"read_json {f}; read_verilog {w}; hierarchy -top simtop; proc; "
                            f"sim -clock clk -n {16 * phase * rounds + quiet} -zinit -vcd {vcd} simtop"], check=True, capture_output=True, **kw)
            ids, scope, trace, t = {}, [], {}, 0
            for ln in open(vcd):
                x = ln.split()
                if not x:
                    continue
                if x[0] == "$scope":
                    scope.append(x[2])
                elif x[0] == "$upscope":
                    scope.pop()
                elif x[0] == "$var":
                    k = (scope[-1][2:], x[4].lstrip("\\")) if scope and scope[-1] in ("u_gold", "u_gate") else None
                    if k in bit_of and names[k[0], bit_of[k]][0] == k[1]:
                        ids.setdefault(x[3], []).append((k[0], bit_of[k]))
                elif ln[0] == "#":
                    t = int(ln[1:])
                elif ln[0] in "01xzb":
                    v, i = (x[0][1:], x[1]) if ln[0] == "b" else (ln[0], x[0][1:])
                    for k in ids.get(i, ()):
                        trace.setdefault(k, []).append((t, v))
            return trace
        pairs, idle, rnd = {}, 0, random.Random(1)
        if removed:
            trace = simulate(100, *(20_000, 10) if quiet else ())
            same = {}
            for (m, bit), tr in trace.items():
                if m == "gate":
                    same.setdefault(tuple(v for _, v in tr) if len(tr) == 1 else tuple(tr), names[m, bit][0])
            # a name can outlive its register: one of a memory's words, stored inverted, leaves its old name on a net that nothing drives
            # (#114).  Such a name is as good as gone; it is taken out (None) so that it isn't compared with the register
            gate = mods["gate"]
            driven = {b for c in gate["cells"].values() for p, bits in c["connections"].items() if c["port_directions"].get(p) != "input" for b in bits}
            driven |= {b for p in gate["ports"].values() for b in p["bits"]}
            loose = {n for n, x in gate["netnames"].items() if n not in gate["ports"] and not any(isinstance(b, str) or b in driven for b in x["bits"])}
            found, old = [], []
            for (m, bit), tr in sorted(trace.items()):
                if m == "gold" and not any(n in gate["netnames"] and n not in loose for n in names[m, bit]):
                    before = len(found)
                    if len(tr) == 1 and tr[0][1] in "01":
                        found.append((names[m, bit][0], f"1'{tr[0][1]}"))
                    elif len(tr) > 1 and tuple(tr) in same:
                        found.append((names[m, bit][0], same[tuple(tr)]))
                    elif len(tr) > 1 and (turned := tuple((t, {"0": "1", "1": "0"}.get(v, v)) for t, v in tr)) in same:
                        found.append((names[m, bit][0], "~" + same[turned]))
                    if len(found) > before:
                        old += [(n, None) for n in names[m, bit] if n in loose]
            # what the outputs of gold depend on, backwards from its output ports
            by_out, gold = {}, mods["gold"]
            for c in gold["cells"].values():
                for p, bits in c["connections"].items():
                    if c["port_directions"].get(p) != "input":
                        for k, b in enumerate(bits):
                            by_out.setdefault(b, []).append((c, k, len(bits)))
            live, todo = set(), [b for p in gold["ports"].values() if p["direction"] != "input" for b in p["bits"]]
            while todo:
                b = todo.pop()
                if b not in live:
                    live.add(b)
                    todo += [x for c, k, w in by_out.get(b, ()) for x in _feeds(c, k, w)]
            ports = {n for m in mods.values() for n in m["ports"]}
            return found + old + [(n, None) for n in sorted(mods["gate"]["netnames"]) if n not in ports and n in gold["netnames"]
                                  and (n, None) not in old and not live & set(gold["netnames"][n]["bits"])]
        for r in range(rounds):
            for a, b in pairs.items():                   # odd rounds: all 1, even: random; the first: as they power up
                v = "1" if r % 2 else rnd.choice("01")
                start("gold", a, v)
                start("gate", b, v)
            by = {"gold": {}, "gate": {}}
            for (m, bit), tr in simulate(20 if r else 100).items():
                if len(tr) > 1 and bit not in (pairs if m == "gold" else pairs.values()):
                    by[m].setdefault(tuple(tr), []).append(bit)
            new = {a[0]: by["gate"][tr][0] for tr, a in by["gold"].items() if len(a) == 1 and len(by["gate"].get(tr, ())) == 1}
            pairs |= new
            idle = 0 if new else idle + 1
            if idle == 2 or all(b in pairs for (m, b) in names if m == "gold"):
                break
        ports = {m: {b for p in mods[m]["ports"].values() for b in p["bits"]} for m in ("gold", "gate")}
        return [(names["gold", a][0], names["gate", b][0]) for a, b in pairs.items() if not (a in ports["gold"] or b in ports["gate"])]


def with_hints(load: str, gone: list, path: str, **kw) -> str:
    """Yosys commands that load gold and gate with pairs_by_simulation(removed=True)'s answer put into gate, as nets with the names of gold's
    registers: points to prove.  The inverters go in through the file `path`: Yosys has no command that adds a cell."""
    load += "cd gate; " + "".join(f"rename {a} unread_{i}; " for i, (a, b) in enumerate(gone) if b is None) + "cd ..; "       # first: they make room
    turned = [(a, b[1:]) for a, b in gone if b and b.startswith("~")]
    if turned:
        subprocess.run(["yosys", "-q", "-p", f"{load.rstrip().rstrip(';')}; write_json {path}"], check=True, capture_output=True, **kw)
        design = json.load(open(path))
        gate = design["modules"]["gate"]
        named = [n["bits"] for m in (gate["netnames"], gate["ports"]) for n in m.values()]
        wired = [bits for c in gate["cells"].values() for bits in c["connections"].values()]
        new = 1 + max(b for bits in named + wired for b in bits if isinstance(b, int))           # a net nothing else has (Kepler, #113)
        for k, (a, b) in enumerate(turned):
            if a in gate["netnames"] or len(gate["netnames"][b]["bits"]) != 1:
                raise KeyError(a)
            gate["netnames"][a] = {"hide_name": 0, "bits": [new + k], "attributes": {}}
            gate["cells"][f"turned_{k}"] = {"hide_name": 0, "type": "$_NOT_", "parameters": {}, "attributes": {}, "port_directions": {"A": "input", "Y": "output"},
                                            "connections": {"A": gate["netnames"][b]["bits"], "Y": [new + k]}}
        json.dump(design, open(path, "w"))
        load = f"read_json {path}; "
    return load + "cd gate; " + "".join(f"add -wire {a} 1; connect -set {a} {b}; " for a, b in gone if b and not b.startswith("~")) + "cd ..; "


def late_difference(load: str, clock: str, cycles: int = 100_000, **kw) -> tuple[bool | None, str]:
    """Do the outputs of gold and gate differ within `cycles` cycles of simulation from power-up, with the same pseudo-random inputs?
    (True, when), (False, how far it got: all cycles, or as many as the timeout allows), or (None, why it has no answer).  For a source check without a proof (#113, Kepler): a difference
    that needs a counter to reach 200 is beyond the bounded search.  The inputs' level changes every 512 cycles (as in
    pairs_by_simulation), and how often they leave it too: 1 cycle in 8, in 64, in 1024, or never, so a counter with a clear gets far.
    After 65,536 cycles all inputs stay at 0: a design that needs many cycles without a reset (SERV's board program) then runs."""
    with tempfile.TemporaryDirectory() as td:
        f, w = os.path.join(td, "loaded.json"), os.path.join(td, "late.v")
        try:
            subprocess.run(["yosys", "-q", "-p", f"{load.rstrip().rstrip(';')}; write_json {f}"], check=True, capture_output=True, **kw)
            ports = json.load(open(f))["modules"]["gold"]["ports"]
            ins = [(n, len(p["bits"])) for n, p in ports.items() if p["direction"] == "input" and n != clock]
            outs = [(n, len(p["bits"])) for n, p in ports.items() if p["direction"] == "output"]
            tap = lambda k, j: f"s[{((2 * j + 3) * k + 7 * j + j * j) % 63}]"  # noqa: E731
            some = lambda k, n: "&{" + ", ".join(tap(k, j) for j in range(n)) + "}"  # noqa: E731
            pin = lambda k: (f"!c[16] & ((c[14:13] == 0 ? {some(k, 3)} : c[14:13] == 1 ? {some(k, 6)} : c[14:13] == 2 ? {some(k, 10)} : 1'b0) "  # noqa: E731
                             f"^ c[{9 + k % 4}])")
            con = "".join(f", .{n}({{{', '.join(pin(i + k) for k in range(width))}}})" for i, (n, width) in enumerate(ins))
            wires = "".join(f"wire [{width - 1}:0] {m}_{n}; " for m in ("gold", "gate") for n, width in outs)
            both = lambda m: "".join(f", .{n}({m}_{n})" for n, _ in outs)  # noqa: E731
            differ = " | ".join(f"((^(gold_{n} ^ gate_{n}) === 1'bx) ? 1'b0 : gold_{n} != gate_{n})" for n, _ in outs)
            open(w, "w").write(f"module simtop(input clk); reg [62:0] s; initial s = 63'h2ACE13579BDF0246; reg [16:0] c; initial c = 0; {wires}\n"
                               "always @(negedge clk) begin s <= {s[55:0], s[62:55] ^ s[61:54]}; c <= c + 1; end\n"
                               + "".join(f"{m} u_{m} (.{clock}(clk){con}{both(m)});\n" for m in ("gold", "gate"))
                               + f"always @* assert (!({differ}));\nendmodule\n")
            p = subprocess.run(["yosys", "-p", f"read_json {f}; read_verilog -formal {w}; hierarchy -top simtop; proc; flatten; chformal -lower; opt_clean; "
                                f"sim -clock clk -n {cycles} -zinit -assert simtop"], capture_output=True, text=True, **kw)
        except subprocess.TimeoutExpired as e:           # stops at the first difference, so none up to the last cycle it names
            said = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else e.stdout or ""
            at = re.findall(r"Simulating cycle (\d+)\D", said)  # \D: the last line may be cut off inside the number
            return (False, f"{int(at[-1]) // 2} cycles") if at and int(at[-1]) > 1 else (None, "the long simulation ran out of time")
        except (subprocess.CalledProcessError, KeyError) as e:
            return None, f"no long simulation ({type(e).__name__})"
        said = p.stdout + p.stderr
        if p.returncode == 0:
            return False, f"{cycles} cycles"
        at = re.findall(r"Simulating cycle (\d+)", said)
        if at and re.search(r"Assert \S+ failed|assertion.*failed|failed.*assert", said[said.rfind("Executing SIM"):], re.I):
            return True, f"about cycle {int(at[-1]) // 2}"
        return None, "no long simulation: " + " ".join(said[-200:].split())


def commands(depth: int, joint: bool = False) -> str:
    """The proof, after the two modules are loaded; Yosys exits with an error unless both halves hold.

    joint: the induction over all points at once, without equiv_simple before it.  equiv_induct assumes earlier agreement only of the points
    not proven yet, so what is behind a point that equiv_simple has proven can stay open (SERV, #96: 4 of 456 at depth 1 and 4 others at
    depth 2; at once all 456, in 3 s instead of 40).  Each point: if all agreed in the last DEPTH cycles, it agrees now; equiv_status
    demands all of them, and the base case covers the first cycles."""
    simple = "" if joint else f"equiv_simple -seq {depth}; "
    return (f"design -save loaded; {_MAKE}{simple}equiv_induct -seq {depth}; equiv_status -assert; "
            f"design -load loaded; {base(depth)}")


def base(depth: int) -> str:
    """Only the base case: each $equiv cell becomes an assertion; DEPTH cycles (at least 1) from all-zero registers."""
    return (f"{_MAKE}techmap -map {os.path.join(HERE, 'data', 'equiv_assert.v')} t:$equiv; opt_clean; select -assert-none t:$equiv; "
            f"select -assert-min 1 t:$assert; sat -verify -tempinduct-baseonly -prove-asserts -set-init-zero -maxsteps {depth + 1} equiv")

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


def run(load: str, cmd: str, **kw) -> subprocess.CompletedProcess:
    """yosys -q on `load` (leaves the modules gold and gate, processed and flat) and the proof `cmd`; returncode 1 also if the
    clocks don't pass one_clock()."""
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "loaded.json")
        p = subprocess.run(["yosys", "-q", "-p", f"{load.rstrip().rstrip(';')}; write_json {f}; {cmd}"], capture_output=True, text=True, **kw)
        if p.returncode == 0:
            mods = json.load(open(f))["modules"]
            left = sorted({c["type"] for n in ("gold", "gate") for c in mods[n]["cells"].values() if not c["type"].startswith("$")})
            bad = f"not flat, cells of type {', '.join(left)}" if left else one_clock({n: mods[n] for n in ("gold", "gate")})
            if bad:
                return subprocess.CompletedProcess(p.args, 1, p.stdout, p.stderr + f"clock: {bad}\n")
        return p


def commands(depth: int) -> str:
    """The proof, after the two modules are loaded; Yosys exits with an error unless both halves hold."""
    return (f"design -save loaded; {_MAKE}equiv_simple -seq {depth}; equiv_induct -seq {depth}; equiv_status -assert; "
            f"design -load loaded; {base(depth)}")


def base(depth: int) -> str:
    """Only the base case: each $equiv cell becomes an assertion; DEPTH cycles (at least 1) from all-zero registers."""
    return (f"{_MAKE}techmap -map {os.path.join(HERE, 'data', 'equiv_assert.v')} t:$equiv; opt_clean; select -assert-none t:$equiv; "
            f"select -assert-min 1 t:$assert; sat -verify -tempinduct-baseonly -prove-asserts -set-init-zero -maxsteps {depth + 1} equiv")

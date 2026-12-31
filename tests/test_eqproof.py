#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""flow/eqproof.py: the equivalence proof holds from power-up, not only after some cycles of agreement."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "flow"))
import eqproof as E  # noqa: E402

ok = True


def check(what, cond):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + what)


def passes(gold: str, gate: str, cmd: str, regs: str = "") -> bool:
    """Do two modules with output Q = these expressions pass cmd?  a: a shift register whose all-ones state repeats, n: a counter."""
    mod = "module {}(input K, input A, output Q); reg [8:0] a = 0; reg [3:0] n = 0; " + regs + \
          " always @(posedge K) begin a <= {{a[7:0], ~(a[8] ^ a[4])}}; n <= n + 1; end assign Q = {}; endmodule\n"
    with tempfile.NamedTemporaryFile("w", suffix=".v") as f:
        f.write(mod.format("gold", gold) + mod.format("gate", gate))
        f.flush()
        p = subprocess.run(["yosys", "-p", f"read_verilog {f.name}; proc; opt_clean; splitnets; {cmd}"], capture_output=True, text=True)
    if p.returncode and not any(t in p.stderr + p.stdout for t in ("unproven $equiv cells in", "proof did fail")):
        raise SystemExit("Yosys ended in something else: " + p.stderr[-300:])
    return p.returncode == 0


STEP = "equiv_make gold gate equiv; hierarchy -top equiv; async2sync; equiv_simple -seq 10; equiv_induct -seq 10; equiv_status -assert"
check("control: the induction step alone accepts an output stuck at 1", passes("a[0]", "1'b1", STEP))
for k in (2, 10):
    check(f"depth {k}: ... and the whole proof refuses it", not passes("a[0]", "1'b1", E.commands(k)))
    check(f"depth {k}: equal circuits written differently pass", passes("a[0] & A", "~(~A | ~a[0])", E.commands(k)))
    check(f"depth {k}: a difference first seen in any of the first {k} cycles fails the base case",
          not any(passes("1'b0", f"n == {i}", E.base(k)) for i in range(k)))
    check(f"depth {k}: a difference for one input value fails it", not passes("a[0]", "a[0] ^ (A & n == 1)", E.base(k)))
check("control: a difference after the base case's cycles isn't its business (the induction refuses it)",
      passes("1'b0", "n == 14", E.base(10)) and not passes("1'b0", "n == 14", E.commands(10)))


# clocks (#108): the commands above let all registers step together, whatever clocks them; run() checks the clocks
def clocked(gold: str, gate: str, extra: str = "") -> tuple:
    """(run()'s verdict, what it says) for two modules with one register each, clocked as given."""
    mod = "module {}(input K, input D, input A, output reg Q = 0); {} always @({}) Q <= A; endmodule\n"
    wire = "wire k = K & D; reg h = 0;"
    with tempfile.NamedTemporaryFile("w", suffix=".v") as f:
        f.write(mod.format("gold", wire, gold) + mod.format("gate", wire, gate))
        f.flush()
        p = E.run(f"read_verilog {f.name}; proc; opt_clean; {extra}", E.commands(2))
        q = subprocess.run(["yosys", "-q", "-p", f"read_verilog {f.name}; proc; opt_clean; {extra} {E.commands(2)}"], capture_output=True)
    return p.returncode == 0, "clock: " in p.stderr, q.returncode == 0


for extra, how in (("", "registers as $dff"), ("techmap; opt_clean;", "gate-level registers")):
    check(f"{how}: the same clock passes", clocked("posedge K", "posedge K", extra) == (True, False, True))
    for ck, what in (("posedge D", "a data input"), ("negedge K", "the falling edge"), ("posedge k", "a LUT's output")):
        for pair in (("posedge K", ck), (ck, "posedge K"), (ck, ck)):
            if pair != ("posedge D", "posedge D"):       # one input port for all of them: that proof is sound
                check(f"{how}: {pair[0]} against {pair[1]} ({what}): refused for the clock, though the commands alone accept it",
                      clocked(*pair, extra) == (False, True, True))
check("one_clock: a latch or a register without a clock is refused", all(E.one_clock({"m": {"ports": {}, "cells": {"c": {
    "type": t, "parameters": {}, "connections": {"D": [2], "Q": [3], "E": [4]}}}}}) for t in ("$dlatch", "$_DLATCH_P_", "$ff", "$_FF_", "$sr")))
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

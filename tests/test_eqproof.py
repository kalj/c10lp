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

# starting values (#108): the registers' model keeps a power_up "high", so a circuit that starts at 0 instead isn't equivalent
def starts(gold: str, gate: str) -> bool:
    ff = "dffeas #(.power_up(\"{}\")) r (.d(q & A), .clk(K), .clrn(1'b1), .prn(1'b1), .ena(1'b1), .asdata(1'b0), .aload(1'b0), .sclr(1'b0), .sload(1'b0), .q(q));"
    with tempfile.NamedTemporaryFile("w", suffix=".v") as f:
        f.write("".join(f"module {n}(input K, input A, output Q); wire q; {ff.format(v)} assign Q = q; endmodule\n" for n, v in (("gold", gold), ("gate", gate))))
        f.flush()
        both = "".join(f"hierarchy -top {n}; proc; flatten; opt_clean -purge; design -stash {n}; design -load src; " for n in ("gold", "gate"))
        return E.run(f"read_verilog {f.name} {os.path.join(HERE, 'data', 'dffeas_equiv.v')}; design -save src; {both}design -reset; "
                     "design -copy-from gold gold; design -copy-from gate gate; ", E.commands(2)).returncode == 0


# SERV's case (#96): the induction over all points at once, without the simple step before it
P = "reg p0 = 0, p1 = 0, x = 0; always @(posedge K) begin p0 <= A; p1 <= p0; x <= (x ^ p1) | a[2]; end"
at_once = E.commands(1, joint=True)
check("all at once: equal circuits pass", passes("a[0] & A", "~(~A | ~a[0])", at_once) and passes("x ^ p1", "(x & ~p1) | (~x & p1)", at_once, P))
check("all at once: wrong ones are refused", not passes("a[0]", "1'b1", at_once) and not passes("x ^ p1", "x ^ p0", at_once, P)
      and not passes("1'b0", "n == 14", at_once) and not passes("1'b0", "n == 0", at_once))


def hinted(src: str, hint: str, net: str = "x ^ B") -> bool:
    """Is a netlist without the register f (or y) proven equal to a source that has it, given this hint of what it is?"""
    head = "module {}(input K, input A, input B, output Q); reg [15:0] n = 0; reg x = 0; {} endmodule\n"
    same = "always @(posedge K) begin if (A) n <= n + 1; x <= A ^ n[0]; end "
    with tempfile.NamedTemporaryFile("w", suffix=".v") as f:
        f.write(head.format("gold", same + src) + head.format("gate", same + f"assign Q = {net};"))
        f.flush()
        with tempfile.TemporaryDirectory() as td:
            load = E.with_hints(f"read_verilog {f.name}; proc; opt_clean; splitnets; ", [("f", hint)], os.path.join(td, "h.json"))
            got = [E.run(load, cmd).returncode == 0 for cmd in (at_once, E.commands(2))]
    return got[0] if got[0] == got[1] else None


# Kepler (#113): hints for registers that synthesis removed are points to prove, so a false one is refused however plausible it looks
check("a true hint: a flag that can't rise", hinted("reg f = 0; always @(posedge K) f <= f & A; assign Q = x ^ B ^ f;", "1'0") is True)
check("a true hint: a copy of another register", hinted("reg f = 0; always @(posedge K) f <= A ^ n[0]; assign Q = f ^ B;", "x") is True)
check("a true hint: the inverse of another register, which starts at 1", hinted("reg f = 1; always @(posedge K) f <= ~(A ^ n[0]); assign Q = ~f ^ B;", "~x") is True)
for what, src, hint in (("the inverse, but both start at 0", "reg f = 0; always @(posedge K) f <= ~(A ^ n[0]); assign Q = ~f ^ B;", "~x"),
                        ("the inverse except on a rare input", "reg f = 1; always @(posedge K) f <= ~(A ^ n[0] ^ (n == 9 & B)); assign Q = ~f ^ B;", "~x"),
                        ("equal, called the inverse", "reg f = 0; always @(posedge K) f <= A ^ n[0]; assign Q = f ^ B;", "~x")):
    check(f"a false hint is refused: {what}", hinted(src, hint) is False)
for what, src, hint in (("a sticky flag after 40,000 cycles", "reg f = 0; always @(posedge K) f <= f | (n == 40000); assign Q = x ^ B ^ f;", "1'0"),
                        ("a flag that a rare input sets", "reg f = 0; always @(posedge K) f <= n == 7 & ~A & B; assign Q = x ^ B ^ f;", "1'0"),
                        ("a flag set in cycle 5 only", "reg f = 0; reg [3:0] t = 0; always @(posedge K) begin if (!t[3]) t <= t + 1; f <= t == 4; end assign Q = x ^ B ^ f;", "1'0"),
                        ("a copy that differs on a rare input", "reg f = 0; always @(posedge K) f <= A ^ n[0] ^ (n == 9 & B); assign Q = f ^ B;", "x")):
    check(f"a false hint is refused: {what}", hinted(src, hint) is False)
check("registers that start at 1 on both sides, or at 0 on both: pass", starts("high", "high") and starts("low", "low") and starts("low", "dontcare"))
check("a register that starts at 1 on one side only: refused", not starts("high", "low") and not starts("low", "high"))


def reads(gate: str, gold: str = "q <= A; assign Q = q;") -> bool:
    """Is this netlist, which may read something that nothing drives, proven equal to the source?"""
    text = "".join(f"module {n}(input K, input A, input B, output Q); reg q = 0; {'wire u; ' if 'u' in body else ''}always @(posedge K) {body} endmodule\n"
                   for n, body in (("gold", gold), ("gate", gate)))
    with tempfile.NamedTemporaryFile("w", suffix=".v") as f:
        f.write(text)
        f.flush()
        got = {E.run(f"read_verilog {f.name}; proc; opt_clean; splitnets; ", cmd).returncode == 0 for cmd in (at_once, E.commands(2), E.commands(10))}
    return got.pop() if len(got) == 1 else None


# Kepler (#118): the proof takes what nothing drives as 0, the chip may not
for body in ("q <= A; assign Q = q ^ (u & B);", "q <= A ^ u;  assign Q = q;", "q <= A; assign Q = q ^ (1'bx & B);", "q <= A ^ 1'bz; assign Q = q;", "q <= A; assign Q = u;"):
    check(f"a netlist that reads something undriven is refused: {body}", reads(body) is False)
check("the same netlist without it passes, also with a name that nothing reads", reads("q <= A; assign Q = q;") is True and reads("q <= A; assign Q = q; (* keep *) wire unread;") is True)
check("an x in the source, for which the netlist has chosen 0, passes", reads("q <= A; assign Q = q;", "q <= A; assign Q = q ^ (1'bx & B);") is True)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

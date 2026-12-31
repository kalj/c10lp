#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""flow/snetlist.py prove_source(): the synthesised netlist against the Verilog source (#108).  A correct synthesis is proven
or undecided, never "different"; a planted synthesis error is never "proven", and nearly always "different"."""
import copy
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, "flow"), os.path.join(HERE, "lib")]
os.chdir(HERE)
import eqproof  # noqa: E402
import snetlist as S  # noqa: E402

SRC = {
    "enable, clears, a register starting at 1": (True, "reg [3:0] n = 0; reg s = 1; always @(posedge K or posedge D) if (D) n <= 0; else if (B) n <= n + 1; "
                                                "always @(posedge K) begin s <= (s & A) ^ n[2]; Q <= C ? 1'b0 : s ^ n[3]; end"),
    "a slow counter, its register names lost": (True, "reg [23:0] n = 0; always @(posedge K) n <= n + 1; always @* Q = n[23];"),
    "a small memory with contents": (True, "reg [1:0] m [0:3]; initial begin m[0] = 1; m[1] = 2; m[2] = 3; m[3] = 1; end reg [1:0] a = 0; "
                                    "always @(posedge K) begin a <= a + A; if (B) m[a] <= {C, D}; Q <= ^m[a]; end"),
    "arithmetic and a case": (True, "reg [7:0] x = 0; always @(posedge K) begin case ({A, B}) 0: x <= x + 3; 1: x <= x - 5; 2: x <= {x[6:0], C}; default: x <= ~x; endcase "
                             "Q <= x > 8'd77; end"),
}
ok = True


def check(what, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + what, "" if cond else detail)


with tempfile.TemporaryDirectory() as td:
    v, net, bad = (os.path.join(td, x) for x in ("t.v", "t.json", "bad.json"))
    for what, (want, body) in SRC.items():
        open(v, "w").write(f"module t(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q); {"" if "always @* Q" in body else "initial Q = 0; "}{body} endmodule\n")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog {v}; synth_intel -family cyclone10lp -nodsp -nobram -top t; write_json {net}"], check=True,
                       capture_output=True)
        good, how, p = S.prove_source(v, "t", net)
        check(f"{what}: {'proven' if good else 'undecided'}", good is want, how)
        d = json.load(open(net))
        cells = d["modules"]["t"]["cells"]
        wrong = {}
        ffs, luts = ([n for n, c in sorted(cells.items()) if c["type"] == t] for t in ("dffeas", "cyclone10lp_lcell_comb"))
        for n in ffs:                                    # every register: another starting value, D from another register
            x = copy.deepcopy(d)
            par = x["modules"]["t"]["cells"][n]["parameters"]
            par["power_up"] = "low" if par["power_up"] == "high" else "high"
            wrong[f"{n} starting value"] = x
        for n in luts:                                   # every LUT: its whole function inverted
            x = copy.deepcopy(d)
            par = x["modules"]["t"]["cells"][n]["parameters"]
            m = par["lut_mask"]
            par["lut_mask"] = "".join("10"[c == "1"] for c in m) if set(m) <= {"0", "1"} and len(m) == 16 else format(0xFFFF ^ int(m, 16), "04x")
            wrong[f"{n} inverted"] = x
        x = copy.deepcopy(d)                             # the falling edge: the clocks' check
        x["modules"]["t"]["cells"]["inv"] = {"hide_name": 0, "type": "$not", "parameters": {"A_SIGNED": 0, "A_WIDTH": 1, "Y_WIDTH": 1}, "attributes": {},
                                             "port_directions": {"A": "input", "Y": "output"}, "connections": {"A": x["modules"]["t"]["ports"]["K"]["bits"], "Y": [99999]}}
        x["modules"]["t"]["cells"][ffs[0]]["connections"]["clk"] = [99999]
        wrong["one register on the falling edge"] = x
        missed, open_ = [], []
        if "slow counter" in what:                       # a wrong high bit shows only after millions of cycles: never proven is what counts
            wrong = dict(list(wrong.items())[-2:])
        for w, x in wrong.items():
            json.dump(x, open(bad, "w"))
            r = S.prove_source(v, "t", bad, limit=5)[0]
            missed += [w] if r else []
            open_ += [w] if r is None else []
        check(f"{what}: {len(wrong)} planted synthesis errors, none proven, {len(wrong) - len(open_)} shown different", not missed and
              len(wrong) >= 2 and (len(open_) <= len(wrong) // 10 or "slow counter" in what), (missed, open_))
    # the pairs from the simulation are only a hint: exchanged ones must not give a proof, whatever the design
    want, body = SRC["enable, clears, a register starting at 1"]
    open(v, "w").write(f"module t(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q); {"" if "always @* Q" in body else "initial Q = 0; "}{body} endmodule\n")
    subprocess.run(["yosys", "-q", "-p", f"read_verilog {v}; synth_intel -family cyclone10lp -nodsp -nobram -top t; write_json {net}"], check=True, capture_output=True)
    real = eqproof.pairs_by_simulation
    got, gone = [], []

    def exchanged(*a, **k):
        r = real(*a, **k)
        ([] if k.get("quiet") else gone if k.get("removed") else got).extend(r)
        return [(g, r[(i + 1) % len(r)][1]) for i, (g, _) in enumerate(r)]
    eqproof.pairs_by_simulation = exchanged
    r = S.prove_source(v, "t", net, limit=10)
    eqproof.pairs_by_simulation = real
    check(f"{len(got)} pairs exchanged, and what {len(gone)} registers without a namesake are: undecided, not proven", len(got) == 5 and len(gone) == 4 and r[0] is None, (got, gone, r[:2]))
    check("... and refused",
          S.source_refused(*r[:2]), r[:2])
    check("refused: different, proof failed; out of time; not refused: proven",
          [S.source_refused(*x) for x in ((False, S.Reason("different", "x")), (None, S.Reason("failed", "x")), (None, S.Reason("not compared", "x")),
                                          (True, "by name"), (None, S.Reason("timeout", "x")))] == [True, True, True, False, True])
    check("... and refused without a kind, whatever the text says", S.source_refused(None, "no proof in time (60 s a step)"))
    # out of time: once more with ten times the limit, and only then (#113)
    for what, answers, want in (("proven the first time", [(True, "x", None)], [60]), ("failed", [(None, S.Reason("failed", "x"), None)], [60]),
                                ("different", [(False, S.Reason("different", "x"), None)], [60]),
                                ("out of time, then proven", [(None, S.Reason("timeout", "x"), None), (True, "x", None)], [60, 600]),
                                ("nothing compared, then failed", [(None, S.Reason("not compared", "x"), None), (None, S.Reason("failed", "x"), None)], [60, 600]),
                                ("out of time twice", [(None, S.Reason("timeout", "x"), None)] * 2, [60, 600])):
        asked, left = [], list(answers)
        got = S.prove_source_patiently("v", "t", prove=lambda _v, _t, limit: (asked.append(limit), left.pop(0))[1])
        check(f"{what}: asked with {want} s", asked == want and not left and got is answers[-1], (asked, got))
    # Kepler (#113): every step out of time, so nothing was compared: refused, also for the right netlist
    r = S.prove_source(v, "t", net, limit=0.01)
    check("nothing finishes in time: not compared, refused", r[0] is None and r[1].kind == "not compared" and S.source_refused(*r[:2]), (r[:2], r[1].kind))
    # the proofs out of time, both comparisons finished: refused as well (#113); the simulation cut short: refused
    real_run = eqproof.run
    eqproof.run = lambda load, cmd, **k: real_run(load, cmd, **k) if "-maxsteps 20" in cmd else (_ for _ in ()).throw(subprocess.TimeoutExpired("yosys", 1))
    r = S.prove_source(v, "t", net, limit=60)
    check("only the proofs out of time: refused", r[0] is None and r[1].kind == "timeout" and S.source_refused(*r[:2]), (r[:2], getattr(r[1], "kind", None)))
    real_late = eqproof.late_difference
    for cut in ((False, "99999 cycles"), (None, "no long simulation: x")):
        eqproof.late_difference = lambda *a, **k: cut
        r = S.prove_source(v, "t", net, limit=60)
        check(f"... with the simulation giving {cut}: refused", r[1].kind == "not compared" and S.source_refused(*r[:2]), (r[:2], r[1].kind))
    eqproof.run, eqproof.late_difference = real_run, real_late
    # Kepler's pairs (#113): a netlist that differs only when a counter reaches 200, beyond the bounded search
    def netlist(body, out):
        open(out + ".v", "w").write(f"module t(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q); initial Q = 0; {body} endmodule\n")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog {out}.v; synth_intel -family cyclone10lp -nodsp -nobram -top t; write_json {out}"], check=True, capture_output=True)
    count = "reg [9:0] {r} = 0; always @(posedge K) begin if ({clr}) {r} <= 0; else {r} <= {r} + 1; Q <= {r}[3] ^ C{late}; end"
    for what, reg, clr in (("the same register names", "n", "1'b0"), ("the register renamed", "m", "1'b0"), ("a clear in the way", "n", "A")):
        netlist(count.format(r="n", clr=clr, late=""), net)
        netlist(count.format(r=reg, clr=clr, late=f" ^ ({reg} == 200)"), bad)
        r = S.prove_source(net + ".v", "t", bad, limit=20)
        check(f"different only when a counter reaches 200, {what}: different", r[0] is False and "random inputs" in r[1], r[:2])
        r = S.prove_source(net + ".v", "t", net, limit=20)
        check(f"... and the right netlist, {what}: proven", r[0] is True, r[:2])
    load = f"read_verilog {net}.v; proc; rename t gold; read_verilog {net}.v; proc; rename t gate; "
    r = eqproof.late_difference(load, "K", 3000)
    check("the long simulation finds nothing between equal circuits, and says how far it got", r == (False, "3000 cycles"), r)
    r = eqproof.late_difference(load, "K", 10**7, timeout=5)
    check("... also when its time runs out", r[0] is False and 100 < int(r[1].split()[0]) < 10**7, r)
    real_run = subprocess.run

    def cut(cmd, **k):                                   # the output of a stopped run ends inside a number
        if cmd[1] == "-p" and "sim -clock" in cmd[2]:
            raise subprocess.TimeoutExpired(cmd, 1, output=b"Simulating cycle 1200.\nSimulating cycle 1201.\nSimulating cycle 12")
        return real_run(cmd, **k)
    eqproof.subprocess.run = cut
    r = eqproof.late_difference(load, "K", 10**7, timeout=5)
    eqproof.subprocess.run = real_run
    check("... and a number cut off at the end isn't taken for the last cycle", r == (False, "600 cycles"), r)
    r = eqproof.late_difference(load + "bogus; ", "K", 100)
    check("... and a run that fails is no answer", r[0] is None, r)

# SERV (#96): registers that synthesis removes (constant, a copy of another, unread), so the source has more than the netlist.  Synthesis
# is stood in for by hand-written netlists: the same circuit without them, and wrong ones
SRC = ("module t(input wire K, input wire A, input wire B, output reg Q); initial Q = 0; reg [2:0] z = 0; reg p = 0, q = 0, x = 0; reg [1:0] u = 0; reg [3:0] s = 0; "
       "always @(posedge K) begin z <= {1'b0, z[2:1]}; p <= A ^ s[3]; q <= A ^ s[3]; u <= {1'b1, B}; s <= {s[2:0], p & B}; x <= (q | z[0]) ^ s[1]; Q <= x; end endmodule\n")
FF = "always @(posedge K) begin p <= {p}; s <= {{s[2:0], {s0}}}; x <= {x}; Q <= x; end"
NET = ("module t(input wire K, input wire A, input wire B, output reg Q); initial Q = 0; reg p = 0, x = 0; reg [3:0] s = 0; wire [1:0] u = 0; ")
with tempfile.TemporaryDirectory() as td:
    v, g, j = (os.path.join(td, f) for f in ("t.v", "g.v", "t.json"))
    open(v, "w").write(SRC)
    for what, d, want in (("removed registers: proven", {}, True), ("... a wrong copy", {"x": "~p ^ s[1]"}, False), ("... a wrong constant", {"x": "s[1]"}, False),
                          ("... another register's input", {"s0": "p"}, False)):
        open(g, "w").write(NET + FF.format(**{"p": "A ^ s[3]", "s0": "p & B", "x": "p ^ s[1]", **d}) + " endmodule\n")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog {g}; proc; write_json {j}"], check=True, capture_output=True)
        r = S.prove_source(v, "t", j)
        good = r[0] is want and (not want or "3 registers that synthesis removed" in r[1] or "4 registers that synthesis removed" in r[1])
        ok &= good
        print(f"{'ok:  ' if good else 'FAIL:'} {what}: {r[0]} ({r[1][:170]})")
# the UART (#96): the upper bits of a counter that nothing reads; as a sum they feed only each other
with tempfile.TemporaryDirectory() as td:
    v, j = os.path.join(td, "t.v"), os.path.join(td, "t.json")
    head = "module t(input wire K, input wire A, input wire B, output reg Q); initial Q = 0; "
    for what, src, net, want in (
            ("unread upper bits: proven", "reg [7:0] n = 0; always @(posedge K) begin if (A) n <= n + 1; Q <= n[3] ^ B; end",
             "reg [3:0] m = 0; wire [7:0] n = {4'd0, m}; always @(posedge K) begin if (A) m <= m + 1; Q <= m[3] ^ B; end", True),
            ("... but one of them read: not", "reg [7:0] n = 0; always @(posedge K) begin if (A) n <= n + 1; Q <= n[4] ^ B; end",
             "reg [3:0] m = 0; wire [7:0] n = {4'd0, m}; always @(posedge K) begin if (A) m <= m + 1; Q <= n[4] ^ B; end", False)):
        open(v, "w").write(head + src + " endmodule\n")
        open(v + ".n", "w").write(head + net + " endmodule\n")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog {v}.n; proc; write_json {j}"], check=True, capture_output=True)
        r = S.prove_source(v, "t", j)
        ok &= r[0] is want
        print(f"{'ok:  ' if r[0] is want else 'FAIL:'} {what}: {r[0]} ({r[1][:120]})")
# SERV's program for the board (#96): random inputs hold the design in its reset, where every register looks constant; the copy that synthesis
# removed shows only in the run with quiet inputs
with tempfile.TemporaryDirectory() as td:
    v, j = os.path.join(td, "t.v"), os.path.join(td, "t.json")
    head = ("module t(input wire K, input wire A, input wire B, output reg Q); initial Q = 0; reg [12:0] t = 0; wire r = !t[12]; reg [4:0] n = 0; reg x = 0; "
            "always @(posedge K) begin if (A & B) t <= 0; else if (r) t <= t + 1; if (r) n <= 0; else n <= n + 1; if (r) x <= 0; else x <= n[4] ^ n[1]; end ")
    src = "reg y = 0; always @(posedge K) begin if (r) y <= 0; else y <= n[4] ^ n[1]; Q <= A ? x : y & B; end"
    for what, net, want in (("a copy that shows only after a long reset: proven", "always @(posedge K) Q <= A ? x : x & B;", True),
                            ("... taken for the constant it is during the reset: not", "always @(posedge K) Q <= A ? x : 1'b0;", False)):
        open(v, "w").write(head + src + " endmodule\n")
        open(v + ".n", "w").write(head + net + " endmodule\n")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog {v}.n; proc; write_json {j}"], check=True, capture_output=True)
        r = S.prove_source(v, "t", j)
        good = r[0] is want if want else r[0] is not True
        ok &= good
        print(f"{'ok:  ' if good else 'FAIL:'} {what}: {r[0]} ({r[1][:150]})")
# designs of benny's list (#113): a register that starts at 1 is stored inverted, and nothing in the netlist has its name; unproven until 31 Dec
import designcheck  # noqa: E402
import design  # noqa: E402
with tempfile.TemporaryDirectory() as td:
    for seed in (520031, 520313):
        top = f"rd{seed}"
        v, j = os.path.join(td, "t.v"), os.path.join(td, "t.json")
        open(v, "w").write(designcheck.design5(seed))
        syn = f"synth_intel -family cyclone10lp -nodsp -nobram -top {top}"
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_alu_bb.v; read_verilog {v}; {syn} -run begin:map_ffram; alumacc; techmap -map yosys/c10lp_alu_map.v; "
                        f"{syn} -run map_ffram:map_ffs; {design.ONLY_INIT0}; {syn} -run map_ffs:; write_json {j}"], check=True, capture_output=True)
        r = S.prove_source(v, top, j)
        good = r[0] is True and "or its inverse" in r[1]
        ok &= good
        print(f"{'ok:  ' if good else 'FAIL:'} {top}, registers stored inverted: {r[0]} ({r[1][-120:]})")
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

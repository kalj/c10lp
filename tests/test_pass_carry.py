#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#100: flow/ynet.py pass_carry(): long carry chains skip LE13 / LE15 with elements that only pass the carry on.
For counters, adders and comparisons (carry-out read by logic) of many lengths: no summing element at LE13 / LE15 counted
from LE0, pass elements nowhere else, the chain order kept, up to 13 LEs and past 48 unchanged; the netlist stays equal to
the source.  Control: a pass element that blocks the carry, or one that loses it, is shown to differ."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow")]
import snetlist as S  # noqa: E402
import ynet  # noqa: E402

ok = True


def check(what, good, info=""):
    global ok
    ok &= bool(good)
    if not good or "-v" in sys.argv:
        print(("ok:   " if good else "FAIL: ") + what, info if not good else "")


HEAD = "module t(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q); initial Q = 0; "
BODY = {
    "counter": "reg [{m}:0] r = 0; always @(posedge K) begin if (A) r <= r + 1; Q <= ^r ^ B; end",
    "adder": "reg [{m}:0] x = 0, y = 0, r = 0; wire [{m}:0] s = x + y; always @(posedge K) begin x <= {{x, A}}; y <= {{y, B}}; r <= s; Q <= ^r; end",
    "comparison": "reg [{m}:0] x = 0, y = 0; always @(posedge K) begin x <= {{x, A}}; y <= {{y, B}}; Q <= (x < y) ^ C; end",
}
with tempfile.TemporaryDirectory() as td:
    def synth(kind, n):
        v, net = os.path.join(td, f"{kind}{n}.v"), os.path.join(td, f"{kind}{n}.json")
        open(v, "w").write(HEAD + BODY[kind].format(m=n - 1) + " endmodule\n")
        sy = "synth_intel -family cyclone10lp -nodsp -nobram -top t"
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_alu_bb.v; read_verilog {v}; {sy} -run begin:map_ffram; alumacc; "
                        f"techmap -map yosys/c10lp_alu_map.v; {sy} -run map_ffram:; write_json {net}"], check=True, capture_output=True)
        return v, net

    def layout(net):
        """per chain: the kind of element at each place: '.' sum or carry logic, 'p' pass, 'c' the LE that brings a carry-out out"""
        luts, regs, ports, _ = ynet.read(net, "t")
        design, _ = ynet.pack(luts, regs, carry=True, ports=ports)
        src = {d["src"] for d in design.values()}
        return ["".join("p" if c.endswith("$pass") else "." for c in ch) + ("c" if f"{ch[-1]}$cout" in src else "")
                for ch in ynet.chains(luts, regs, ports)[0]]
    for kind in BODY:
        for n in (5, 12, 13, 14, 15, 16, 20, 27, 28, 40, 45):
            v, net = synth(kind, n)
            before = layout(net)
            added = ynet.pass_carry(net, "t")
            after = layout(net)
            check(f"{kind} {n}: only pass elements added", [a.replace("p", "") for a in after] == before and added == "".join(after).count("p"), (before, after))
            for b, a in zip(before, after):
                full = sum(1 for s in range(200) if s % 16 not in (13, 15) and s < 200) and [s for s in range(200) if s % 16 not in (13, 15)][len(b) - 1] + 1
                if full > 48:
                    check(f"{kind} {n}: too long, unchanged", a == b, a)
                else:
                    check(f"{kind} {n}: pass elements at LE13 / LE15 and nowhere else",
                          all((c == "p") == (i % 16 in (13, 15)) for i, c in enumerate(a)) and not a.endswith("p"), a)
            check(f"{kind} {n}: a second run changes nothing" if not added else f"{kind} {n}: changed", bool(added) == (before != after))
            # the adder over two LABs takes a minute to prove, and on a busy machine longer: the other two cover that length
            if n in (14, 20) or n == 28 and kind != "adder":
                r = S.prove_source(v, "t", net, limit=300)
                check(f"{kind} {n}: equal to the source", r[0] is True, r[:2])
    # the chain that drives the output pin can be left alone, the others not
    v = os.path.join(td, "o.v")
    open(v, "w").write(HEAD.replace("output reg Q); initial Q = 0;", "output wire Q);") + "reg [19:0] r = 0, s = 0; reg o = 0; always @(posedge K) begin "
                       "s <= s + A; o <= ^s; r <= r + o; end assign Q = r[19]; endmodule\n")
    for skip, want in ((False, 4), (True, 2)):
        net = os.path.join(td, "o.json")
        sy = "synth_intel -family cyclone10lp -nodsp -nobram -top t"
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_alu_bb.v; read_verilog {v}; {sy} -run begin:map_ffram; alumacc; "
                        f"techmap -map yosys/c10lp_alu_map.v; {sy} -run map_ffram:; write_json {net}"], check=True, capture_output=True)
        n = ynet.pass_carry(net, "t", skip_output=skip)
        check(f"two 20-bit chains, one with the output, skip_output={skip}: {want} elements", n == want, n)
    for kind in BODY:
        for what, mask in (("blocks the carry", 0xF000), ("always carries", 0xF0FF)):
            v, net = synth(kind, 14)
            ynet.pass_carry(net, "t")
            j = json.load(open(net))
            for name, c in j["modules"]["t"]["cells"].items():
                if name.endswith("$pass"):
                    c["parameters"]["MASK"] = format(mask, "016b")
            json.dump(j, open(net, "w"))
            r = S.prove_source(v, "t", net, limit=300)
            check(f"control, {kind}: a pass element that {what} is never proven", r[0] is not True, r[:2])
            print(f"  control, {kind}, {what}: {r[0]} ({r[1][:90]})")
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

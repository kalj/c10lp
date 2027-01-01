#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#96: flow/ynet.py drop_idle(): a carry chain's first elements with constant inputs are left out, the rest stays equal to the source: for a register with
1 to 4 constant low bits plus or minus a constant, and a comparison; a chain without such bits is unchanged.  Control: with the constant carry folded
in wrongly the netlist is never proven."""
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
CASES = {"+4": ("x + 4", 2, 2), "+2": ("x + 2", 1, 1), "+8": ("x + 8", 3, 3), "+16": ("x + 16", 4, 4), "+1": ("x + 1", 0, 0), "-2": ("x - 2", 1, 1),
         "-4": ("x - 4", 2, 2), "-8": ("x - 8", 3, 3)}
with tempfile.TemporaryDirectory() as td:
    def synth(name, body):
        v, net = os.path.join(td, f"{name}.v"), os.path.join(td, f"{name}.json")
        open(v, "w").write("module t(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q); initial Q = 0; " + body + " endmodule\n")
        sy = "synth_intel -family cyclone10lp -nodsp -nobram -top t"
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_alu_bb.v; read_verilog {v}; {sy} -run begin:map_ffram; alumacc; "
                        f"techmap -map yosys/c10lp_alu_map.v; {sy} -run map_ffram:; write_json {net}"], check=True, capture_output=True)
        return v, net
    bodies = {}
    for name, (expr, low, want) in CASES.items():
        h = 11 - low
        x = f"{{r, {low}'d0}}" if low else "r"
        bodies[name] = (f"reg [{h}:0] r = 0; wire [11:0] x = {x}; wire [11:0] s = {expr}; always @(posedge K) begin r <= A ? s[11:{low}] : {{r[{h - 1}:0], B}}; Q <= ^r ^ C; end", want)
    bodies["<"] = ("reg [9:0] r = 0; always @(posedge K) begin r <= {r[8:0], B}; Q <= ({r, 2'b00} < 12'd1236) ^ C; end", None)
    # the constant sums are read too, behind a register that Yosys can't see through (PicoRV32's next program counter)
    for k, e in (("read_p4", "x + 4"), ("read_p5", "x + 5"), ("read_m4", "x - 4")):
        bodies[k] = (f"reg [9:0] r = 0; reg [11:0] o = 0; wire [11:0] x = {{r, 2'd0}}; wire [11:0] s = {e}; always @(posedge K) begin r <= A ? s[11:2] : {{r[8:0], B}}; "
                     "o <= C ? s : {o[10:0], D}; Q <= ^o; end", 2)
    for name, (body, want) in bodies.items():
        v, net = synth(name, body)
        n = ynet.drop_idle(net, "t")
        r = S.prove_source(v, "t", net, limit=120)
        good = (n == want if want is not None else n > 0) and r[0] is True and ynet.drop_idle(net, "t") == 0
        print(f"  {name}: {n} left out, {'equal to the source' if r[0] is True else r[:2]}: {'ok' if good else 'WRONG'}")
        ok &= good
    v, net = synth("control", bodies["-4"][0])
    ynet.drop_idle(net, "t")
    j = json.load(open(net))
    c = next(c for c in j["modules"]["t"]["cells"].values() if c["type"] == "C10LP_ALU" and int(c["parameters"]["CHAIN_START"], 2))
    m = int(c["parameters"]["MASK"], 2)
    # the same element started with the other carry: sum inverted, carry-out a & b in place of a | b or the reverse
    sums = m >> 8 ^ 0xFF
    a_or_b = [m >> i & 1 for i in range(4)]
    other = [0, 0, 0, 1] if sum(a_or_b) > 1 else [0, 1, 1, 1]
    c["parameters"]["MASK"] = format(sums << 8 | sum(other[i & 3] << i for i in range(8)), "016b")
    json.dump(j, open(net, "w"))
    r = S.prove_source(v, "t", net, limit=60)
    print(f"  control, the other constant carry: {r[0]} ({r[1][:80]})")
    ok &= r[0] is not True
print("PASS" if ok else "FAIL")
sys.exit(not ok)

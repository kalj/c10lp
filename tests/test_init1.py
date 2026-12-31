#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#114: registers that start at 1 are stored inverted by the synthesis script of flow/design.py: no register starts at 1 in
the netlist, and it is proven equal to the source.  Controls: without the step such a register is refused, and a netlist
whose register starts at 0 without the inversion is shown to differ.  A register whose clear and start differ can't be made."""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow")]
import design  # noqa: E402
import snetlist as S  # noqa: E402
import ynet  # noqa: E402

ok = True
HEAD = "module t(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q); initial Q = 0; "
CASES = {
    "plain": "reg a = 1; always @(posedge K) begin a <= A ^ (a & B); Q <= a; end",
    "enable": "reg a = 1; always @(posedge K) begin if (B) a <= ~a ^ A; Q <= a; end",
    "asynchronous set": "reg a = 1; always @(posedge K or posedge C) if (C) a <= 1; else a <= A ^ (a & B); always @(posedge K) Q <= a;",
    "synchronous set": "reg a = 1; always @(posedge K) begin if (D) a <= 1; else a <= A & B; Q <= a; end",
    "one-hot": "reg [4:0] s = 1; always @(posedge K) begin if (A) s <= {s[3:0], s[4]}; Q <= s[4] ^ (s[2] & B); end",
    "a line idle at 1": "reg [7:0] sh = 8'hff; reg tx = 1; always @(posedge K) begin if (A) sh <= {B, C, D, sh[7:3]}; else sh <= {1'b1, sh[7:1]}; tx <= sh[0]; Q <= tx; end",
    "a counter from 200": "reg [7:0] n = 200; always @(posedge K) begin if (A) n <= n - 1; Q <= n == 0; end",
    "both kinds": "reg a = 1, b = 0; always @(posedge K) begin a <= b ^ A; b <= a & B; Q <= a ^ b; end",
}
sy = "synth_intel -family cyclone10lp -nodsp -nobram -top t"
with tempfile.TemporaryDirectory() as td:
    v, net = os.path.join(td, "t.v"), os.path.join(td, "t.json")

    def synth(body, step):
        open(v, "w").write(HEAD + body + " endmodule\n")
        r = subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_alu_bb.v; read_verilog {v}; {sy} -run begin:map_ffram; alumacc; techmap -map "
                            f"yosys/c10lp_alu_map.v; {sy} -run map_ffram:map_ffs; {step}{sy} -run map_ffs:; write_json {net}"], capture_output=True, text=True)
        return r.returncode
    for what, body in CASES.items():
        good = synth(body, design.ONLY_INIT0 + "; ") == 0
        try:
            ynet.read(net, "t")
            r = S.prove_source(v, "t", net)
        except SystemExit as e:
            r = (False, str(e))
        good &= r[0] is True
        done = what == "asynchronous set"                # synth_intel inverts this one itself: it has no preset
        synth(body, "")
        try:
            ynet.read(net, "t"); refused = False
        except SystemExit as e:
            refused = "starts at 1" in str(e)
        s = open(net).read()                             # the old silent error: the 1 dropped, nothing inverted
        open(net, "w").write(re.sub(r'"power_up": "high"', '"power_up": "low"', s))
        d = S.prove_source(v, "t", net)
        fine = good and (d[0] is True and not refused if done else refused and d[0] is not True)
        print(f"{'ok:  ' if fine else 'FAIL:'} {what}: {r[0]} ({str(r[1])[:70]}); without the step refused: {refused}; the 1 dropped: {d[0]} ({d[1][:60]})")
        ok &= fine
    rc = synth("reg a = 0; always @(posedge K or posedge C) if (C) a <= 1; else a <= A; always @(posedge K) Q <= a;", design.ONLY_INIT0 + "; ")
    try:
        ynet.read(net, "t"); made = rc == 0
        res = S.prove_source(v, "t", net)[:2] if made else None
    except SystemExit as e:
        made, res = False, str(e)[:100]
    print(f"a register cleared to 1 that starts at 0: {'built, ' + str(res) if made else 'refused'} {'' if made else res or ''}")
    ok &= not made or res[0] is True
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#100: ynet.buffer_output(): the LE between a carry chain and the output pin keeps the design's function (proven against the source), only
comes where a chain member drives the pin, and an inverted one is shown to differ."""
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

CASES = {                                                # name: (LEs added, output, body)
    "a counter's top bit": (1, "wire", "reg [26:0] n = 0; always @(posedge K) if (A) n <= n + 1; assign Q = n[26];"),
    "a sum, not registered": (1, "wire", "reg [19:0] n = 0, m = 0; always @(posedge K) begin n <= {n, A}; m <= {m, B}; end wire [19:0] s = n + m; assign Q = s[19];"),
    "the output register in the chain": (1, "reg", "reg [17:0] n = 0; initial Q = 0; always @(posedge K) {Q, n} <= {Q, n} + 1;"),
    "a register outside the chain": (0, "reg", "reg [17:0] n = 0; initial Q = 0; always @(posedge K) begin n <= n + 1; Q <= ^n; end"),
}
ok = True
sy = "synth_intel -family cyclone10lp -nodsp -nobram -top t"
with tempfile.TemporaryDirectory() as td:
    v, net = os.path.join(td, "t.v"), os.path.join(td, "t.json")
    for what, (want, kind, body) in CASES.items():
        open(v, "w").write(f"module t(input wire K, input wire A, input wire B, input wire C, input wire D, output {kind} Q); {body} endmodule\n")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_alu_bb.v; read_verilog {v}; {sy} -run begin:map_ffram; alumacc; techmap -map "
                        f"yosys/c10lp_alu_map.v; {sy} -run map_ffram:; write_json {net}"], check=True, capture_output=True)
        ynet.pass_carry(net, "t")
        n = ynet.buffer_output(net, "t")
        ynet.read(net, "t")
        r = S.prove_source(v, "t", net)
        good, txt = n == want and r[0] is True, ""
        if n:
            d = json.load(open(net))
            d["modules"]["t"]["cells"]["Q_0$pass"]["parameters"]["lut_mask"] = format(0x00FF, "016b")
            json.dump(d, open(net, "w"))
            w = S.prove_source(v, "t", net)
            good &= w[0] is False
            txt = f"; inverted: {w[0]}"
        print(f"{'ok:  ' if good else 'FAIL:'} {what}: {n} LE(s), {r[0]} ({str(r[1])[:60]}){txt}")
        ok &= good
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

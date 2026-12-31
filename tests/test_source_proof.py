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
import snetlist as S  # noqa: E402

SRC = {
    "enable, clears, a register starting at 1": (None, "reg [3:0] n = 0; reg s = 1; always @(posedge K or posedge D) if (D) n <= 0; else if (B) n <= n + 1; "
                                                "always @(posedge K) begin s <= (s & A) ^ n[2]; Q <= C ? 1'b0 : s ^ n[3]; end"),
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
        open(v, "w").write(f"module t(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q); initial Q = 0; {body} endmodule\n")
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
        for w, x in wrong.items():
            json.dump(x, open(bad, "w"))
            r = S.prove_source(v, "t", bad, limit=10)[0]
            missed += [w] if r else []
            open_ += [w] if r is None else []
        check(f"{what}: {len(wrong)} planted synthesis errors, none proven, {len(wrong) - len(open_)} shown different", not missed and
              len(wrong) > 5 and len(open_) <= len(wrong) // 10, (missed, open_))
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

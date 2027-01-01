#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Source against synthesised netlist with several memory blocks (#106, in development; flow/srcrom.py): two RAMs and a ROM, each reading the one before.
The correct netlist is proven; two memories' contents exchanged, a memory reading the wrong one, and one wrong bit in each are refused."""
import copy
import json
import os
import random
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, "flow"), os.path.join(HERE, "lib")]
os.chdir(HERE)
import snetlist as S  # noqa: E402

ok, rnd = True, random.Random(1068)
SY = "synth_intel -family cyclone10lp -nodsp -nobram -top t"     # as in flow/design.py


def check(what, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + what, "" if cond else detail, flush=True)


with tempfile.TemporaryDirectory() as td:
    for alike in (False, True):
        v, net, bad = (os.path.join(td, x) for x in ("t.v", "t.json", "bad.json"))
        for k in "mnr":
            open(f"{td}/{k}.hex", "w").write("\n".join(f"{rnd.randrange(512):x}" for _ in range(512)) + "\n")
        open(v, "w").write(f"""module t(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q); initial Q = 0;
  reg [8:0] m [0:511], n [0:511], r [0:511]; reg [8:0] s = 1, p = 0, q = 0, t = 0; reg w = 0, x = 0;
  initial $readmemh("{td}/m.hex", m); initial $readmemh("{td}/{'m' if alike else 'n'}.hex", n); initial $readmemh("{td}/r.hex", r);
  always @(posedge K) begin s <= {{s[7:0], s[8] ^ s[4] ^ A}}; w <= B; x <= C; if (w) m[s] <= {{s[3:0], s[8:4]}}; p <= m[{{s[0], s[8:1]}}];
    if (x) n[{{s[1:0], s[8:2]}}] <= p; q <= n[s]; t <= r[q]; Q <= ^t ^ p[3] ^ q[5] ^ D; end
endmodule
""")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_m9kram_bb.v; read_verilog -lib yosys/c10lp_m9k_bb.v; read_verilog {v}; hierarchy -top t; proc; opt; "
                        f"memory -nomap; memory_libmap -logic-cost-rom 0 -lib yosys/c10lp_m9kram.txt; memory_libmap -lib yosys/c10lp_m9k.txt; opt; read_verilog -lib yosys/c10lp_alu_bb.v; "
                        f"{SY} -run begin:map_ffram; alumacc; techmap -map yosys/c10lp_alu_map.v; {SY} -run map_ffram:; write_json {net}"], check=True, capture_output=True)
        d = json.load(open(net))
        kinds = {n: c["type"] for n, c in d["modules"]["t"]["cells"].items() if "M9K" in c["type"]}
        m, n, r = (next((c for c in kinds if c.startswith(k + ".")), None) for k in "mnr")
        what = "equal contents" if alike else "different contents"
        check(f"{what}: two RAMs and a ROM", sorted(kinds.values()) == ["C10LP_M9K_RAM", "C10LP_M9K_RAM", "C10LP_M9K_ROM"] and m and n and r, kinds)
        t0 = time.time()
        good, how, _p = S.prove_source(v, "t", net)
        check(f"{what}: proven ({how[:90]}; {time.time() - t0:.1f} s)", good is True, f"{good} {how}")
        wrong = {}

        def cells(name):
            wrong[name] = copy.deepcopy(d)
            return wrong[name]["modules"]["t"]["cells"]
        if not alike:
            c = cells("the two RAMs' contents exchanged")
            c[m]["parameters"], c[n]["parameters"] = c[n]["parameters"], c[m]["parameters"]
            for who, name in ((m, "the first RAM"), (n, "the second RAM"), (r, "the ROM")):
                par = cells(f"one wrong bit in {name}")[who]["parameters"]
                i, s = rnd.randrange(4608), par["INIT"].rjust(4608, "0")
                par["INIT"] = s[:i] + ("0" if s[i] == "1" else "1") + s[i + 1:]
        c = cells("the ROM reads the first RAM")
        c[r]["connections"]["PORT_R_ADDR"] = c[m]["connections"]["PORT_R_RD_DATA"]
        c = cells("the second RAM is written when the first is")
        c[n]["connections"]["PORT_W_WR_EN"] = c[m]["connections"]["PORT_W_WR_EN"]
        for name, x in wrong.items():
            json.dump(x, open(bad, "w"))
            t0 = time.time()
            good, how, _p = S.prove_source(v, "t", bad)
            check(f"{what}: {name}: not proven ({how[:70]}; {time.time() - t0:.1f} s)", good is not True)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

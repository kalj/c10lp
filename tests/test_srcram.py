#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Source against synthesised netlist for designs with a RAM block (#106, in development; flow/srcrom.py): correct netlists are proven, and a wrong
starting bit, a swapped, tied or exchanged input, an inverted write enable or a write in the wrong cycle is refused.
A refusal takes up to a minute, so only the first case gets every fault, the others two each; --all: every fault in every case (about 35 minutes)."""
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

REGS = ("reg [8:0] wa = 0, ra = 0, d = 0, q = 0; reg we = 0; always @(posedge K) begin wa <= wa + {8'd0, A}; ra <= ra + 9'd1; "
        "d <= {d[7:0], B ^ d[8] ^ d[4]}; we <= C; Q <= ^q; end ")
CASES = {
    "old data": REGS + "always @(posedge K) begin if (we) m[wa] <= d; q <= m[ra]; end",
    "new data (a bypass around the block)": REGS + "always @(posedge K) begin if (we) m[wa] <= d; q <= we && wa == ra ? d : m[ra]; end",
    "read enable": REGS + "always @(posedge K) begin if (we) m[wa] <= d; if (D) q <= m[ra]; end",
    "the read data written back": REGS + "always @(posedge K) begin if (we) m[wa] <= q ^ d; q <= m[ra]; end",
    "2 bits wide": REGS.replace("d[8] ^ d[4]", "d[8] ^ d[4] ^ q[1]").replace("^q;", "^q[1:0];") + "reg [1:0] n [0:511]; initial $readmemh(\"HEX\", n); "
    "always @(posedge K) begin if (we) n[wa] <= d[1:0]; q <= {7'd0, n[ra]}; end",
    "32 words": REGS + "reg [8:0] n [0:31]; initial $readmemh(\"HEX\", n); always @(posedge K) begin if (we) n[wa[4:0]] <= d; q <= n[ra[4:0]]; end",
}
SY = "synth_intel -family cyclone10lp -nodsp -nobram -top t"     # as in flow/design.py
ok = True


def check(what, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + what, "" if cond else detail, flush=True)


with tempfile.TemporaryDirectory() as td:
    v, net, bad, hx = (os.path.join(td, x) for x in ("t.v", "t.json", "bad.json", "t.hex"))
    for what, body in CASES.items():
        rnd = random.Random(what)
        open(hx, "w").write("\n".join(f"{rnd.randrange(4 if 'wide' in what else 512):x}" for _ in range(32 if "words" in what else 512)) + "\n")
        open(v, "w").write("module t(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q); initial Q = 0; "
                           f"{'' if 'HEX' in body else f'reg [8:0] m [0:511]; initial $readmemh({chr(34)}{hx}{chr(34)}, m);'} {body.replace('HEX', hx)} endmodule\n")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_m9kram_bb.v; read_verilog {v}; hierarchy -top t; proc; opt; memory -nomap; "
                        f"memory_libmap -lib yosys/c10lp_m9kram.txt; opt; read_verilog -lib yosys/c10lp_alu_bb.v; {SY} -run begin:map_ffram; alumacc; "
                        f"techmap -map yosys/c10lp_alu_map.v; {SY} -run map_ffram:; write_json {net}"], check=True, capture_output=True)
        d = json.load(open(net))
        cells = d["modules"]["t"]["cells"]
        ram = [n for n, c in cells.items() if c["type"] == "C10LP_M9K_RAM"]
        check(f"{what}: one block", len(ram) == 1, ram)
        t0 = time.time()
        good, how, _p = S.prove_source(v, "t", net)
        check(f"{what}: proven ({how[:75]}; {time.time() - t0:.1f} s)", good is True, f"{good} {how}")
        wrong = {}

        def changed(name):
            wrong[name] = copy.deepcopy(d)
            return wrong[name]["modules"]["t"]["cells"][ram[0]]
        for i in (4607, 0, rnd.randrange(4608)):
            par = changed(f"starting bit {i} wrong")["parameters"]
            s = par["INIT"].rjust(4608, "0")
            par["INIT"] = s[:i] + ("0" if s[i] == "1" else "1") + s[i + 1:]
        for port in ("PORT_R_ADDR", "PORT_W_ADDR", "PORT_W_WR_DATA"):
            c = changed(f"{port}: inputs 0 and 8 swapped")["connections"][port]
            c[0], c[8] = c[8], c[0]
        c = changed("read and write address exchanged")["connections"]
        c["PORT_R_ADDR"], c["PORT_W_ADDR"] = c["PORT_W_ADDR"], c["PORT_R_ADDR"]
        for k in "01":
            changed(f"write enable at {k}")["connections"]["PORT_W_WR_EN"] = [k]
        changed("a data input at 0")["connections"]["PORT_W_WR_DATA"][5] = "0"
        we = cells[ram[0]]["connections"]["PORT_W_WR_EN"]
        for name, kind, ports in (("write enable inverted", "$_NOT_", {"A": we}),
                                  ("write a cycle late", "$_DFF_P_", {"D": we, "C": cells[ram[0]]["connections"]["CLK_C"]})):
            out = "Y" if "A" in ports else "Q"
            changed(name)["connections"]["PORT_W_WR_EN"] = [10 ** 6]
            wrong[name]["modules"]["t"]["cells"]["fault"] = {"hide_name": 0, "type": kind, "parameters": {}, "attributes": {}, "connections": {**ports, out: [10 ** 6]},
                                                             "port_directions": {**{p: "input" for p in ports}, out: "output"}}
        for port, to in (("PORT_R_ADDR", "1"), ("PORT_W_ADDR", "1"), ("PORT_R_ADDR", we[0])) if what == "32 words" else ():
            changed(f"{port}: spare bit 5 at {'1' if to == '1' else 'a signal'}")["connections"][port][5] = to
        if what != "old data" and "--all" not in sys.argv:
            wrong = {w: wrong[w] for w in ("starting bit 4607 wrong", "write a cycle late", *(w for w in wrong if "spare" in w))}
        for w, x in wrong.items():
            json.dump(x, open(bad, "w"))
            t0 = time.time()
            r = S.prove_source(v, "t", bad, limit=20)
            check(f"{what}, {w}: refused ({r[0]}, {getattr(r[1], 'kind', '?')}, {time.time() - t0:.1f} s)", r[0] is not True and S.source_refused(r[0], r[1]), r[1])
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

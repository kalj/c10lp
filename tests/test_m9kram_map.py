#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106, RAM: memories in Verilog mapped to the block C10LP_M9K_RAM (yosys/c10lp_m9kram.txt) behave as their source, in a simulation (Icarus Verilog)
where every second read hits the word being written.  Controls: a block that returns the new data then, or loses its contents, is found."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
HEAD = "module {m}(input K, input we, input en, input [8:0] wa, input [8:0] ra, input [8:0] d, output reg [8:0] q); initial q = 0; "
CASES = {  # body, blocks
    "old data": ("reg [8:0] mem [0:511]; integer i; initial for (i = 0; i < 512; i = i + 1) mem[i] = 0; always @(posedge K) begin if (we) mem[wa] <= d; q <= mem[ra]; end", 1),
    "with contents": ("reg [8:0] mem [0:511]; integer i; initial for (i = 0; i < 512; i = i + 1) mem[i] = i * 7 + 3; always @(posedge K) begin if (we) mem[wa] <= d; q <= mem[ra]; end", 1),
    "read enable": ("reg [8:0] mem [0:511]; integer i; initial for (i = 0; i < 512; i = i + 1) mem[i] = i; always @(posedge K) begin if (we) mem[wa] <= d; if (en) q <= mem[ra]; end", 1),
    "one address": ("reg [8:0] mem [0:511]; integer i; initial for (i = 0; i < 512; i = i + 1) mem[i] = i; always @(posedge K) begin if (we) mem[ra] <= d; q <= mem[ra]; end", 1),
    "32 words of 8": ("reg [7:0] mem [0:31]; integer i; initial for (i = 0; i < 32; i = i + 1) mem[i] = i; always @(posedge K) begin if (we) mem[wa[4:0]] <= d; q <= mem[ra[4:0]]; end", 1),
    "two write enables": ("reg [8:0] mem [0:511]; integer i; initial for (i = 0; i < 512; i = i + 1) mem[i] = i; always @(posedge K) begin if (we) mem[wa][3:0] <= d; "
                          "if (en) mem[wa][8:4] <= d[8:4]; q <= mem[ra]; end", 2),
}
TB = """module tb; reg K = 0; always #5 K = ~K; reg we = 0, en = 0; reg [8:0] wa = 0, ra = 0, d = 0; wire [8:0] q1, q2; integer n, bad = 0, same = 0;
gold a(K, we, en, wa, ra, d, q1); gate b(K, we, en, wa, ra, d, q2);
initial begin for (n = 0; n < 20000; n = n + 1) begin @(negedge K); if (q1 !== q2) bad = bad + 1; if (we && wa == ra) same = same + 1;
we = $random; en = $random; wa = $random & (n < 10000 ? 9'h1ff : 9'h107); d = $random; ra = n & 1 ? wa : $random; end $display("%0d %0d", bad, same); $finish(0); end endmodule
"""
ok = True


def check(what, good, info=""):
    global ok
    ok &= bool(good)
    print(f"{'ok:  ' if good else 'FAIL:'} {what}{'' if good else f' ({info})'}")


def run(body: str, model: str) -> tuple:
    """(blocks used, cycles that differ, reads of the word being written)"""
    with tempfile.TemporaryDirectory() as td:
        v, g, tb, x = (os.path.join(td, n) for n in ("gold.v", "gate.v", "tb.v", "sim"))
        open(v, "w").write(HEAD.format(m="gold") + body + " endmodule\n")
        open(g + ".in", "w").write(HEAD.format(m="gate") + body + " endmodule\n")
        open(tb, "w").write(model + TB)
        p = subprocess.run(["yosys", "-p", f"read_verilog -lib yosys/c10lp_m9kram_bb.v; read_verilog -sv {g}.in; hierarchy -top gate; proc; opt; memory -nomap; "
                            f"memory_libmap -lib yosys/c10lp_m9kram.txt; techmap; opt; tee -o {td}/n select -count t:C10LP_M9K_RAM; write_verilog -noattr {g}"],
                           capture_output=True, text=True)
        if p.returncode:
            return p.stderr[-300:], None, None
        subprocess.run(["iverilog", "-g2012", "-o", x, tb, v, g], check=True)
        bad, same = subprocess.run([x], capture_output=True, text=True, check=True).stdout.split()
        return int(open(f"{td}/n").read().split()[0]), int(bad), int(same)


MODEL = open("yosys/c10lp_m9kram_sim.v").read()
for name, (body, blocks) in CASES.items():
    r = run(body, MODEL)
    check(f"{name}: {r[0]} block(s), {r[1]} cycles differ, {r[2]} reads of a word being written", r[0] == blocks and r[1] == 0 and r[2] > 2000, r)
new = MODEL.replace("PORT_R_RD_DATA <= mem[PORT_R_ADDR];", "PORT_R_RD_DATA <= PORT_W_WR_EN && PORT_W_ADDR == PORT_R_ADDR ? PORT_W_WR_DATA : mem[PORT_R_ADDR];")
lost = MODEL.replace("mem[i] = INIT[9 * i +: 9]", "mem[i] = 0")
check("control: the models were changed", MODEL not in (new, lost) and new != lost)
check("control: a block that returns the new data is found", (r := run(CASES["old data"][0], new))[1], r)
check("control: a block without its contents is found", (r := run(CASES["with contents"][0], lost))[1], r)
for name, body in (("an asynchronous read", "reg [8:0] mem [0:511]; always @(posedge K) if (we) mem[wa] <= d; always @* q = mem[ra];"),
                   ("the falling edge for the write", "reg [8:0] mem [0:511]; always @(negedge K) if (we) mem[wa] <= d; always @(posedge K) q <= mem[ra];")):
    r = run(body, MODEL)
    check(f"{name}: no block", r[0] == 0, r)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

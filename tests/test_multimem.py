#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106: several memory blocks in a design, in the proof of the bitstream's netlist: which block belongs to which memory is found by contents, and with
equal contents by trying.  Two RAMs and a ROM, each reading the one before; faults in one of them, and connections between them changed, are refused."""
import copy
import json
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.environ.update(C10LP_GOALD="1", C10LP_ENTRY106="1", C10LP_RAM106="1")
import m9kproof as P  # noqa: E402
import ypnr  # noqa: E402

ok, rnd = True, random.Random(1067)


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + name + ("" if cond else f"  {info}"))


# Quartus's names of several blocks (a build with seven, 1 Jan)
names = {ypnr.ram_name(9): "u|altsyncram_i5d1", ypnr.ram_name(9, 512, 1): "u1|altsyncram_37d1", ypnr.ram_name(9, 32, 2): "u2|altsyncram_m3d1",
         ypnr.ram_name(5, 512, 3): "u3|altsyncram_t6d1", ypnr.ram_name(8, 64, 4): "u4|altsyncram_24d1", ypnr.rom_name(5): "u5|altsyncram_ast",
         ypnr.rom_name(6): "u6|altsyncram_bst"}
check("names of the blocks' outputs as in Quartus's build", all(f"altsyncram:{w}:auto_generated|q_" in n for n, w in names.items()), names)

INIT = {k: f"4608'h{rnd.getrandbits(4608):x}" for k in "abr"}


def module(a="a", b="b", r="r", wa="sh[8:0]", d2="q1", ra="q2"):
    return f"""module top(input K, input A, output Q);
  reg [17:0] sh = 1; always @(posedge K) sh <= {{sh[16:0], A ^ sh[17]}};
  wire [8:0] q1, q2, q3;
  C10LP_M9K_RAM #(.INIT({INIT[a]})) m1 (.CLK_C(K), .PORT_R_CLK(K), .PORT_W_CLK(K), .PORT_R_ADDR(sh[17:9]), .PORT_R_RD_DATA(q1), .PORT_W_ADDR({wa}), .PORT_W_WR_EN(sh[3]), .PORT_W_WR_DATA(sh[12:4]));
  C10LP_M9K_RAM #(.INIT({INIT[b]})) m2 (.CLK_C(K), .PORT_R_CLK(K), .PORT_W_CLK(K), .PORT_R_ADDR(sh[10:2]), .PORT_R_RD_DATA(q2), .PORT_W_ADDR(sh[9:1]), .PORT_W_WR_EN(sh[5]), .PORT_W_WR_DATA({d2}));
  C10LP_M9K_ROM #(.INIT({INIT[r]})) m3 (.PORT_R_CLK(K), .PORT_R_ADDR({ra}), .PORT_R_RD_DATA(q3));
  reg o = 0; always @(posedge K) o <= ^q3 ^ q1[0] ^ q2[1];
  assign Q = o;
endmodule
"""


def netlist(src):
    with tempfile.TemporaryDirectory() as td:
        open(f"{td}/t.v", "w").write(src)
        y = os.path.join(HERE, "yosys")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib {y}/c10lp_m9kram_bb.v; read_verilog -lib {y}/c10lp_m9k_bb.v; read_verilog {td}/t.v; "
                        f"synth -top top; write_json {td}/t.json"], check=True)
        return json.load(open(f"{td}/t.json"))["modules"]["top"]


def renamed(mod):
    """the blocks under other names and in another order, as the decoder gives them (by position)"""
    mod = copy.deepcopy(mod)
    mems = [n for n, c in mod["cells"].items() if c["type"] in (P.RAM, P.ROM)]
    for i, n in enumerate(reversed(sorted(mems))):
        mod["cells"][f"X13_Y{9 + i}"] = mod["cells"].pop(n)
    return mod


gold, same = netlist(module()), netlist(module(b="a"))
good, how = P.prove(gold, renamed(gold))
check(f"two RAMs and a ROM proven ({how})", good, how)
good, how = P.prove(same, renamed(same))
check(f"two RAMs with the same contents proven ({how})", good, how)
for what, ref, bad in (("the contents of the two RAMs exchanged", gold, module(a="b", b="a")), ("the second RAM's contents those of the first", gold, module(b="a")),
                       ("the ROM's contents in a RAM", gold, module(b="r", r="b")), ("the first RAM's write address rotated", gold, module(wa="{sh[7:0], sh[8]}")),
                       ("the second RAM's data from a wrong place", gold, module(d2="{q1[0], q1[8:1]}")), ("the ROM reads the other RAM", gold, module(ra="q1")),
                       ("same contents, the ROM reads the other RAM", same, module(b="a", ra="q1")), ("same contents, one write address rotated", same, module(b="a", wa="{sh[7:0], sh[8]}"))):
    good, how = P.prove(ref, renamed(netlist(bad)))
    check(f"{what}: refused ({how[:60]})", not good)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

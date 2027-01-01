#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""flow/m9kproof.py with a RAM (#106): a design with a memory it writes and reads (bit 8 never read) against itself after a different
synthesis: proven.  Every single change to the RAM's side is refused: a starting bit (read or not), each kind of input pin swapped,
inverted or tied, each clock, the data pins, the write data that nothing reads, a ROM in the RAM's place.  No Quartus."""
import copy
import json
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, "flow"), os.path.join(HERE, "lib")]
import m9kproof as P  # noqa: E402

SRC = """module d(input K, input A, input B, output Q);
  reg [8:0] wa = 0, ra = 0, sh = 0; reg we = 0; reg [8:0] m [0:511]; reg [8:0] q;
  initial $readmemh("r.hex", m);
  always @(posedge K) begin
    wa <= wa + {8'd0, A}; ra <= ra + 9'd1 + {7'd0, sh[1:0]}; sh <= {sh[7:0], A ^ sh[8]}; we <= A & B;
    if (we) m[wa] <= sh ^ {q[7:0], B};
    q <= m[ra];
  end
  reg r = 0; always @(posedge K) r <= ^q[7:0];
  assign Q = r;
endmodule
"""
ok = True


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + name + ("" if cond else f"  {info}"))


def synth(extra):
    y = os.path.join(HERE, "yosys")
    with tempfile.TemporaryDirectory() as td:
        rnd = random.Random(1062)
        open(f"{td}/r.hex", "w").write("\n".join(format(rnd.randrange(512), "x") for _ in range(512)))
        open(f"{td}/d.v", "w").write(SRC)
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib {y}/c10lp_m9kram_bb.v; read_verilog d.v; hierarchy -top d; proc; opt; memory -nomap; "
                        f"memory_libmap -lib {y}/c10lp_m9kram.txt; synth -flatten -top d; {extra}; write_json n.json"], cwd=td, check=True)
        return json.load(open(f"{td}/n.json"))["modules"]["d"]


gold, gate = synth("opt"), synth("abc -g AND,OR,MUX; opt_clean; rename -hide c:*")
(name,), (gname,) = [n for n, c in gate["cells"].items() if c["type"] == P.RAM], [n for n, c in gold["cells"].items() if c["type"] == P.RAM]
kinds = [sorted(c["type"] for c in m["cells"].values()) for m in (gold, gate)]
check("one RAM on both sides, the gates differ", kinds[0] != kinds[1])
good, how = P.prove(gold, gate)
check(f"the same design synthesized differently: proven ({how})", good, how)


def refused(what, change):
    m = copy.deepcopy(gate)
    change(m["cells"][name], m)
    try:
        r, why = P.prove(gold, m)
    except ValueError as e:                              # refused before the proof
        r, why = False, str(e)
    check(f"refused: {what} ({why[:70]})", not r)


def swap(pin, a, b):
    def f(c, _m):
        v = c["connections"][pin]
        v[a], v[b] = v[b], v[a]
    return f


def flip(word, bit):
    def f(c, _m):
        v = list(c["parameters"]["INIT"].rjust(4608, "0"))
        i = 4607 - (9 * word + bit)
        v[i] = "0" if v[i] == "1" else "1"
        c["parameters"]["INIT"] = "".join(v)
    return f


def tie(pin, k, v):
    return lambda c, _m: c["connections"][pin].__setitem__(k, v)


def rom(c, _m):
    c["type"] = P.ROM
    c["connections"] = {p: c["connections"][p] for p in P.PINS}


def invert(pin, k):
    def f(c, m):
        new = 1 + max(b for x in m["cells"].values() for v in x["connections"].values() for b in v if isinstance(b, int))
        m["cells"]["inv"] = {"hide_name": 0, "type": "$_NOT_", "parameters": {}, "attributes": {}, "port_directions": {"A": "input", "Y": "output"},
                             "connections": {"A": [c["connections"][pin][k]], "Y": [new]}}
        c["connections"][pin][k] = new
    return f


refused("a starting bit that is read", flip(300, 3))
refused("a starting bit that nothing reads", flip(300, 8))
refused("two write address pins swapped", swap("PORT_W_ADDR", 2, 7))
refused("two read address pins swapped", swap("PORT_R_ADDR", 0, 8))
refused("two write data pins swapped", swap("PORT_W_WR_DATA", 1, 6))
refused("write data nothing reads, inverted", invert("PORT_W_WR_DATA", 8))
refused("write data nothing reads, tied to 1", tie("PORT_W_WR_DATA", 8, "1"))
refused("write enable inverted", invert("PORT_W_WR_EN", 0))
refused("write enable tied to 1", tie("PORT_W_WR_EN", 0, "1"))
refused("write enable tied to 0", tie("PORT_W_WR_EN", 0, "0"))
refused("the ports' addresses exchanged", lambda c, _m: c["connections"].update(PORT_R_ADDR=c["connections"]["PORT_W_ADDR"], PORT_W_ADDR=c["connections"]["PORT_R_ADDR"]))
for clk in ("CLK_C", "PORT_R_CLK", "PORT_W_CLK"):
    refused(f"{clk} tied to 0", tie(clk, 0, "0"))
refused("two data pins of the read port swapped", lambda c, m: swap("PORT_R_RD_DATA", 2, 8)(c, m))
refused("two data pins tied together", lambda c, _m: c["connections"]["PORT_R_RD_DATA"].__setitem__(8, c["connections"]["PORT_R_RD_DATA"][2]))
refused("a ROM with the same contents instead", rom)
refused("a pin missing", lambda c, _m: c["connections"].pop("PORT_W_WR_EN"))
# a RAM of 8 bits: bit 8 has no data input in the synthesised netlist (gold), and the bitstream's side leaves it undefined
both = [copy.deepcopy(gold), copy.deepcopy(gate)]
for m, n, v in ((both[0], gname, "x"), (both[1], name, "x")):
    m["cells"][n]["connections"]["PORT_W_WR_DATA"][8] = v
good, how = P.prove(*both)
check(f"8 bits wide: proven ({how})", good, how)
m = copy.deepcopy(both[1])
flip(300, 8)(m["cells"][name], m)
check("8 bits wide: contents in the column nothing reads don't matter", P.prove(both[0], m)[0])
gate = both[1]
gold_9, gold = gold, both[0]
for what, change in (("8 bits wide: a starting bit that is read", flip(300, 7)), ("8 bits wide: a used data pin undefined", tie("PORT_W_WR_DATA", 7, "x")),
                     ("8 bits wide: two used data pins swapped", swap("PORT_W_WR_DATA", 0, 7)), ("8 bits wide: a used data pin on the unused one's place", swap("PORT_W_WR_DATA", 7, 8))):
    refused(what, change)


def read8(m, n):
    """the output register reads bit 8 in place of bit 0"""
    q = m["cells"][n]["connections"]["PORT_R_RD_DATA"]
    q[0], q[8] = q[8], q[0]


refused("8 bits wide: the undefined bit is read", lambda c, m: read8(m, name))
gold = gold_9
refused("an undefined data pin where the netlist has a signal", lambda c, _m: None)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

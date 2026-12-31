#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""flow/m9kproof.py (#106): a design with two ROMs (one behind a counter, one addressed by the first one's data and the
counter) against itself after a different synthesis: proven.  Mutations, each a proof that ran and failed: a contents
bit, two address pins swapped, an address pin tied to 1, the clock tied to 0, two data pins swapped, the two ROMs'
data exchanged, a gate changed.  Two ROMs with the same contents: the right pairing is found.  No Quartus."""
import copy
import json
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, "flow"), os.path.join(HERE, "lib")]
import m9kproof as P

SRC = """module d(input K, input A, output Q);
  reg [8:0] a = 0; always @(posedge K) if (A) a <= a + 9'd1;
  reg [8:0] m0 [0:511]; reg [8:0] m1 [0:511]; reg [8:0] q0, q1;
  initial begin $readmemh("r0.hex", m0); $readmemh("r1.hex", m1); end
  always @(posedge K) q0 <= m0[a];
  always @(posedge K) q1 <= m1[{q0[4:0], a[3:0]}];
  reg r = 0; always @(posedge K) r <= ^q1 ^ (q0[8] & a[2]);
  assign Q = r;
endmodule
"""
ok = True


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + name + ("" if cond else f"  {info}"))


def synth(td, extra):
    y = os.path.join(HERE, "yosys")
    subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib {y}/c10lp_m9k_bb.v; read_verilog d.v; hierarchy -top d; proc; opt; "
                    f"memory -nomap; memory_libmap -lib {y}/c10lp_m9k.txt; synth -flatten -top d; {extra}; write_json n.json"],
                   cwd=td, check=True)
    return json.load(open(os.path.join(td, "n.json")))["modules"]["d"]


def pair(same):
    rnd = random.Random(106)
    with tempfile.TemporaryDirectory() as td:
        r0 = [rnd.randrange(512) for _ in range(512)]
        r1 = r0 if same else [rnd.randrange(512) for _ in range(512)]
        for n, r in (("r0", r0), ("r1", r1)):
            open(f"{td}/{n}.hex", "w").write("\n".join(format(v, "x") for v in r))
        open(f"{td}/d.v", "w").write(SRC)
        return synth(td, "opt"), synth(td, "abc -g AND,OR,MUX; opt_clean; rename -hide c:*")


gold, gate = pair(False)
names = sorted(P.roms(gate))
check("the design has two ROMs on both sides, the gates differ", len(names) == 2 == len(P.roms(gold)) and
      sorted(c["type"] for c in gold["cells"].values()) != sorted(c["type"] for c in gate["cells"].values()))
r = P.prove(gold, gate)
check(f"the same design is proven ({r[1]})", r[0], r)


def mutant(what):
    g = copy.deepcopy(gate)
    c = g["cells"][names[0]]
    ad, da = c["connections"]["PORT_R_ADDR"], c["connections"]["PORT_R_RD_DATA"]
    if what == "contents bit":
        v = c["parameters"]["INIT"]
        c["parameters"]["INIT"] = v[:700] + ("0" if v[700] == "1" else "1") + v[701:]
    elif what == "two address pins swapped":
        ad[0], ad[1] = ad[1], ad[0]
    elif what == "address pin tied to 1":
        ad[8] = "1"
    elif what == "clock tied to 0":
        c["connections"]["PORT_R_CLK"] = ["0"]
    elif what == "two data pins swapped":
        da[0], da[8] = da[8], da[0]
    elif what == "the two ROMs' data exchanged":
        o = g["cells"][names[1]]["connections"]
        c["connections"]["PORT_R_RD_DATA"], o["PORT_R_RD_DATA"] = o["PORT_R_RD_DATA"], da
    else:
        k = next(n for n, c in g["cells"].items() if c["type"] == "$_AND_")
        g["cells"][k]["type"] = "$_OR_"
    return g


for what in ("contents bit", "two address pins swapped", "address pin tied to 1", "clock tied to 0", "two data pins swapped",
             "the two ROMs' data exchanged", "a gate changed"):
    r = P.prove(gold, mutant(what))                      # raises if the proof did not run
    check(f"{what}: not proven ({r[1]})", not r[0], r)
r = P.prove(*pair(True))
check(f"two ROMs with the same contents: proven ({r[1]})", r[0], r)
# data bits nothing reads: in the first ROM (q0) bits 5, 6, 7 have no reader
rd = {n: P.roms(gate)[n][0] for n in names}
q0 = next(n for n in names if rd[n] == (0, 1, 2, 3, 4, 8))
check("the data bits read are found (six of one ROM, all nine of the other)", sorted(map(len, rd.values())) == [6, 9], rd)


def flipped(word, bit):
    g = copy.deepcopy(gate)
    v, i = P._init(g["cells"][q0]), 4607 - (9 * word + bit)
    g["cells"][q0]["parameters"]["INIT"] = v[:i] + ("0" if v[i] == "1" else "1") + v[i + 1:]
    return g


r = [P.prove(gold, flipped(w, k)) for w, k in ((0, 5), (511, 7))]
check("a contents bit in a column nobody reads doesn't matter", all(x[0] for x in r), r)
r = [P.prove(gold, flipped(w, k)) for w, k in ((0, 4), (511, 8), (0, 0))]
check("... one in the column next to it does", not any(x[0] for x in r), r)
g = copy.deepcopy(gate)
g["cells"]["reader"] = {"hide_name": 0, "type": "$_NOT_", "parameters": {}, "attributes": {}, "port_directions": {"A": "input", "Y": "output"},
                        "connections": {"A": [g["cells"][q0]["connections"]["PORT_R_RD_DATA"][6]], "Y": [999999]}}
check("one side reads a bit more: not proven", not P.prove(gold, g)[0])

# constant address pins (a ROM of fewer words): the bitstream's side has them at 1, with word w at w | those bits
def tied(const, move, wrong=None):
    """prove(): gold with the pins of ROM q0 in const ({pin: "0" or "1"}) tied; gate with them at 1 and the words moved by move(w)."""
    a, b = copy.deepcopy(gold), copy.deepcopy(gate)
    words = [int(P._init(gate["cells"][q0])[4608 - 9 * (w + 1):4608 - 9 * w], 2) for w in range(512)]
    other = next(n for n in a["cells"] if a["cells"][n]["type"] == P.ROM and P._init(a["cells"][n]) == P._init(gate["cells"][q0]))
    new = [0] * 512
    for w in range(512):
        if all(str(w >> k & 1) == v for k, v in const.items()):
            new[move(w)] = words[w]
    if wrong is not None:
        new[wrong] ^= 1
    b["cells"][q0]["parameters"]["INIT"] = "".join(format(w, "09b") for w in reversed(new))
    for k, v in const.items():
        a["cells"][other]["connections"]["PORT_R_ADDR"][k] = v
        b["cells"][q0]["connections"]["PORT_R_ADDR"][k] = "1"
    return P.prove(a, b)


hi = 0b111110000
r = [tied({k: "0" for k in range(4, 9)}, lambda w: w | hi), tied({8: "1"}, lambda w: w), tied({0: "0", 3: "1", 8: "0"}, lambda w: w | 0b100001001)]
check("16 words with five pins at 0, 256 with one at 1, 64 with three mixed: proven", all(x[0] for x in r), r)
r = [tied({k: "0" for k in range(4, 9)}, lambda w: w), tied({8: "1"}, lambda w: w & 255), tied({k: "0" for k in range(4, 9)}, lambda w: w | hi, hi | 5)]
check("... with the words left at w, the other half's place, or one bit changed: not proven", not any(x[0] for x in r), r)
r = tied({k: "0" for k in range(4, 9)}, lambda w: w | hi, 5)
check("... a bit changed in a word no address reaches doesn't matter", r[0], r)
x = copy.deepcopy(gate)
x["cells"][q0]["connections"]["PORT_R_ADDR"][8] = "x"
try:
    P.prove(gold, x)
    check("an undefined address pin is refused", False)
except ValueError:
    check("an undefined address pin is refused", True)
bad = copy.deepcopy(gate)
del bad["cells"][names[0]]["connections"]["PORT_R_CLK"]
try:
    P.prove(gold, bad)
    check("a ROM without its clock pin is refused", False)
except ValueError:
    check("a ROM without its clock pin is refused", True)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

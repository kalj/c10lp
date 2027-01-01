#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""ynet.pack_unread() (#96): a RAM's unread data bits are taken out and the others move down, contents and write data with them.  The source proof
accepts the result; it refuses the same move with the contents, or the write data, left where they were."""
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
import ynet  # noqa: E402

ok = True
SY = "synth_intel -family cyclone10lp -nodsp -nobram -top t"     # as in flow/design.py
SRC = """module t(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q); initial Q = 0;
  reg [8:0] m [0:511]; reg [8:0] s = 0, p = 0, wa = 0, ra = 0; reg we = 0;
  integer i; initial for (i = 0; i < 512; i = i + 1) m[i] = (i * 73) ^ (i >> 3);
  always @(posedge K) begin s <= {s[7:0], s[8] ^ s[4] ^ A}; wa <= {wa[7:0], B}; ra <= {ra[7:0], C ^ ra[8]}; we <= D;
    if (we) m[wa] <= s; p <= m[ra]; Q <= p[0] ^ (p[2] & p[3]) ^ (p[6] | p[8]); end
endmodule
"""


def check(what, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + what, "" if cond else detail, flush=True)


with tempfile.TemporaryDirectory() as td:
    v, net = os.path.join(td, "t.v"), os.path.join(td, "t.json")
    open(v, "w").write(SRC)
    subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_m9kram_bb.v; read_verilog {v}; hierarchy -top t; proc; opt; memory -nomap; "
                    f"memory_libmap -lib yosys/c10lp_m9kram.txt; opt; {SY} -run begin:map_ffs; {SY} -run map_ffs:; write_json {net}"], check=True, capture_output=True)
    ram = lambda d: next(c for c in d["modules"]["t"]["cells"].values() if c["type"] == "C10LP_M9K_RAM")  # noqa: E731
    before = json.load(open(net))
    check("4 bits taken out", ynet.pack_unread(net, "t") == 4)
    after = json.load(open(net))
    keep = [0, 2, 3, 6, 8]
    for p in ("PORT_R_RD_DATA", "PORT_W_WR_DATA"):
        check(f"{p}: the read bits at pins 0-4", ram(after)["connections"][p][:5] == [ram(before)["connections"][p][k] for k in keep])
    check("5 data pins needed", ynet.ram_width(ram(after), after["modules"]["t"]) == 5)
    check("a second run changes nothing", ynet.pack_unread(net, "t") == 0 and json.load(open(net)) == after)
    good, how, _p = S.prove_source(v, "t", net)
    check(f"proven ({how[:60]})", good is True, how)
    for what in ("contents", "write data"):
        bad = copy.deepcopy(after)
        if what == "contents":
            ram(bad)["parameters"]["INIT"] = ram(before)["parameters"]["INIT"]
        else:
            ram(bad)["connections"]["PORT_W_WR_DATA"][:5] = ram(before)["connections"]["PORT_W_WR_DATA"][:5]
        json.dump(bad, open(net, "w"))
        good, how, _p = S.prove_source(v, "t", net)
        check(f"{what} left where they were: not proven ({how[:60]})", good is not True)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

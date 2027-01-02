#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Source against synthesised netlist for RAMs wider than 9 bits and for a memory with two read ports, which synthesis puts into two blocks
(#96, in development; flow/srcrom.py copies()).  Correct netlists are proven.  Refused: a wrong starting bit in either copy, a write that reaches
one copy only, the two read addresses or the two read data exchanged, a swapped data or address pin, a write enable at 1."""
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

ok, rnd = True, random.Random(96)
SY = "synth_intel -family cyclone10lp -nodsp -nobram -top t"     # as in flow/design.py
BUS = {"a": "PORT_R_ADDR", "q": "PORT_R_RD_DATA", "w": "PORT_W_ADDR", "d": "PORT_W_WR_DATA", "we": "PORT_W_WR_EN"}


def check(what, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + what, "" if cond else detail, flush=True)


def source(words, width, ports, hx):
    n = (words - 1).bit_length()
    return f"""module t(input wire K, input wire A, input wire B, input wire C, output reg Q); initial Q = 0;
  reg [{width - 1}:0] m [0:{words - 1}]; {f'initial $readmemh("{hx}", m);' if hx else ''}
  reg [{width - 1}:0] s = 1, p = 0, q = 0; reg [{n - 1}:0] wa = 0, ra = 0, rb = 0; reg we = 0;
  always @(posedge K) begin s <= {{s[{width - 2}:0], s[{width - 1}] ^ s[2] ^ A}}; wa <= wa + {{{n - 1}'d0, B}}; ra <= ra + 1'd1; rb <= {{rb[{n - 2}:0], C}};
    we <= C; if (we) m[wa] <= s; p <= m[ra]; {'q <= m[rb];' if ports == 2 else ''} Q <= ^p[{width // 2}:0] ^ (&q[{width - 1}:1]) ^ (|p[{width - 1}:3]) ^ q[0]; end
endmodule
"""


with tempfile.TemporaryDirectory() as td:
    v, net, bad, hx = (os.path.join(td, x) for x in ("t.v", "t.json", "bad.json", "t.hex"))
    for words, width, ports, init in ((256, 36, 1, True), (256, 18, 1, True), (32, 32, 2, False), (32, 32, 2, True)):
        what = f"{words} x {width}, {ports} read port{'s' * (ports > 1)}{'' if init else ', no contents given'}"
        open(hx, "w").write("\n".join(f"{rnd.getrandbits(width):x}" for _ in range(words)) + "\n")
        open(v, "w").write(source(words, width, ports, hx if init else None))
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_m9kram_bb.v; read_verilog -lib yosys/c10lp_m9kramw_bb.v; read_verilog {v}; hierarchy -top t; proc; opt; "
                        f"memory -nomap; memory_libmap -lib yosys/c10lp_m9kram.txt -lib yosys/c10lp_m9kramw.txt; opt; read_verilog -lib yosys/c10lp_alu_bb.v; "
                        f"{SY} -run begin:map_ffram; alumacc; techmap -map yosys/c10lp_alu_map.v; {SY} -run map_ffram:; write_json {net}"], check=True, capture_output=True)
        d = json.load(open(net))
        names = sorted(n for n, c in d["modules"]["t"]["cells"].items() if c["type"] == "C10LP_M9K_RAMW")
        check(f"{what}: {len(names)} wide block(s)", len(names) == ports, names)
        t0 = time.time()
        good, how, _p = S.prove_source(v, "t", net)
        check(f"{what}: proven ({how[:60]}; {time.time() - t0:.1f} s)", good is True, f"{good} {how}")
        if not init or (words, width) == (256, 18):
            continue
        wrong = {}

        def cells(name):
            wrong[name] = copy.deepcopy(d)
            return [wrong[name]["modules"]["t"]["cells"][n] for n in names]
        for k in range(ports):
            par = cells(f"one wrong starting bit in block {k}")[k]["parameters"]
            i, s = rnd.randrange(words * 36), par["INIT"].rjust(9216, "x")
            i -= max(0, i % 36 - width + 1)              # a bit the memory has
            par["INIT"] = s[:9215 - i] + ("0" if s[9215 - i] == "1" else "1") + s[9216 - i:]
        x = cells("data pins 3 and 30 of the last block swapped")[-1]["connections"][BUS["d"]]
        x[3], x[30] = x[30], x[3]
        x = cells("write address pins 0 and 4 of the last block swapped")[-1]["connections"][BUS["w"]]
        x[0], x[4] = x[4], x[0]
        cells("the last block is always written")[-1]["connections"][BUS["we"]] = ["1"]
        if ports == 2:
            cells("only the first block is written")[1]["connections"][BUS["we"]] = ["0"]
            for p in ("a", "q"):
                x, y = cells(f"the two blocks' {BUS[p]} exchanged")
                x["connections"][BUS[p]], y["connections"][BUS[p]] = y["connections"][BUS[p]], x["connections"][BUS[p]]
        for name, x in wrong.items():
            json.dump(x, open(bad, "w"))
            t0 = time.time()
            good, how, _p = S.prove_source(v, "t", bad)
            check(f"{what}: {name}: not proven ({how[:60]}; {time.time() - t0:.1f} s)", good is not True)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

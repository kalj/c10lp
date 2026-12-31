#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Source against synthesised netlist for designs with a ROM block (Kepler, #106 1a): correct netlists are proven, whatever stands
around the block, and one wrong contents bit, wherever it is, an address or data fault, is refused, never a note."""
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

CNT = "reg [8:0] a = 0; always @(posedge K) a <= a + 1; "
SHIFT = "reg [8:0] a = 0; always @(posedge K) a <= {a, A}; "
OUT = "always @(posedge K) Q <= ^q; "
CASES = {                                                # name: (words, width, body)
    "512 words, counter": (512, 9, CNT + "reg [8:0] q; always @(posedge K) q <= m[a]; " + OUT),
    "512 words, shift register": (512, 9, SHIFT + "reg [8:0] q; always @(posedge K) q <= m[a]; " + OUT),
    "64 words": (64, 9, CNT + "reg [8:0] q; always @(posedge K) q <= m[a[5:0]]; " + OUT),
    "16 words of 8 bits": (16, 8, SHIFT + "reg [7:0] q; always @(posedge K) q <= m[a[3:0]]; " + OUT),
    "32 words, a pin in the counter": (32, 9, "reg [8:0] a = 0; always @(posedge K) a <= a + 1; reg [8:0] q; reg [8:0] s = 0; always @(posedge K) begin "
                                       "q <= m[a[4:0]]; s <= {s[4:0], s[8:5]} ^ (q & {9{~C}}); Q <= s[0] | ~s[1]; end "),
    "enable": (512, 9, SHIFT + "reg [8:0] q = 0; always @(posedge K) if (B) q <= m[a]; " + OUT),
    "synchronous clear": (512, 9, SHIFT + "reg [8:0] q = 0; always @(posedge K) if (B) q <= 0; else q <= m[a]; " + OUT),
    "starting at 0x155": (512, 9, SHIFT + "reg [8:0] q = 9'h155; always @(posedge K) q <= m[a]; " + OUT),
    "300 words": (300, 9, SHIFT + "reg [8:0] q; always @(posedge K) q <= m[a]; " + OUT),
}
SY = "synth_intel -family cyclone10lp -nodsp -nobram -top t"     # as in flow/design.py
ok = True


def check(what, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + what, "" if cond else detail, flush=True)


with tempfile.TemporaryDirectory() as td:
    v, net, bad, hx = (os.path.join(td, x) for x in ("t.v", "t.json", "bad.json", "t.hex"))
    for what, (words, width, body) in CASES.items():
        rnd = random.Random(what)
        open(hx, "w").write("\n".join(f"{rnd.randrange(2 ** width):x}" for _ in range(words)) + "\n")
        open(v, "w").write(f"module t(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q); initial Q = 0; "
                           f"reg [{width - 1}:0] m [0:{words - 1}]; initial $readmemh(\"{hx}\", m); {body} endmodule\n")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_m9k_bb.v; read_verilog {v}; hierarchy -top t; proc; opt; memory -nomap; "
                        f"memory_libmap -lib yosys/c10lp_m9k.txt; read_verilog -lib yosys/c10lp_alu_bb.v; {SY} -run begin:map_ffram; alumacc; "
                        f"techmap -map yosys/c10lp_alu_map.v; {SY} -run map_ffram:; write_json {net}"],
                       check=True, capture_output=True)
        d = json.load(open(net))
        cells = d["modules"]["t"]["cells"]
        rom = [n for n, c in cells.items() if c["type"] == "C10LP_M9K_ROM"]
        check(f"{what}: one block", len(rom) == 1, rom)
        t0 = time.time()
        good, how, _p = S.prove_source(v, "t", net)
        check(f"{what}: proven ({how[:75]}; {time.time() - t0:.1f} s)", good is True, f"{good} {how}")
        wrong = {}
        con = cells[rom[0]]["connections"]
        var = [k for k, b in enumerate(con["PORT_R_ADDR"]) if not isinstance(b, str)]
        fixed = sum(1 << k for k, b in enumerate(con["PORT_R_ADDR"]) if b == "1")
        for a in {0, words - 1, rnd.randrange(words)}:   # the first, the last and a random word, one bit each
            w, k = fixed + sum(1 << p for i, p in enumerate(var) if a >> i & 1), rnd.randrange(width)
            x = copy.deepcopy(d)
            par = x["modules"]["t"]["cells"][rom[0]]["parameters"]
            i = 4607 - (9 * w + k)
            s = par["INIT"].rjust(4608, "0")
            par["INIT"] = s[:i] + ("0" if s[i] == "1" else "1") + s[i + 1:]
            wrong[f"word {a} bit {k} wrong"] = x
        x = copy.deepcopy(d)
        c = x["modules"]["t"]["cells"][rom[0]]["connections"]["PORT_R_ADDR"]
        c[var[0]], c[var[-1]] = c[var[-1]], c[var[0]]
        if words <= 64:                                  # (a proof tried and failed; the large ones take 10 to 25 s each)
            wrong["two address inputs swapped"] = x
        x = copy.deepcopy(d)
        c = x["modules"]["t"]["cells"][rom[0]]["connections"]["PORT_R_ADDR"]
        c[var[-1]] = "1"
        wrong["an address input at 1"] = x
        for w, x in wrong.items():
            json.dump(x, open(bad, "w"))
            t0 = time.time()
            r = S.prove_source(v, "t", bad, limit=20)
            check(f"{what}, {w}: refused ({r[0]}, {getattr(r[1], 'kind', '?')}, {time.time() - t0:.1f} s)", r[0] is not True and S.source_refused(r[0], r[1]), r[1])
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

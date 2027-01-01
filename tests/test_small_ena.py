#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#96: a design with many clock enables of a few registers each gets them as logic, others keep their enables; the netlist is
proven equal to the source.  Control: a netlist with one of the new feedback LUTs changed is shown to differ."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow")]
import design  # noqa: E402
import snetlist as S  # noqa: E402

ok = True
sy = "synth_intel -family cyclone10lp -nodsp -nobram -top t"


def check(what, good, info=""):
    global ok
    ok &= bool(good)
    print(("ok:   " if good else "FAIL: ") + what, info)


def src(words, start):
    """a register file of words x 2 bits, address and data shifted in, plus a counter with an enable of its own"""
    b = max(1, (words - 1).bit_length())
    return ("module t(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q); initial Q = 0; integer k; "
            f"reg [{b - 1}:0] a = 0; reg [1:0] d = 0; reg [1:0] m [0:{words - 1}]; initial for (k = 0; k < {words}; k = k + 1) m[k] = {start}; reg [6:0] n = 0; "
            f"always @(posedge K) begin a <= {{a, A}}; d <= {{d[0], B}}; if (C) m[a] <= d; if (D) n <= n + 1; Q <= ^m[a] ^ n[6]; end endmodule\n")


with tempfile.TemporaryDirectory() as td:
    v, net = os.path.join(td, "t.v"), os.path.join(td, "t.json")

    def synth(step):
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_alu_bb.v; read_verilog {v}; {sy} -run begin:map_ffram; alumacc; techmap -map "
                        f"yosys/c10lp_alu_map.v; {sy} -run map_ffram:map_ffs; {step}{sy} -run map_ffs:; write_json {net}"], check=True, capture_output=True)
        return json.load(open(net))["modules"]["t"]["cells"]
    for words, start, many in ((8, 0, False), (16, 0, True), (16, 1, True), (32, 0, True)):
        open(v, "w").write(src(words, start))
        n = design.small_enables(synth("").values())
        check(f"{words} words: {n} small enables", (n >= design.MANY) == many)
        if many:
            c = synth(f"{design.ONLY_INIT0}{'' if start else '1'} -mince {design.FEW + 1}; ")
            left = {str(x["connections"]["ena"]) for x in c.values() if x["type"] == "dffeas"} - {"['1']"}
            check(f"{words} words starting at {start}: no small enable left, the counter keeps its own", design.small_enables(c.values()) == 0 and len(left) == 1, left)
            r = S.prove_source(v, "t", net, limit=120)
            check(f"{words} words starting at {start}: equal to the source", r[0] is True, r[:2])
    # a memory with other contents than 0 (#114): each register that starts at 1 is stored inverted, and the proof pairs it with its inverse
    begin = "for (k = 0; k < 16; k = k + 1) m[k] = 1;"
    words = [(5 * i + i // 4) % 4 for i in range(16)]
    text = lambda w: src(16, 1).replace(begin, "begin " + " ".join(f"m[{i}] = {x};" for i, x in enumerate(w)) + " end")  # noqa: E731
    assert begin in src(16, 1) and len(set(words)) == 4
    open(v, "w").write(text(words))
    synth(f"{design.ONLY_INIT0}; ")
    r = S.prove_source(v, "t", net, limit=120)
    check("16 words with different contents: equal to the source", r[0] is True, r[:2])
    for i, bit in ((0, 1), (9, 2)):
        open(v, "w").write(text([x ^ bit if j == i else x for j, x in enumerate(words)]))
        r = S.prove_source(v, "t", net, limit=120)
        check(f"control, word {i} starts with another value in the source: not equal", r[0] is False, r[:2])
    open(v, "w").write(src(32, 0))
    synth(f"{design.ONLY_INIT0} -mince {design.FEW + 1}; ")
    d = json.load(open(net))
    hit = next(x for x in d["modules"]["t"]["cells"].values() if x["type"] == "cyclone10lp_lcell_comb" and len({str(b) for p, b in x["connections"].items() if p.startswith("data")} - {"['1']", "['0']"}) == 3)
    m = hit["parameters"]["lut_mask"]
    hit["parameters"]["lut_mask"] = "".join("10"[int(c)] for c in m) if set(m) <= {"0", "1"} else m ^ 0xffff
    json.dump(d, open(net, "w"))
    r = S.prove_source(v, "t", net, limit=60)
    check("control, a LUT inverted: not equal", r[0] is False, r[:2])
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""F1 (#98): the netlist reader for carry chains (flow/ynet.py).
  1. an 8-bit counter mapped with yosys/c10lp_alu_map.v reads as one chain of 8 arithmetic LEs in order, the start
     with no carry-in and a carry-independent mask, constant inputs folded into the masks (sum / carry checked as
     functions);
  2. a comparison (a < b) brings its last carry-out into logic: chains() reports it as read by logic;
  3. controls: ynet.pack refuses carry cells unless the caller supports them; a broken chain (a carry-in fed by no
     carry-out) stops chains()."""
import copy
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow")]
import ynet  # noqa: E402

CASES = os.path.join(HERE, "tests", "f1", "arith_cases.v")
tmp = tempfile.mkdtemp()


def net(top):
    out = os.path.join(tmp, top + ".json")
    sy = f"synth_intel -family cyclone10lp -nodsp -nobram -top {top}"
    subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_alu_bb.v; read_verilog {CASES}; "
                    f"{sy} -run begin:map_ffram; alumacc; techmap -map yosys/c10lp_alu_map.v; {sy} -run map_ffram:; "
                    f"write_json {out}"], cwd=HERE, check=True, capture_output=True)
    return ynet.read(out, top)


ok = True
l, r, p, _d = net("t_cnt")
ch, used = ynet.chains(l, r, p)
if [len(c) for c in ch] != [8] or used:
    print("FAIL: counter chains", [len(c) for c in ch], used); ok = False
else:
    s0 = l[ch[0][0]]
    if not s0["arith"]["start"] or s0["arith"]["cin"] is not None:
        print("FAIL: chain start"); ok = False
    m = s0["mask"]
    if any((m >> i & 1) != (m >> (i ^ 4) & 1) for i in range(16)):
        print("FAIL: the chain start's mask depends on the carry-in"); ok = False
    for n in ch[0][1:]:
        m = l[n]["mask"]                     # counter bit k>0: sum = b ^ cin, carry = b & cin (A folded to 0)
        for b in (0, 1):
            for c in (0, 1):
                i = 2 * b + 4 * c
                if (m >> (8 + i) & 1) != (b ^ c) or (m >> i & 1) != (b & c):
                    print("FAIL: mask of", n, hex(m)); ok = False
l2, r2, p2, _ = net("t_lt")
ch2, used2 = ynet.chains(l2, r2, p2)
if not used2:
    print("FAIL: the comparison's carry-out read by logic wasn't reported"); ok = False
try:
    ynet.pack(l, r); print("FAIL: pack accepted carry cells"); ok = False
except SystemExit:
    pass
bad = copy.deepcopy(l); bad[ch[0][3]]["arith"]["cin"] = "n_nowhere"
try:
    ynet.chains(bad, r, p); print("FAIL: a broken chain was accepted"); ok = False
except SystemExit:
    pass
# 4. the carry-chain examples (F1): acc12 one 12-LE chain (fits one LAB), acc24 one 24-LE chain (crosses LABs)
for top, want in (("acc12", [12]), ("acc24", [24])):
    out = os.path.join(tmp, top + ".json")
    sy = f"synth_intel -family cyclone10lp -nodsp -nobram -top {top}"
    subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_alu_bb.v; read_verilog examples/{top}.v; "
                    f"{sy} -run begin:map_ffram; alumacc; techmap -map yosys/c10lp_alu_map.v; {sy} -run map_ffram:; "
                    f"write_json {out}"], cwd=HERE, check=True, capture_output=True)
    le, re_, po, _d = ynet.read(out, top)
    got = [len(c) for c in ynet.chains(le, re_, po)[0]]
    if got != want:
        print(f"FAIL: {top} gave chains {got}, expected {want}"); ok = False
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

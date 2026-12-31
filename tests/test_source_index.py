#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""snetlist.source_index against Yosys itself: for vectors that start elsewhere than at 0, or count upwards, the name it gives each bit is the
one Yosys's splitnets uses in the proof."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow")]
import snetlist as S  # noqa: E402

ok = True
with tempfile.TemporaryDirectory() as td:
    v, a, b = (os.path.join(td, f) for f in ("t.v", "a.json", "b.json"))
    for decl in ("[3:0]", "[4:2]", "[0:3]", "[2:5]", "[7:7]", ""):
        open(v, "w").write(f"module t(input k, input d, output q); reg {decl} r; always @(posedge k) r <= {{r, d}}; assign q = ^r; endmodule\n")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog {v}; proc; write_json {a}; splitnets; write_json {b}"], check=True, capture_output=True)
        net, split = (json.load(open(f))["modules"]["t"]["netnames"] for f in (a, b))
        ours = set()
        for i in range(len(net["r"]["bits"])):
            k, w = S.source_index(net["r"], i)
            ours.add(f"r[{k}]" if w > 1 else "r")
        # bit by bit: q = ^r doesn't tell the bits apart, the shift does: bit i + 1 is fed by bit i
        ds = json.load(open(b))["modules"]["t"]["cells"].values()
        order = {}
        for c in ds:
            if c["type"] == "$dff":
                for d, q in zip(c["connections"]["D"], c["connections"]["Q"]):
                    order[d] = q
        cur, seq = net and json.load(open(b))["modules"]["t"]["ports"]["d"]["bits"][0], []
        while cur in order:
            cur = order[cur]
            seq.append(next(n for n, x in split.items() if x["bits"] == [cur] and n.split("[")[0] == "r"))
        mine = [f"r[{k}]" if w > 1 else "r" for k, w in (S.source_index(net["r"], i) for i in range(len(net["r"]["bits"])))]
        good = seq == mine and len(ours) == len(mine)
        ok &= good
        print(f"{'ok:  ' if good else 'FAIL:'} reg {decl or '(one bit)'}: Yosys {seq}, ours {mine}")
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#96, #106: srcrom.early_reads() moves a memory's address register to behind the read.  The moved circuit must be the same one from power-up on:
ABC's pdr compares it with the original, both with the arrays as registers.  It must prove them equal, and find a run that tells apart each of five
wrong moves."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import srcrom  # noqa: E402

V = """module t(input K, input [1:0] n, input [1:0] wa, input [1:0] d, input we, input hold, output [1:0] q, output [1:0] q2);
  reg [1:0] m [0:3]; initial begin m[0] = 1; m[1] = 2; m[2] = 3; m[3] = 0; end
  reg [1:0] a = %s; reg [1:0] b = 0;
  always @(posedge K) begin if (!hold) a <= n; b <= a ^ n; if (we) m[wa] <= d; end
  assign q = m[a] ^ b; assign q2 = %s;
endmodule
"""


def ys(cmd: str) -> subprocess.CompletedProcess:
    return subprocess.run(["yosys", "-q", "-p", cmd], capture_output=True, text=True, timeout=300)


def same(text: str, spoil=None) -> tuple:
    """(was a read moved?, equal?)"""
    with tempfile.TemporaryDirectory() as td:
        open(f"{td}/t.v", "w").write(text)
        r = ys(f"read_verilog {td}/t.v; hierarchy -top t; proc; opt_clean; memory_collect; opt_clean; write_json {td}/a.json")
        # as in srcrom: the address register must still be outside the array
        if r.returncode:
            raise SystemExit(r.stderr)
        d = json.load(open(f"{td}/a.json"))
        m = d["modules"]["t"]
        for c in m["cells"].values():
            if c["type"] == "$mem_v2" and int(c["parameters"]["RD_CLK_ENABLE"], 2):
                raise SystemExit("the test's memory took the register in")
        new = srcrom.early_reads(m)
        moved = any(n.endswith("_read_register") for n in new["cells"])
        if spoil:
            spoil(new)
        json.dump({"creator": "t", "modules": {"gold": m, "gate": new}}, open(f"{td}/b.json", "w"))
        r = ys(f"read_json {td}/b.json; memory_map; opt_clean; miter -equiv -flatten gold gate x; hierarchy -top x; techmap; "
               f"dfflegalize -cell $_DFF_P_ 01; opt_clean; abc -g AND; opt_clean; write_aiger -zinit {td}/x.aig")
        if r.returncode:
            return moved, None, r.stderr[-300:]
        o = subprocess.run(["yosys-abc", "-c", f"read_aiger {td}/x.aig; pdr"], capture_output=True, text=True, timeout=300).stdout
        return moved, True if "Property proved" in o else False if "was asserted in frame" in o else None, o[-300:]


def cell(m, end):
    return next(c for n, c in m["cells"].items() if n.endswith(end))


def no_bypass(m):
    c = cell(m, "_write_through")
    c["connections"]["B"] = ["0"] * len(c["connections"]["B"])


def always_bypass(m):
    c = cell(m, "_write_through")
    c["connections"]["B"] = ["1"] * len(c["connections"]["B"])


def wrong_start(m):
    x = next(x for n, x in m["netnames"].items() if n.endswith("_read_register_q"))
    x["attributes"]["init"] = x["attributes"]["init"].translate({48: 49, 49: 48})


def wrong_address(m):
    c = cell(m, "_same_address")
    c["connections"]["A"] = list(reversed(c["connections"]["A"]))


def other_data(m):
    c = cell(m, "_round_0")
    c["connections"]["B"] = c["connections"]["A"]


checks = {}
for first in ("0", "2"):
    moved, ok, log = same(V % (first, "b"))
    checks[f"moved and equal, address register starts at {first}"] = moved and ok or log
moved, ok, log = same(V % ("1", "a"))
checks["the address register is read elsewhere too: moved and equal"] = moved and ok or log
for f in (no_bypass, always_bypass, wrong_start, wrong_address, other_data):
    moved, ok, log = same(V % ("2", "b"), f)
    checks[f"control, {f.__name__}: different"] = moved and ok is False or log
for k, v in checks.items():
    print("ok:  " if v is True else "FAIL:", k, "" if v is True else repr(v))
bad = [k for k, v in checks.items() if v is not True]
print("PASS" if not bad else "FAIL")
sys.exit(bool(bad))

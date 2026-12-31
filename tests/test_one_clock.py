#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #14: a design with two clocks is refused (it was built with every register on one of them, silently).
#108: so is one whose only clock isn't the rising edge of input K (it was built with the registers on K, and certified).

  python3 tests/test_one_clock.py        (exit 0 on pass; needs yosys)
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V = """module twoclk(input wire A, input wire B, input wire C, output wire Q);
  reg r1, r2;
  always @(posedge A) r1 <= C;
  always @(posedge B) r2 <= r1;
  assign Q = r2;
endmodule
"""


PORTS = "input wire A, input wire B, input wire C, input wire D, output reg Q"
# name: (ports, the clock and what makes it), refused?
CLOCKS = {
    "data pin": (PORTS, "", "posedge D", True),
    "falling edge of a data pin": (PORTS, "", "negedge D", True),
    "falling edge of K": ("input wire K, " + PORTS, "", "negedge K", True),
    "LUT": (PORTS, "wire k = A & D;", "posedge k", True),
    "another name for the clock pin": ("input wire clk, " + PORTS, "", "posedge clk", True),
    "K (control)": ("input wire K, " + PORTS, "", "posedge K", False),
}


def other_clocks() -> bool:
    good = True
    for what, (ports, wire, edge, refused) in CLOCKS.items():
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "ck.v"), "w").write(f"module ck({ports}); {wire} reg r = 0;\n"
                                                     f"  always @({edge}) begin r <= B; Q <= r & C; end\nendmodule\n")
            subprocess.run(["yosys", "-q", "-p", "read_verilog ck.v; synth_intel -family cyclone10lp -nodsp -nobram "
                            "-top ck; write_json ck.json"], cwd=d, capture_output=True, check=True)
            r = subprocess.run([sys.executable, "nextpnr/c10lp_netlist.py", os.path.join(d, "ck.json"), "ck",
                                os.path.join(d, "npnr.json"), "--io"], cwd=HERE, capture_output=True, text=True)
        said = "isn't the rising edge of input K" in r.stdout + r.stderr
        ok = (r.returncode != 0 and said) if refused else r.returncode == 0
        good &= ok
        print(f"registers on {what}: exit {r.returncode}{', refused for the clock' if said else ''} -> {'PASS' if ok else 'FAIL'}")
    return good


def main() -> int:
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "twoclk.v"), "w").write(V)
        subprocess.run(["yosys", "-q", "-p", "read_verilog twoclk.v; synth_intel -family cyclone10lp -nodsp -nobram "
                        "-top twoclk; write_json twoclk.json"], cwd=d, capture_output=True, check=True)
        r = subprocess.run([sys.executable, "nextpnr/c10lp_netlist.py", os.path.join(d, "twoclk.json"), "twoclk",
                            os.path.join(d, "npnr.json"), "--io"], cwd=HERE, capture_output=True, text=True)
    ok = r.returncode != 0 and "only one clock is supported" in (r.stdout + r.stderr)
    print(f"two-clock design: exit {r.returncode}, {(r.stdout + r.stderr).strip().splitlines()[-1][:80]} -> "
          f"{'PASS' if ok else 'FAIL'}")
    return 0 if other_clocks() and ok else 1


if __name__ == "__main__":
    sys.exit(main())

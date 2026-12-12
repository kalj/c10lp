#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #14: a design with two clocks is refused (it was built with every register on one of them, silently).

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
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

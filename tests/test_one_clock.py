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


# registers: (what follows the ports, what the refusal must say, None: accepted)
STARTS = {
    "a register starting at 1": ("reg r = 1; always @(posedge K) begin r <= r & A; Q <= r; end", "starts at 1"),
    "one bit of three starting at 1": ("reg [2:0] r = 3'b100; always @(posedge K) begin r <= {r[1:0], r[2]}; Q <= r[0] & A; end", "starts at 1"),
    "K read by a register's logic": ("always @(posedge K) Q <= A ^ K;", "also used as data"),
    "K and a register on the output": ("reg r; always @(posedge K) r <= A; always @* Q = r & K;", "also used as data"),
    "a constant output": ("always @* Q = 1'b1;", "isn't driven by a LUT or a register"),
    "an output wired to an input": ("always @* Q = A;", "isn't driven by a LUT or a register"),
    "registers starting at 0 (control)": ("reg r = 0; always @(posedge K) begin r <= r | A; Q <= r; end", None),
    "registers without a starting value (control)": ("reg r; always @(posedge K) begin r <= r | A; Q <= r; end", None),
}


def starts() -> bool:
    good = True
    for what, (body, want) in STARTS.items():
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "st.v"), "w").write(f"module st(input wire K, {PORTS}); {body} endmodule\n")
            subprocess.run(["yosys", "-q", "-p", "read_verilog st.v; synth_intel -family cyclone10lp -nodsp -nobram "
                            "-top st; write_json st.json"], cwd=d, capture_output=True, check=True)
            r = subprocess.run([sys.executable, "nextpnr/c10lp_netlist.py", os.path.join(d, "st.json"), "st",
                                os.path.join(d, "npnr.json"), "--io"], cwd=HERE, capture_output=True, text=True)
        ok = r.returncode == 0 if want is None else r.returncode != 0 and want in r.stdout + r.stderr
        good &= ok
        print(f"{what}: exit {r.returncode} -> {'PASS' if ok else 'FAIL'}")
    return good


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
    return 0 if all([other_clocks(), starts(), ok]) else 1


if __name__ == "__main__":
    sys.exit(main())

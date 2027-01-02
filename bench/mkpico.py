#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""PicoRV32 (YosysHQ/picorv32, ISC) as a one-file benchmark: the CPU unchanged, 32 registers, mkserv.py's 16-word program in logic (with other registers), pins D1..D4 as
a load address, the lowest bit of each stored word on D5.

  bench/mkpico.py pico path/to/picorv32.v > pico.v
  bench/mkpico.py --check pico.v     the program's stored words in a simulation (Icarus Verilog) against mkserv.py's model of it"""
import os
import re
import subprocess
import sys
import tempfile
import mkserv


REG = {0: 0, 1: 9, 2: 18, 3: 21, 4: 14, 5: 31}           # mkserv.py's program uses x0..x5; spread out, so that every bit of a register's number varies


def moved(w: int) -> int:
    """an instruction of the program with its registers moved as in REG"""
    fields = {0x13: (7, 15), 0x03: (7, 15), 0x33: (7, 15, 20), 0x23: (15, 20), 0x63: (15, 20), 0x6f: (7,)}[w & 127]
    for at in fields:
        w = w & ~(31 << at) | REG[w >> at & 31] << at
    return w


def check(path: str) -> bool:
    top = re.search(r"^module (\w+)\(input wire K", open(path).read(), re.M)[1]
    with tempfile.TemporaryDirectory() as td:
        tb = os.path.join(td, "tb.v")
        open(tb, "w").write(f"module tb; reg K = 0; always #10 K = ~K; wire Q; {top} u(.K(K), .A(1'b0), .B(1'b0), .C(1'b0), .D(1'b0), .Q(Q)); integer n = 0;\n"
                            "always @(posedge K) if (u.valid & u.ready & |u.strb) begin $display(\"%08x\", u.wdat); n = n + 1; if (n == 40) $finish; end\n"
                            "initial #40000000 $finish; endmodule\n")
        subprocess.run(["iverilog", "-g2012", "-o", os.path.join(td, "tb"), tb, path], check=True)
        out = subprocess.run([os.path.join(td, "tb")], capture_output=True, text=True, check=True).stdout
    got, want = re.findall(r"^[0-9a-f]{8}$", out, re.M), [f"{x:08x}" for x in mkserv.model(40)]
    print(f"{sum(a == b for a, b in zip(got, want))} of {len(want)} stored words right:", "PASS" if got == want else "FAIL")
    return got != want


def main() -> int:
    if sys.argv[1] == "--check":
        return check(sys.argv[2])
    top, src = sys.argv[1], open(sys.argv[2]).read()
    rom = "\n".join(f"      4'd{k}: rom = 32'h{w:08x};" for k, w in enumerate(map(moved, mkserv.PROG)))
    print(f"""// benchmark (c10lp #96): {__doc__.splitlines()[0]}
module {top}(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  initial Q = 0;
  reg [4:0] rc = 0;
  always @(posedge K) if (!rc[4]) rc <= rc + 1;
  wire valid, instr; wire [31:0] adr, wdat; wire [3:0] strb;
  reg ready = 0; reg [31:0] rdat = 0; reg [3:0] p0 = 0, p1 = 0;
  reg [31:0] rom;
  always @* case (adr[5:2])
{rom}
  endcase
  always @(posedge K) begin
    p0 <= {{D, C, B, A}}; p1 <= p0;
    ready <= valid & !ready; rdat <= instr ? rom : {{28'd0, p1}};
    if (valid & ready & |strb) Q <= wdat[0];
  end
  picorv32 #(.ENABLE_COUNTERS(0), .ENABLE_COUNTERS64(0), .CATCH_MISALIGN(0), .CATCH_ILLINSN(0)) cpu (.clk(K), .resetn(rc[4]), .mem_valid(valid),
    .mem_instr(instr), .mem_ready(ready), .mem_addr(adr), .mem_wdata(wdat), .mem_wstrb(strb), .mem_rdata(rdat), .pcpi_wr(1'b0), .pcpi_rd(32'd0),
    .pcpi_wait(1'b0), .pcpi_ready(1'b0), .irq(32'd0));
endmodule
""" + src)
    return 0


if __name__ == "__main__":
    sys.exit(main())

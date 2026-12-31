#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""SERV (olofk/serv, ISC) as a one-file benchmark: the CPU unchanged, a register file of REGS registers in flip-flops, a 16-word program in
logic, pins D1..D4 as a load address, the lowest bit of each stored word on D5.

  git clone https://github.com/olofk/serv; git -C serv checkout f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8
  bench/mkserv.py serv8 8 path/to/serv > serv8.v
  bench/mkserv.py --board servb 8 path/to/serv > servb.v      the same CPU with a program for the board (hwtests/servtest.py)
  bench/mkserv.py --check-board servb.v
  bench/mkserv.py --check serv8.v     the program's stored words in a simulation (Icarus Verilog) against a model of it in Python

The program mixes an xorshift32 generator with the pins and adds it up with the carry; it uses load, store, shifts, xor, add, compare and
both kinds of jump.  The generated file holds SERV's own text and licence headers."""
import os
import re
import sys
R = {f"x{i}": i for i in range(32)}
def r(f7, rs2, rs1, f3, rd, op=0x33): return f7 << 25 | rs2 << 20 | rs1 << 15 | f3 << 12 | rd << 7 | op
def i(imm, rs1, f3, rd, op): return (imm & 0xfff) << 20 | rs1 << 15 | f3 << 12 | rd << 7 | op
def s(imm, rs2, rs1, f3): return (imm >> 5 & 0x7f) << 25 | rs2 << 20 | rs1 << 15 | f3 << 12 | (imm & 31) << 7 | 0x23
def b(off, rs2, rs1, f3): return (off >> 12 & 1) << 31 | (off >> 5 & 63) << 25 | rs2 << 20 | rs1 << 15 | f3 << 12 | (off >> 1 & 15) << 8 | (off >> 11 & 1) << 7 | 0x63
def j(off, rd): return (off >> 20 & 1) << 31 | (off >> 1 & 1023) << 21 | (off >> 11 & 1) << 20 | (off >> 12 & 255) << 12 | rd << 7 | 0x6f
PROG = [i(1, 0, 0, 1, 0x13),            # addi x1,x0,1
        i(0x5a5, 0, 0, 4, 0x13),        # addi x4,x0,0x5a5
        i(0, 0, 2, 2, 0x03),            # loop: lw x2,0(x0)     the pins
        r(0, 2, 1, 4, 1),               # xor x1,x1,x2          xorshift32 with the pins mixed in
        i(13, 1, 1, 3, 0x13), r(0, 3, 1, 4, 1),    # slli x3,x1,13; xor x1,x1,x3
        i(17, 1, 5, 3, 0x13), r(0, 3, 1, 4, 1),    # srli x3,x1,17; xor
        i(5, 1, 1, 3, 0x13), r(0, 3, 1, 4, 1),     # slli x3,x1,5; xor
        r(0, 1, 4, 0, 4),               # add x4,x4,x1
        r(0, 1, 4, 3, 5),               # sltu x5,x4,x1         the carry
        r(0, 5, 4, 0, 4),               # add x4,x4,x5
        s(0, 4, 0, 2),                  # sw x4,0(x0)           bit 0 to D5
        b(-48, 0, 4, 1),                # bne x4,x0,loop
        j(-52, 0)]                      # jal x0,loop
# the board's program: 1,000 rounds of the same mixing with pins D2..D4, then the 32 bits of the sum on D5, the lowest first, one per pulse on
# D1; then the next 1,000 rounds.  All four pins high hold the CPU in reset (what sketch/VidorTestBench drives when it takes the pins over).
ROUNDS = 1000
BOARD = [i(1, 0, 0, 1, 0x13), i(0, 0, 0, 4, 0x13),     # x1 = 1, x4 = 0
         i(0, 0, 2, 2, 0x03), i(14, 2, 7, 2, 0x13),    # 2: lw x2,0(x0); andi x2,x2,14
         i(ROUNDS, 0, 0, 6, 0x13),                     # x6 = ROUNDS
         r(0, 2, 1, 4, 1),                             # 5: xor x1,x1,x2
         i(13, 1, 1, 3, 0x13), r(0, 3, 1, 4, 1), i(17, 1, 5, 3, 0x13), r(0, 3, 1, 4, 1), i(5, 1, 1, 3, 0x13), r(0, 3, 1, 4, 1),
         r(0, 1, 4, 0, 4), r(0, 1, 4, 3, 5), r(0, 5, 4, 0, 4),             # x4 += x1, and the carry
         i(-1, 6, 0, 6, 0x13), b(-44, 0, 6, 1),        # 16: bne x6,x0,5
         r(0, 0, 4, 0, 7), i(32, 0, 0, 6, 0x13),       # x7 = x4, x6 = 32
         s(0, 7, 0, 2),                                # 19: sw x7,0(x0)
         i(0, 0, 2, 5, 0x03), i(1, 5, 7, 5, 0x13), b(-8, 0, 5, 0),         # 20: until D1 = 1
         i(0, 0, 2, 5, 0x03), i(1, 5, 7, 5, 0x13), b(-8, 0, 5, 1),         # 23: until D1 = 0
         i(1, 7, 5, 7, 0x13), i(-1, 6, 0, 6, 0x13), b(-36, 0, 6, 1),       # 28: bne x6,x0,19
         j(-108, 0)]                                   # 29: jal x0,2


def board_words(pins):
    """the 32-bit words the board's program hands out, one per value of D2..D4 (as bits 1..3) in pins"""
    m, x1, x4, out = 0xffffffff, 1, 0, []
    for p in pins:
        for _ in range(ROUNDS):
            x1 ^= p & 14
            x1 ^= x1 << 13 & m
            x1 ^= x1 >> 17
            x1 ^= x1 << 5 & m
            x4 = x4 + x1 & m
            x4 = x4 + (x4 < x1) & m
        out.append(x4)
    return out


def model(n, pins=0):
    m, x1, x4, out = 0xffffffff, 1, 0x5a5, []
    for _ in range(n):
        x1 ^= pins; x1 ^= x1 << 13 & m; x1 ^= x1 >> 17; x1 ^= x1 << 5 & m
        x4 = x4 + x1 & m; x4 = x4 + (x4 < x1) & m; out.append(x4)
    return out
def check(path):
    import subprocess
    import tempfile
    top = re.search(r"^module (\w+)\(input wire K", open(path).read(), re.M)[1]
    with tempfile.TemporaryDirectory() as td:
        tb = os.path.join(td, "tb.v")
        open(tb, "w").write(f"module tb; reg K = 0; always #10 K = ~K; wire Q; {top} u(.K(K), .A(1'b0), .B(1'b0), .C(1'b0), .D(1'b0), .Q(Q)); integer n = 0;\n"
                            "always @(posedge K) if (u.dcyc & u.dwe & u.dack) begin $display(\"%08x\", u.ddat); n = n + 1; if (n == 40) $finish; end\n"
                            "initial #40000000 $finish; endmodule\n")
        subprocess.run(["iverilog", "-g2012", "-o", os.path.join(td, "tb"), tb, path], check=True)
        got = [w for w in subprocess.run([os.path.join(td, "tb")], capture_output=True, text=True, check=True).stdout.split() if re.fullmatch("[0-9a-f]{8}", w)]
    want = [f"{x:08x}" for x in model(40)]
    print(f"{sum(a == b for a, b in zip(got, want))} of {len(want)} stored words right:", "PASS" if got == want else "FAIL")
    return got != want


def check_board(path, pins=(0, 2, 12)):
    """the host's side in a simulation: reset by all pins high, then every bit read and D1 pulsed"""
    import subprocess
    import tempfile
    top = re.search(r"^module (\w+)\(input wire K", open(path).read(), re.M)[1]
    with tempfile.TemporaryDirectory() as td:
        tb = os.path.join(td, "tb.v")
        open(tb, "w").write(f"`timescale 1ns/1ps\nmodule tb; reg K = 0; always #10.417 K = ~K; reg A = 0, B = 1, C = 0, D = 1; wire Q; {top} u(.K(K), .A(A), .B(B), .C(C), .D(D), .Q(Q));\n"
                            "integer i; initial begin #5000 {A, B, C, D} = 4'hf; #100000 A = 0; "
                            + "".join(f"#1000 {{D, C, B}} = 3'd{p >> 1}; " + "#30000000 " +
                                      "for (i = 0; i < 32; i = i + 1) begin $write(\"%b\", Q); "
                                      + (f"if (i == 31) {{D, C, B}} = 3'd{pins[k + 1] >> 1}; #1000 " if k + 1 < len(pins) else "")
                                      + "A = 1; #20000 A = 0; #20000; end $write(\"\\n\"); " for k, p in enumerate(pins)) + "$finish; end endmodule\n")
        subprocess.run(["iverilog", "-g2012", "-o", os.path.join(td, "tb"), tb, path], check=True)
        out = subprocess.run([os.path.join(td, "tb")], capture_output=True, text=True, check=True).stdout
    got = [int(w[::-1], 2) for w in out.split() if re.fullmatch("[01]{32}", w)]
    want = board_words(pins)
    print(f"{sum(a == b for a, b in zip(got, want))} of {len(want)} words of the board's program right:", "PASS" if got == want else "FAIL", [f"{x:08x}" for x in got])
    return got != want


def main():
    if sys.argv[1] == "--check":
        sys.exit(check(sys.argv[2]))
    if sys.argv[1] == "--check-board":
        sys.exit(check_board(sys.argv[2]))
    board = sys.argv[1] == "--board"
    if board:
        del sys.argv[1]
    top, regs = sys.argv[1], int(sys.argv[2])
    bits = regs.bit_length() - 1
    files = "serv_aligner serv_alu serv_bufreg serv_bufreg2 serv_compdec serv_csr serv_ctrl serv_debug serv_decode serv_immdec serv_mem_if serv_rf_if serv_rf_ram_if serv_state serv_top".split()
    src = "\n".join(open(os.path.join(sys.argv[3], "rtl", f"{f}.v")).read() for f in files)
    rom = "\n".join(f"      {5 if board else 4}'d{k}: rom = 32'h{w:08x};" for k, w in enumerate(BOARD + [0x13] * (32 - len(BOARD)) if board else PROG))
    # on the board: held in reset while all pins are high, and 0.34 ms longer, until the host has set them all
    reset = ("  reg [3:0] p0 = 0, p1 = 0; reg [14:0] rc = 0;\n  wire rst = !rc[14];\n  always @(posedge K) if (&p1) rc <= 0; else if (rst) rc <= rc + 1;" if board else
             "  reg [4:0] rc = 0;\n  wire rst = !rc[4];\n  always @(posedge K) if (rst) rc <= rc + 1;")
    print(f"""// benchmark (c10lp #96): {__doc__.splitlines()[0]}  REGS = {regs}
module {top}(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  initial Q = 0;
{reset}
  wire [31:0] iadr, dadr, ddat; wire icyc, dcyc, dwe; wire [3:0] dsel;
  reg iack = 0, dack = 0; reg [31:0] irdt = 0;{"" if board else " reg [3:0] p0 = 0, p1 = 0;"}
  reg [31:0] rom;
  always @* case (iadr[{6 if board else 5}:2])
{rom}
  endcase
  always @(posedge K) begin
    p0 <= {{D, C, B, A}}; p1 <= p0;
    iack <= icyc & !iack & !rst; irdt <= rom;
    dack <= dcyc & !dack & !rst;
    if (dcyc & dwe & dack) Q <= ddat[0];
  end
  wire wreq, rreq, rdy, wen0, wen1, wd0, wd1, rd0, rd1, wen, ren; wire [4:0] wr0, wr1, rr0, rr1; wire [8:0] wa, ra; wire [1:0] wd; wire [1:0] rd;
  serv_rf_ram_if #(.width(2), .reset_strategy("MINI"), .csr_regs(0), .W(1)) rfi (.i_clk(K), .i_rst(rst), .i_wreq(wreq), .i_rreq(rreq), .o_ready(rdy),
    .i_wreg0(wr0), .i_wreg1(wr1), .i_wen0(wen0), .i_wen1(wen1), .i_wdata0(wd0), .i_wdata1(wd1), .i_rreg0(rr0), .i_rreg1(rr1), .o_rdata0(rd0), .o_rdata1(rd1),
    .o_waddr(wa), .o_wdata(wd), .o_wen(wen), .o_raddr(ra), .o_ren(ren), .i_rdata(rd));
  reg [1:0] rf [0:{regs * 16 - 1}]; reg [1:0] rq = 0; reg zero = 0;
  integer k; initial for (k = 0; k < {regs * 16}; k = k + 1) rf[k] = 0;
  always @(posedge K) begin
    if (wen) rf[wa[{bits + 3}:0]] <= wd;
    rq <= rf[ra[{bits + 3}:0]]; zero <= ra[8:4] == 0;
  end
  assign rd = zero ? 2'b00 : rq;
  serv_top #(.RESET_PC(32'd0), .PRE_REGISTER(1), .RESET_STRATEGY("MINI"), .WITH_CSR(0), .DEBUG(1'b0), .MDU(1'b0), .COMPRESSED(1'b0), .ALIGN(1'b0), .W(1)) cpu (
    .clk(K), .i_rst(rst), .i_timer_irq(1'b0), .o_rf_rreq(rreq), .o_rf_wreq(wreq), .i_rf_ready(rdy), .o_wreg0(wr0), .o_wreg1(wr1), .o_wen0(wen0), .o_wen1(wen1),
    .o_wdata0(wd0), .o_wdata1(wd1), .o_rreg0(rr0), .o_rreg1(rr1), .i_rdata0(rd0), .i_rdata1(rd1), .o_ibus_adr(iadr), .o_ibus_cyc(icyc), .i_ibus_rdt(irdt),
    .i_ibus_ack(iack), .o_dbus_adr(dadr), .o_dbus_dat(ddat), .o_dbus_sel(dsel), .o_dbus_we(dwe), .o_dbus_cyc(dcyc), .i_dbus_rdt({{28'd0, p1}}), .i_dbus_ack(dack),
    .o_ext_funct3(), .i_ext_ready(1'b0), .i_ext_rd(32'd0), .o_ext_rs1(), .o_ext_rs2(), .o_mdu_valid());
endmodule
""" + src)
if __name__ == "__main__":
    main()

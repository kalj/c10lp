// SPDX-License-Identifier: GPL-3.0-or-later
// #96: the M9K block as a 256 x 36 RAM, one write and one read port, old data when both use the same word, for proofs and simulation.
// Word k starts as INIT[36k+35:36k]; the output register powers up at 0.
module C10LP_M9K_RAMW (CLK_C, PORT_R_CLK, PORT_R_ADDR, PORT_R_RD_DATA, PORT_W_CLK, PORT_W_ADDR, PORT_W_WR_EN, PORT_W_WR_DATA);
  parameter [9215:0] INIT = 9216'd0;
  input CLK_C, PORT_R_CLK, PORT_W_CLK, PORT_W_WR_EN;
  input [7:0] PORT_R_ADDR, PORT_W_ADDR;
  input [35:0] PORT_W_WR_DATA;
  output reg [35:0] PORT_R_RD_DATA = 0;
  reg [35:0] mem [0:255];
  integer i;
  initial for (i = 0; i < 256; i = i + 1) mem[i] = INIT[36 * i +: 36];
  always @(posedge CLK_C) begin
    PORT_R_RD_DATA <= mem[PORT_R_ADDR];
    if (PORT_W_WR_EN) mem[PORT_W_ADDR] <= PORT_W_WR_DATA;
  end
endmodule

// SPDX-License-Identifier: GPL-3.0-or-later
// #106: the M9K block as a 512 x 9 RAM, one write and one read port, old data when both use the same word, for proofs and simulation.
// Word k starts as INIT[9k+8:9k]; the output register powers up at 0.
module C10LP_M9K_RAM (CLK_C, PORT_R_CLK, PORT_R_ADDR, PORT_R_RD_DATA, PORT_W_CLK, PORT_W_ADDR, PORT_W_WR_EN, PORT_W_WR_DATA);
  parameter [4607:0] INIT = 4608'd0;
  input CLK_C, PORT_R_CLK, PORT_W_CLK, PORT_W_WR_EN;
  input [8:0] PORT_R_ADDR, PORT_W_ADDR, PORT_W_WR_DATA;
  output reg [8:0] PORT_R_RD_DATA = 0;
  reg [8:0] mem [0:511];
  integer i;
  initial for (i = 0; i < 512; i = i + 1) mem[i] = INIT[9 * i +: 9];
  always @(posedge CLK_C) begin
    PORT_R_RD_DATA <= mem[PORT_R_ADDR];
    if (PORT_W_WR_EN) mem[PORT_W_ADDR] <= PORT_W_WR_DATA;
  end
endmodule

// SPDX-License-Identifier: GPL-3.0-or-later
// #96: the RAM cell memory_libmap leaves for an M9K (yosys/c10lp_m9kramw.txt), as a black box with port directions
(* blackbox *)
module C10LP_M9K_RAMW (CLK_C, PORT_R_CLK, PORT_R_ADDR, PORT_R_RD_DATA, PORT_W_CLK, PORT_W_ADDR, PORT_W_WR_EN, PORT_W_WR_DATA);
  parameter INIT = 0;
  input CLK_C, PORT_R_CLK, PORT_W_CLK, PORT_W_WR_EN;
  input [7:0] PORT_R_ADDR, PORT_W_ADDR;
  input [35:0] PORT_W_WR_DATA;
  output [35:0] PORT_R_RD_DATA;
endmodule

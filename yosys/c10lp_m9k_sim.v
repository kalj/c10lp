// SPDX-License-Identifier: GPL-3.0-or-later
// The M9K block as a 512 x 9 ROM for proofs (#106, #108; snetlist.prove_source): word k is INIT[9k+8:9k], the output register powers up at 0.
module C10LP_M9K_ROM (PORT_R_CLK, PORT_R_ADDR, PORT_R_RD_DATA);
  parameter [4607:0] INIT = 4608'd0;
  input PORT_R_CLK;
  input [8:0] PORT_R_ADDR;
  output reg [8:0] PORT_R_RD_DATA = 0;
  reg [8:0] mem [0:511];
  integer i;
  initial for (i = 0; i < 512; i = i + 1) mem[i] = INIT[9 * i +: 9];
  always @(posedge PORT_R_CLK) PORT_R_RD_DATA <= mem[PORT_R_ADDR];
endmodule

// M8: the ROM cell memory_libmap leaves for an M9K (yosys/c10lp_m9k.txt), as a black box with port directions
(* blackbox *)
module C10LP_M9K_ROM (PORT_R_CLK, PORT_R_ADDR, PORT_R_RD_DATA);
  parameter INIT = 0;
  input PORT_R_CLK;
  input [8:0] PORT_R_ADDR;
  output [8:0] PORT_R_RD_DATA;
endmodule

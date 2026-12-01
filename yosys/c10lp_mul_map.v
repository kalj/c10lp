// M10: Yosys's generic 18 x 18 multiplier ($__MUL18X18, from mul2dsp.v) as one C10LP_MUL18 cell (an embedded
// multiplier, data/dsp.json) for the netlist converter; unregistered, signedness as parameters
module \$__MUL18X18 (input [17:0] A, input [17:0] B, output [35:0] Y);
  parameter A_SIGNED = 0;
  parameter B_SIGNED = 0;
  parameter A_WIDTH = 0;
  parameter B_WIDTH = 0;
  parameter Y_WIDTH = 0;
  C10LP_MUL18 #(.A_SIGNED(A_SIGNED), .B_SIGNED(B_SIGNED)) _TECHMAP_REPLACE_ (.A(A), .B(B), .Y(Y));
endmodule

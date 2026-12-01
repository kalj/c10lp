// M10: the embedded multiplier cell left by c10lp_mul_map.v, as a black box with port directions
(* blackbox *)
module C10LP_MUL18 (A, B, Y);
  parameter A_SIGNED = 0;
  parameter B_SIGNED = 0;
  input [17:0] A;
  input [17:0] B;
  output [35:0] Y;
endmodule

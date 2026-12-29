// F1: a comparison whose carry-out is read by logic: an 8-bit counter and Q = (count < {D,C,B,A,4'b1000})
module cmp8(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [7:0] c = 0;
  always @(posedge K) c <= c + 1;
  reg q = 0;
  always @(posedge K) q <= c < {D, C, B, A, 4'b1000};
  assign Q = q;
endmodule

// F1: a 12-bit down-accumulator: s <= s - {D,C,B,A}; Q = the top bit (subtraction: b inverted, carry-in 1)
module sub12(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [11:0] s = 0;
  always @(posedge K) s <= s - {D, C, B, A};
  assign Q = s[11];
endmodule

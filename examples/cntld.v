// F1: a 12-bit counter with enable (A) and a synchronous load (B) of {D, C, 10'h000}; Q = the top bit
module cntld(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [11:0] c = 0;
  always @(posedge K) if (B) c <= {D, C, 10'h000}; else if (A) c <= c + 1;
  assign Q = c[11];
endmodule

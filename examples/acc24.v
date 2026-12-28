// F1 (#98), the long carry-chain example: acc12's accumulator at 24 bits, so its carry chain (24 LEs) runs past one
// LAB, over the LE15 -> LE0 link into the next LAB down.  Q (D5) = the top bit: 48 MHz x N / 2^24 (2.861 Hz x N,
// N = {D, C, B, A} = 0..15; slow enough to see on an LED).  Built with C10LP_CARRY=1.
module acc24(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [23:0] s = 0;
  always @(posedge K) s <= s + {D, C, B, A};
  assign Q = s[23];
endmodule

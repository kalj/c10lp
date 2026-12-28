// F1 (#98), the first carry-chain example: a 12-bit accumulator on the 48 MHz clock K that adds the 4-bit value
// {D, C, B, A} (D4..D1) every cycle; Q (D5) = its top bit, a square wave at 48 MHz x N / 4096 (11.72 kHz x N, N = 0..15;
// 0 freezes it).  One 12-LE carry chain, which fits the allowed LEs of one LAB.  Built with C10LP_CARRY=1.
module acc12(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [11:0] s = 0;
  always @(posedge K) s <= s + {D, C, B, A};
  assign Q = s[11];
endmodule

// F1 board test: a 27-bit down-accumulator subtracting {D,C,B,A} each 48 MHz cycle; Q = bit 26 toggles at 0.358 Hz x N
module sub27(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [26:0] s = 0;
  always @(posedge K) s <= s - {D, C, B, A};
  assign Q = s[26];
endmodule

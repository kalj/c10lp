module cnt24c(input wire K, output wire Q);
  reg [23:0] s = 0;
  always @(posedge K) s <= s + 1;
  assign Q = s[23];
endmodule

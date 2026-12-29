module cnt12c(input wire K, output wire Q);
  reg [11:0] s = 0;
  always @(posedge K) s <= s + 1;
  assign Q = s[11];
endmodule

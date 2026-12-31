// #96 control: an 8-bit adder whose sum bits go, unregistered, straight into LUTs (a XOR of pairs, then registered).
module add8_reg(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [7:0] x = 0, y = 0;
  always @(posedge K) begin x <= {x[6:0], A ^ C}; y <= {y[6:0], B ^ D}; end
  reg [7:0] s = 0;
  always @(posedge K) s <= x + y;                          // the sums are registered in their own LEs
  reg [3:0] p = 0;
  always @(posedge K) p <= {s[7] ^ s[6] ^ C, s[5] ^ s[4] ^ D, s[3] ^ s[2] ^ A, s[1] ^ s[0] ^ B};
  reg q = 0;
  always @(posedge K) q <= ^p;
  assign Q = q;
endmodule

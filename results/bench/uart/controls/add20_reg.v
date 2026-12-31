// #96 control (Tycho's test 2): a 20-bit adder whose sum bits go, registered in the chain LEs, then into LUTs. The chain fills its first LAB
// (16 LEs, positions 0..15, so it passes LE13 and LE15), so its readers sit in other LEs: every sum leaves its LE.
module add20_reg(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [19:0] x = 0, y = 0;
  always @(posedge K) begin x <= {x[18:0], A ^ C}; y <= {y[18:0], B ^ D}; end
  reg [19:0] s = 0;
  always @(posedge K) s <= x + y;                          // registered in the chain LEs; the registers leave the LE
  reg [9:0] p = 0;
  integer i;
  always @(posedge K) for (i = 0; i < 10; i = i + 1) p[i] <= s[2*i] ^ s[2*i+1] ^ (i[0] ? A : B);
  reg q = 0;
  always @(posedge K) q <= ^p;
  assign Q = q;
endmodule

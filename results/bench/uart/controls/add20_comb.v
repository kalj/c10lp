// #96 control (Tycho's test 2): a 20-bit adder whose sum bits go, unregistered, into LUTs. The chain fills its first LAB
// (16 LEs, positions 0..15, so it passes LE13 and LE15), so its readers sit in other LEs: every sum leaves its LE.
module add20_comb(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [19:0] x = 0, y = 0;
  always @(posedge K) begin x <= {x[18:0], A ^ C}; y <= {y[18:0], B ^ D}; end
  wire [19:0] s = x + y;
  reg [9:0] p = 0;
  integer i;
  always @(posedge K) for (i = 0; i < 10; i = i + 1) p[i] <= s[2*i] ^ s[2*i+1] ^ (i[0] ? A : B);
  reg q = 0;
  always @(posedge K) q <= ^p;
  assign Q = q;
endmodule

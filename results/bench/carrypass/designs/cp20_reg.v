// cp20_reg: a 20-bit adder as one chain of 22 C10LP_ALU cells; pass elements (carry-out = carry-in, mask 16'hF0F0, no data inputs, sum unused) at chain index 13, 15; sums registered in the chain LEs
module cp20_reg(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [19:0] x = 0, y = 0;
  always @(posedge K) begin x <= {x[18:0], A ^ C}; y <= {y[18:0], B ^ D}; end
  wire [19:0] s;
  wire [22:0] c;
  C10LP_ALU #(.MASK(16'h6688), .CHAIN_START(1)) e0 (.A(x[0]), .B(y[0]), .CI(1'b0), .S(s[0]), .CO(c[1]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e1 (.A(x[1]), .B(y[1]), .CI(c[1]), .S(s[1]), .CO(c[2]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e2 (.A(x[2]), .B(y[2]), .CI(c[2]), .S(s[2]), .CO(c[3]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e3 (.A(x[3]), .B(y[3]), .CI(c[3]), .S(s[3]), .CO(c[4]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e4 (.A(x[4]), .B(y[4]), .CI(c[4]), .S(s[4]), .CO(c[5]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e5 (.A(x[5]), .B(y[5]), .CI(c[5]), .S(s[5]), .CO(c[6]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e6 (.A(x[6]), .B(y[6]), .CI(c[6]), .S(s[6]), .CO(c[7]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e7 (.A(x[7]), .B(y[7]), .CI(c[7]), .S(s[7]), .CO(c[8]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e8 (.A(x[8]), .B(y[8]), .CI(c[8]), .S(s[8]), .CO(c[9]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e9 (.A(x[9]), .B(y[9]), .CI(c[9]), .S(s[9]), .CO(c[10]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e10 (.A(x[10]), .B(y[10]), .CI(c[10]), .S(s[10]), .CO(c[11]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e11 (.A(x[11]), .B(y[11]), .CI(c[11]), .S(s[11]), .CO(c[12]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e12 (.A(x[12]), .B(y[12]), .CI(c[12]), .S(s[12]), .CO(c[13]));
  wire ps13;                                   // the pass element's sum: read by nothing
  (* keep *) C10LP_ALU #(.MASK(16'hF0F0), .CHAIN_START(0)) e13 (.A(1'b0), .B(1'b0), .CI(c[13]), .S(ps13), .CO(c[14]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e14 (.A(x[13]), .B(y[13]), .CI(c[14]), .S(s[13]), .CO(c[15]));
  wire ps15;                                   // the pass element's sum: read by nothing
  (* keep *) C10LP_ALU #(.MASK(16'hF0F0), .CHAIN_START(0)) e15 (.A(1'b0), .B(1'b0), .CI(c[15]), .S(ps15), .CO(c[16]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e16 (.A(x[14]), .B(y[14]), .CI(c[16]), .S(s[14]), .CO(c[17]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e17 (.A(x[15]), .B(y[15]), .CI(c[17]), .S(s[15]), .CO(c[18]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e18 (.A(x[16]), .B(y[16]), .CI(c[18]), .S(s[16]), .CO(c[19]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e19 (.A(x[17]), .B(y[17]), .CI(c[19]), .S(s[17]), .CO(c[20]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e20 (.A(x[18]), .B(y[18]), .CI(c[20]), .S(s[18]), .CO(c[21]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e21 (.A(x[19]), .B(y[19]), .CI(c[21]), .S(s[19]), .CO(c[22]));
  reg [19:0] sr = 0;
  always @(posedge K) sr <= s;
  reg [9:0] p = 0;
  integer i;
  always @(posedge K) for (i = 0; i < 10; i = i + 1) p[i] <= sr[2*i] ^ sr[2*i+1] ^ (i[0] ? A : B);
  reg q = 0;
  always @(posedge K) q <= ^p;
  assign Q = q;
endmodule

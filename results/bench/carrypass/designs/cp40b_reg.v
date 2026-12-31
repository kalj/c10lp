// cp40b_reg: a 40-bit adder as one chain of 44 C10LP_ALU cells; pass elements (carry-out = carry-in, mask 16'hF0F0, no data inputs, sum unused) at chain index 13, 15, 29, 31; sums registered in the chain LEs
module cp40b_reg(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [39:0] x = 0, y = 0;
  // v2: two 20-deep shift chains per operand (the v1 40-deep chains put the flow's output miter (40 steps) out of reach)
  always @(posedge K) begin x <= {x[38:20], A ^ C, x[18:0], B ^ C}; y <= {y[38:20], B ^ D, y[18:0], A ^ D}; end
  wire [39:0] s;
  wire [44:0] c;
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
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e22 (.A(x[20]), .B(y[20]), .CI(c[22]), .S(s[20]), .CO(c[23]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e23 (.A(x[21]), .B(y[21]), .CI(c[23]), .S(s[21]), .CO(c[24]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e24 (.A(x[22]), .B(y[22]), .CI(c[24]), .S(s[22]), .CO(c[25]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e25 (.A(x[23]), .B(y[23]), .CI(c[25]), .S(s[23]), .CO(c[26]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e26 (.A(x[24]), .B(y[24]), .CI(c[26]), .S(s[24]), .CO(c[27]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e27 (.A(x[25]), .B(y[25]), .CI(c[27]), .S(s[25]), .CO(c[28]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e28 (.A(x[26]), .B(y[26]), .CI(c[28]), .S(s[26]), .CO(c[29]));
  wire ps29;                                   // the pass element's sum: read by nothing
  (* keep *) C10LP_ALU #(.MASK(16'hF0F0), .CHAIN_START(0)) e29 (.A(1'b0), .B(1'b0), .CI(c[29]), .S(ps29), .CO(c[30]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e30 (.A(x[27]), .B(y[27]), .CI(c[30]), .S(s[27]), .CO(c[31]));
  wire ps31;                                   // the pass element's sum: read by nothing
  (* keep *) C10LP_ALU #(.MASK(16'hF0F0), .CHAIN_START(0)) e31 (.A(1'b0), .B(1'b0), .CI(c[31]), .S(ps31), .CO(c[32]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e32 (.A(x[28]), .B(y[28]), .CI(c[32]), .S(s[28]), .CO(c[33]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e33 (.A(x[29]), .B(y[29]), .CI(c[33]), .S(s[29]), .CO(c[34]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e34 (.A(x[30]), .B(y[30]), .CI(c[34]), .S(s[30]), .CO(c[35]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e35 (.A(x[31]), .B(y[31]), .CI(c[35]), .S(s[31]), .CO(c[36]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e36 (.A(x[32]), .B(y[32]), .CI(c[36]), .S(s[32]), .CO(c[37]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e37 (.A(x[33]), .B(y[33]), .CI(c[37]), .S(s[33]), .CO(c[38]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e38 (.A(x[34]), .B(y[34]), .CI(c[38]), .S(s[34]), .CO(c[39]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e39 (.A(x[35]), .B(y[35]), .CI(c[39]), .S(s[35]), .CO(c[40]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e40 (.A(x[36]), .B(y[36]), .CI(c[40]), .S(s[36]), .CO(c[41]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e41 (.A(x[37]), .B(y[37]), .CI(c[41]), .S(s[37]), .CO(c[42]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e42 (.A(x[38]), .B(y[38]), .CI(c[42]), .S(s[38]), .CO(c[43]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e43 (.A(x[39]), .B(y[39]), .CI(c[43]), .S(s[39]), .CO(c[44]));
  reg [39:0] sr = 0;
  always @(posedge K) sr <= s;
  reg [19:0] p = 0;
  integer i;
  // v2: the parity bits read no pin (v1: 20 pin-fed LEs, each needing its own certified LAB set)
  always @(posedge K) for (i = 0; i < 20; i = i + 1) p[i] <= sr[2*i] ^ sr[2*i+1];
  reg q = 0;
  always @(posedge K) q <= ^p ^ A;
  assign Q = q;
endmodule

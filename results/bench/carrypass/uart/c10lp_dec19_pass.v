// #96 carry-pass test, step 3: y = a - 1 (19 bits) as one chain of 21 C10LP_ALU cells (one LE in arithmetic mode each,
// yosys/c10lp_alu_sim.v): a + 0x7FFFF, B tied to 1; pass elements (carry-out = carry-in, mask 16'hF0F0, no data inputs,
// sum unused) at chain index 13 and 15, so no sum of the chain sits at LE13 or LE15 of the chain's first LAB.
module c10lp_dec19_pass(input wire [18:0] a, output wire [18:0] y);
  wire [21:0] c;
  C10LP_ALU #(.MASK(16'h6688), .CHAIN_START(1)) e0 (.A(a[0]), .B(1'b1), .CI(1'b0), .S(y[0]), .CO(c[1]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e1 (.A(a[1]), .B(1'b1), .CI(c[1]), .S(y[1]), .CO(c[2]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e2 (.A(a[2]), .B(1'b1), .CI(c[2]), .S(y[2]), .CO(c[3]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e3 (.A(a[3]), .B(1'b1), .CI(c[3]), .S(y[3]), .CO(c[4]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e4 (.A(a[4]), .B(1'b1), .CI(c[4]), .S(y[4]), .CO(c[5]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e5 (.A(a[5]), .B(1'b1), .CI(c[5]), .S(y[5]), .CO(c[6]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e6 (.A(a[6]), .B(1'b1), .CI(c[6]), .S(y[6]), .CO(c[7]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e7 (.A(a[7]), .B(1'b1), .CI(c[7]), .S(y[7]), .CO(c[8]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e8 (.A(a[8]), .B(1'b1), .CI(c[8]), .S(y[8]), .CO(c[9]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e9 (.A(a[9]), .B(1'b1), .CI(c[9]), .S(y[9]), .CO(c[10]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e10 (.A(a[10]), .B(1'b1), .CI(c[10]), .S(y[10]), .CO(c[11]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e11 (.A(a[11]), .B(1'b1), .CI(c[11]), .S(y[11]), .CO(c[12]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e12 (.A(a[12]), .B(1'b1), .CI(c[12]), .S(y[12]), .CO(c[13]));
  wire ps13;
  (* keep *) C10LP_ALU #(.MASK(16'hF0F0), .CHAIN_START(0)) e13 (.A(1'b0), .B(1'b0), .CI(c[13]), .S(ps13), .CO(c[14]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e14 (.A(a[13]), .B(1'b1), .CI(c[14]), .S(y[13]), .CO(c[15]));
  wire ps15;
  (* keep *) C10LP_ALU #(.MASK(16'hF0F0), .CHAIN_START(0)) e15 (.A(1'b0), .B(1'b0), .CI(c[15]), .S(ps15), .CO(c[16]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e16 (.A(a[14]), .B(1'b1), .CI(c[16]), .S(y[14]), .CO(c[17]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e17 (.A(a[15]), .B(1'b1), .CI(c[17]), .S(y[15]), .CO(c[18]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e18 (.A(a[16]), .B(1'b1), .CI(c[18]), .S(y[16]), .CO(c[19]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e19 (.A(a[17]), .B(1'b1), .CI(c[19]), .S(y[17]), .CO(c[20]));
  C10LP_ALU #(.MASK(16'h96E8), .CHAIN_START(0)) e20 (.A(a[18]), .B(1'b1), .CI(c[20]), .S(y[18]), .CO(c[21]));
endmodule

module ref40b_reg(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [39:0] x = 0, y = 0;
  // v2: two 20-deep shift chains per operand (the v1 40-deep chains put the flow's output miter (40 steps) out of reach)
  always @(posedge K) begin x <= {x[38:20], A ^ C, x[18:0], B ^ C}; y <= {y[38:20], B ^ D, y[18:0], A ^ D}; end
  wire [39:0] s = x + y;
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

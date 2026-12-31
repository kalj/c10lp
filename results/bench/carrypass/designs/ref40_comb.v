module ref40_comb(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg [39:0] x = 0, y = 0;
  always @(posedge K) begin x <= {x[38:0], A ^ C}; y <= {y[38:0], B ^ D}; end
  wire [39:0] s = x + y;
  reg [19:0] p = 0;
  integer i;
  always @(posedge K) for (i = 0; i < 20; i = i + 1) p[i] <= s[2*i] ^ s[2*i+1] ^ (i[0] ? A : B);
  reg q = 0;
  always @(posedge K) q <= ^p;
  assign Q = q;
endmodule

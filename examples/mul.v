// M10 test design: an 8 x 8 unsigned multiply in an embedded multiplier, operands registered from D1..D4 (A..D):
// x = {A, B, C, D, ~A, ~B, ~C, ~D}, y = {D, C, B, A, D, ~C, B, ~A}; D5 = parity of product bits 0..3, registered twice.
module mul(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [7:0] x = 0, y = 0;
  reg r = 0;
  wire [15:0] p = x * y;
  always @(posedge K) begin
    x <= {A, B, C, D, ~A, ~B, ~C, ~D};
    y <= {D, C, B, A, D, ~C, B, ~A};
    r <= ^p[3:0];
    Q <= r;
  end
endmodule

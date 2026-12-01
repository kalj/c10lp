// M10 test design: an 8 x 8 unsigned multiply in an embedded multiplier. D1..D4 (A..D) are registered once (near the
// pins), the operands are 16 distinct functions of those registers, registered (one register per operand bit, as in the
// corpus: no net feeds two multiplier ports); D5 = parity of product bits 0..3, registered twice.
module mul(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg a = 0, b = 0, c = 0, d = 0;
  reg [7:0] x = 0, y = 0;
  reg r = 0;
  wire [15:0] p = x * y;
  always @(posedge K) begin
    {a, b, c, d} <= {A, B, C, D};
    x <= {a, b, c, d, a ^ b, b ^ c, c ^ d, a ^ d};
    y <= {a & b, b & c, c & d, a & d, a | b, b | c, c | d, a ^ c};
    r <= ^p[3:0];
    Q <= r;
  end
endmodule

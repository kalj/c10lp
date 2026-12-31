// #106 test design: a full 512 x 9 ROM (examples/rom512.hex, random words) read by a 9-bit counter; Q = the parity of the
// word, registered: every address bit and every data bit is used.
module rom512(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [8:0] mem [0:511];
  initial $readmemh("examples/rom512.hex", mem);
  reg [8:0] a = 0;
  reg [8:0] q;
  reg x = 0, y = 0, z = 0;
  always @(posedge K) begin
    a <= a + 1;
    q <= mem[a];
    x <= ^q[3:0];
    y <= ^q[7:4] ^ q[8];
    z <= x ^ y;
    Q <= z;
  end
endmodule

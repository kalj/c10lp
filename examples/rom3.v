// M8 test design 3: a 64-word ROM (examples/rom2.hex) read by a free-running 6-bit counter; D5 = bit 0 xor bit 1, registered twice.
module rom3(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [3:0] mem [0:63];
  initial $readmemh("examples/rom2.hex", mem);
  reg [5:0] a = 0;
  reg [3:0] q;
  reg x = 0;
  always @(posedge K) begin
    a <= a + 1;
    q <= mem[a];
    x <= q[0] ^ q[1];
    Q <= x;
  end
endmodule

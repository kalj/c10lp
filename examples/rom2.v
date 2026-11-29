// M8 test design 2: a 256-word ROM (examples/rom2.hex) read by an 8-bit counter enabled by D1 (A); D5 = the xor of
// data bits 0..3 of the word, registered.  More address and data lines than rom.v.
module rom2(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [3:0] mem [0:255];
  initial $readmemh("examples/rom2.hex", mem);
  reg [7:0] a = 0;
  reg [3:0] q;
  reg x = 0;
  always @(posedge K) begin
    if (A) a <= a + 1;
    q <= mem[a];
    x <= ^q;
    Q <= x;
  end
endmodule

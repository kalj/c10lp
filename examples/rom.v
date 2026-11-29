// M8 test design: a 16-word ROM in an M9K (examples/rom.hex), its address registered from D1..D4 (A..D), and
// D5 = bit 0 xor bit 1 of the word, registered twice (four clocks after the inputs change; the second register
// lets the ROM's reader sit near the M9K and the output LE near D5).
module rom(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [7:0] mem [0:15];
  initial $readmemh("examples/rom.hex", mem);
  reg [3:0] a = 0;
  reg [7:0] q;
  reg x = 0;
  always @(posedge K) begin
    a <= {A, B, C, D};
    q <= mem[a];
    x <= q[0] ^ q[1];
    Q <= x;
  end
endmodule

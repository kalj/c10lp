// #106 test design: a 512 x 9 ROM (examples/rom512.hex) read by a 9-bit counter, and Q a function of its word that changes when
// any two data bits are swapped (rom512.v's parity doesn't): each bit is compared with a different counter history.
module rom512b(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [8:0] mem [0:511];
  initial $readmemh("examples/rom512.hex", mem);
  reg [8:0] a = 0;
  reg [8:0] q;
  reg [8:0] s = 9'd0;
  always @(posedge K) begin
    a <= a + 1;
    q <= mem[a];
    s <= {s[7:0], s[8]} ^ q;       // a rotating sum: data bit k enters at position k
    Q <= s[8] & ~s[3];
  end
endmodule

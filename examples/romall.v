// #106, criterion 7 and condition A8: every bit of a 512 x 9 ROM read back on the board, and the block's output at power-up.
// A: a rising edge steps to the next bit (bit 0 to 8 of word 0, then word 1, ...); B: back to word 0, bit 0.
// D5 with C = 0: the selected bit.  C = 1, D = 0: that bit of the block's output before the first clock edge after configuration;
// C = 1, D = 1: of its output before the second edge (the control: word 0 of examples/romall.hex, all ones, so a late capture shows).
module romall(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [8:0] mem [0:511];
  initial $readmemh("examples/romall.hex", mem);
  reg [8:0] a = 0;
  reg [3:0] b = 0;
  reg [8:0] q;                                          // the block's own output register
  reg [8:0] cap1 = 0, cap2 = 9'h0;
  reg s1 = 0, s2 = 0;                                   // the first, the second edge has passed
  reg [2:0] step = 0;
  reg [1:0] back = 0, c = 0, d = 0;
  wire [8:0] v = c[1] ? (d[1] ? cap2 : cap1) : q;
  always @(posedge K) begin
    q <= mem[a];
    s1 <= 1; s2 <= s1;
    if (!s1) cap1 <= q;
    if (s1 & !s2) cap2 <= q;
    step <= {step[1:0], A}; back <= {back[0], B}; c <= {c[0], C}; d <= {d[0], D};
    if (back[1]) begin a <= 0; b <= 0; end
    else if (step[1] & !step[2]) begin
      if (b == 8) begin b <= 0; a <= a + 1; end
      else b <= b + 1;
    end
    Q <= b[3] ? v[8] : v[b[2:0]];
  end
endmodule

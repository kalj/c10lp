// #106: a 512 x 9 RAM on the board: its contents from the configuration, every bit written, and the old word on a read during the write.
// B: back to word 0, bit 0.  A rising edge of A with C = 0: the next bit (bit 0 to 8 of word 0, then word 1, ...); D5: D = 0: the bit of the
// word as the block reads it now, D = 1: of what the block read on the clock edge that last wrote a word.
// A rising edge of A with C = 1: D is taken as bit b of the new word; the ninth writes the word and stays at it, at bit 0.
module ramall(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [8:0] mem [0:511];
  initial $readmemh("examples/ramall.hex", mem);
  reg [8:0] a = 0, sh = 0, old = 0;
  reg [3:0] b = 0;
  reg [8:0] q;                                          // the block's own output register
  reg we = 0, wed = 0;
  reg [2:0] step = 0;
  reg [1:0] back = 0, c = 0, d = 0;
  wire [8:0] v = d[1] ? old : q;
  always @(posedge K) begin
    if (we) mem[a] <= sh;
    q <= mem[a];
    wed <= we; we <= 0;
    if (wed) old <= q;
    step <= {step[1:0], A}; back <= {back[0], B}; c <= {c[0], C}; d <= {d[0], D};
    if (back[1]) begin a <= 0; b <= 0; end
    else if (step[1] & !step[2]) begin
      b <= b == 8 ? 4'd0 : b + 4'd1;
      if (c[1]) begin sh <= {d[1], sh[8:1]}; we <= b == 8; end
      else if (b == 8) a <= a + 1;
    end
    Q <= b[3] ? v[8] : v[b[2:0]];
  end
endmodule

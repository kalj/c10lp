module rf32(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [31:0] r [0:31];
  reg [4:0] wa = 0, ra = 0, rb = 0;
  reg [31:0] d = 1, p, q, s = 0;
  reg we = 0;
  always @(posedge K) begin
    d <= {d[30:0], d[31] ^ d[21] ^ d[1] ^ d[0] ^ A};
    wa <= wa + 1'd1; ra <= {ra[3:0], ~(ra[4] ^ ra[2] ^ B)}; rb <= {rb[3:0], rb[4] ^ C};
    we <= D;
    if (we) r[wa] <= d;
    p <= r[ra]; q <= r[rb];
    s <= {s[30:0], s[31]} ^ (p + q);
    Q <= s[31] ^ s[7];
  end
endmodule

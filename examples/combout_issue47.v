// #47: a registered LE whose combinational output is also the design output (rd89007's LE30)
module combout(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  reg r = 0, s = 0;
  wire w = A ^ B ^ r ^ s;
  always @(posedge K) begin r <= w; s <= r ^ C; end
  assign Q = w;
endmodule

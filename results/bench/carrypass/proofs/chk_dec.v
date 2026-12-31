module chk_dec(input [18:0] a, output ok);
  wire [18:0] y;
  c10lp_dec19_pass u(.a(a), .y(y));
  assign ok = (y == a - 19'd1);
endmodule

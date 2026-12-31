// simulation tops for yosys sim: constant inputs
module t_good(input wire K, output wire Q, output wire Q2);
  uart_loop u(.K(K), .A(1'b0), .B(1'b0), .C(1'b0), .D(1'b0), .Q(Q));
  uart_loop v(.K(K), .A(1'b0), .B(1'b0), .C(1'b0), .D(1'b1), .Q(Q2));
endmodule
module t_bad(input wire K, output wire Q);
  uart_loop u(.K(K), .A(1'b0), .B(1'b1), .C(1'b0), .D(1'b0), .Q(Q));
endmodule
module t_rst(input wire K, output wire Q);
  uart_loop u(.K(K), .A(1'b1), .B(1'b0), .C(1'b0), .D(1'b0), .Q(Q));
endmodule

// F1 (#98) test designs for the $alu -> C10LP_ALU map (tests/test_alu_map.py)
module t_cnt(input clk, input en, output [7:0] q);
    reg [7:0] r = 0; always @(posedge clk) if (en) r <= r + 1; assign q = r;
endmodule
module t_add(input [7:0] a, input [7:0] b, output [8:0] y); assign y = a + b; endmodule
module t_sub(input [7:0] a, input [7:0] b, output [7:0] y); assign y = a - b; endmodule
module t_lt(input [7:0] a, input [7:0] b, output y); assign y = a < b; endmodule
module t_slt(input signed [7:0] a, input signed [7:0] b, output y); assign y = a < b; endmodule
module t_addk(input [11:0] a, output [11:0] y); assign y = a + 12'd1234; endmodule
module t_down(input clk, output [5:0] q);
    reg [5:0] r = 0; always @(posedge clk) r <= r - 1; assign q = r;
endmodule
module t_updown(input clk, input up, output [5:0] q);
    reg [5:0] r = 0; always @(posedge clk) r <= up ? r + 1 : r - 1; assign q = r;
endmodule
module t_addsub(input [7:0] a, input [7:0] b, input s, output [7:0] y); assign y = s ? a - b : a + b; endmodule

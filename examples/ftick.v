// known answers for the test bench (sketch version 2): Q toggles at 48 MHz / 2^8, 2^11, 2^14 or 2^17 (B A = 00, 01, 10, 11); C = 1 holds the counter at 0
module ftick(input K, input A, input B, input C, output Q);
  reg [16:0] n = 0; reg q = 0;
  always @(posedge K) begin n <= C ? 17'd0 : n + 17'd1; q <= B ? (A ? n[16] : n[13]) : (A ? n[10] : n[7]); end
  assign Q = q;
endmodule

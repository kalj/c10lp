// #96 first benchmark: a UART loopback with a pattern check, on the board's ports (K clock, A-D inputs, Q output).
// uart_tx / uart_rx: alexforencich/verilog-uart 1b867e53af738e4a8bc7c839ca2f1c07f40382dc (MIT, Copyright (c) 2014-2017
// Alex Forencich; the licence text is kept in each module below). 8N1, fixed divider: prescale 52 = 48 MHz / (115200 * 8).
//   A  reset (synchronous, active high); a power-on reset of 16 cycles also runs after configuration
//   B  error injection: the loopback line is inverted while B is high (the checker must then report an error)
//   C  clears the sticky error flag
//   D  selects Q: D=0 -> "all bytes so far were right and at least one arrived" (1 = good); D=1 -> bit 3 of the received
//      byte count (a slow square wave: activity)
// The transmitter sends 0, 1, 2, ... back to back; the receiver expects the same sequence.
module uart_loop(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);
  localparam [15:0] PRESCALE = 16'd52;
  reg [3:0] por = 0;
  wire por_done = &por;
  always @(posedge K) if (!por_done) por <= por + 4'd1;
  wire rst = A | !por_done;

  reg [7:0] tx_byte = 0;
  wire tx_ready, txd, rx_valid;
  wire [7:0] rx_byte;
  always @(posedge K) if (rst) tx_byte <= 0; else if (tx_ready) tx_byte <= tx_byte + 8'd1;

  uart_tx #(.DATA_WIDTH(8)) tx (.clk(K), .rst(rst), .s_axis_tdata(tx_byte), .s_axis_tvalid(1'b1), .s_axis_tready(tx_ready),
                                .txd(txd), .busy(), .prescale(PRESCALE));
  uart_rx #(.DATA_WIDTH(8)) rx (.clk(K), .rst(rst), .m_axis_tdata(rx_byte), .m_axis_tvalid(rx_valid), .m_axis_tready(1'b1),
                                .rxd(txd ^ B), .busy(), .overrun_error(), .frame_error(), .prescale(PRESCALE));

  reg [7:0] expect_byte = 0, rx_count = 0;
  reg err = 0, seen = 0;
  always @(posedge K)
    if (rst) begin expect_byte <= 0; rx_count <= 0; err <= 0; seen <= 0; end
    else begin
      if (C) err <= 0;
      if (rx_valid) begin
        if (rx_byte != expect_byte) err <= 1;
        expect_byte <= rx_byte + 8'd1;          // resynchronise on the received byte: one error is reported, not all later ones
        rx_count <= rx_count + 8'd1;
        seen <= 1;
      end
    end
  reg q = 0;
  always @(posedge K) q <= D ? rx_count[3] : (seen & !err);
  assign Q = q;
endmodule

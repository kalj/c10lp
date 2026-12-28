// SPDX-License-Identifier: GPL-3.0-or-later
// F1 (#98): one LE in arithmetic mode, as measured in goal B (docs/RESULTS.md, "Arithmetic mode"): the 16-bit mask M
// with data-d held at 1 gives sum = M[8 + a + 2b + 4cin] and carry-out = M[a + 2b + 4cin] (the d = 0 half).
// A chain-start LE (CHAIN_START = 1) has no carry input: its mask must not depend on cin (Quartus error 14038); CI is
// then left unconnected and read as 0.
module C10LP_ALU #(parameter [15:0] MASK = 16'h0, parameter CHAIN_START = 0) (input A, input B, input CI,
                                                                              output S, output CO);
    wire c = CHAIN_START ? 1'b0 : CI;
    wire [2:0] i = {c, B, A};
    assign S  = MASK[8 + i];
    assign CO = MASK[i];
endmodule

// SPDX-License-Identifier: GPL-3.0-or-later
// F1 (#98): $alu -> a chain of C10LP_ALU cells (one LE in arithmetic mode each; yosys/c10lp_alu_sim.v), applied after
// alumacc. Only when BI and CI are constants (adders, subtractors, counters, comparisons against constants): B's
// inversion and the chain's carry-in are folded into the masks. Otherwise _TECHMAP_FAIL_ (the default gate mapping).
// X (= A ^ B, used by comparisons) is left to ordinary logic.
(* techmap_celltype = "$alu" *)
module _80_c10lp_alu (A, B, CI, BI, X, Y, CO);
    parameter A_SIGNED = 0;
    parameter B_SIGNED = 0;
    parameter A_WIDTH = 1;
    parameter B_WIDTH = 1;
    parameter Y_WIDTH = 1;
    parameter _TECHMAP_CONSTMSK_CI_ = 0;
    parameter _TECHMAP_CONSTVAL_CI_ = 0;
    parameter _TECHMAP_CONSTMSK_BI_ = 0;
    parameter _TECHMAP_CONSTVAL_BI_ = 0;
    input [A_WIDTH-1:0] A;
    input [B_WIDTH-1:0] B;
    input CI, BI;
    output [Y_WIDTH-1:0] X, Y, CO;

    wire _TECHMAP_FAIL_ = !_TECHMAP_CONSTMSK_CI_ || !_TECHMAP_CONSTMSK_BI_ || Y_WIDTH < 2;

    wire [Y_WIDTH-1:0] AA, BB;
    \$pos #(.A_SIGNED(A_SIGNED), .A_WIDTH(A_WIDTH), .Y_WIDTH(Y_WIDTH)) pa (.A(A), .Y(AA));
    \$pos #(.A_SIGNED(B_SIGNED), .A_WIDTH(B_WIDTH), .Y_WIDTH(Y_WIDTH)) pb (.A(B), .Y(BB));
    assign X = AA ^ (_TECHMAP_CONSTVAL_BI_ ? ~BB : BB);

    // the mask: bit i (0..7) is carry-out for (a, b, cin) = i, bit 8 + i the sum; b inverted when BI; a chain start
    // reads its carry-in as the constant CI (so the mask doesn't depend on cin)
    function [15:0] mask(input inv, input start, input ci);
        integer k;
        reg a, b, c;
        begin
            mask = 16'h0;
            for (k = 0; k < 8; k = k + 1) begin
                a = k[0]; b = k[1] ^ inv; c = start ? ci : k[2];
                mask[k] = (a & b) | (c & (a ^ b));
                mask[8 + k] = a ^ b ^ c;
            end
        end
    endfunction

    wire [Y_WIDTH:0] C;
    genvar i;
    generate for (i = 0; i < Y_WIDTH; i = i + 1) begin : le
        C10LP_ALU #(.MASK(mask(_TECHMAP_CONSTVAL_BI_, i == 0, _TECHMAP_CONSTVAL_CI_)), .CHAIN_START(i == 0))
            alu (.A(AA[i]), .B(BB[i]), .CI(i == 0 ? 1'b0 : C[i]), .S(Y[i]), .CO(C[i + 1]));
    end endgenerate
    // logic can't read a carry that the next LE takes (the chain would have to be split): it is that LE's sum ^ a ^ b instead, one LUT (the signed
    // comparison's overflow, PicoRV32, #96).  The last carry leaves through an LE of its own (flow/ynet.py)
    wire [Y_WIDTH-1:0] P = AA ^ (_TECHMAP_CONSTVAL_BI_ ? ~BB : BB) ^ Y;
    assign CO = {C[Y_WIDTH], P[Y_WIDTH-1:1]};
endmodule

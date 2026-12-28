// SPDX-License-Identifier: GPL-3.0-or-later
// F1 (#98): C10LP_ALU as a black box for synthesis (abc9 keeps it); the model is yosys/c10lp_alu_sim.v
(* blackbox *)
module C10LP_ALU #(parameter [15:0] MASK = 16'h0, parameter CHAIN_START = 0) (input A, input B, input CI,
                                                                              output S, output CO);
endmodule

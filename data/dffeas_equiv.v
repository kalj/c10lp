// dffeas for equivalence proofs (flow/snetlist.py): Yosys's cyclone10lp cells_sim.v model has two asynchronous inputs
// (clrn, prn), which proc can't map to one flip-flop. The flow's designs tie prn high; this keeps clrn asynchronous
// and the synchronous enable / clear / load as the model does, and powers up 0 (power_up "low").
module dffeas (output reg q = 1'b0, input d, clk, clrn, prn, ena, asdata, aload, sclr, sload);
  parameter power_up = "dontcare";
  parameter is_wysiwyg = "false";
  always @(posedge clk or negedge clrn)
    if (!clrn) q <= 1'b0;
    else if (ena) q <= sclr ? 1'b0 : (sload ? asdata : d);
endmodule

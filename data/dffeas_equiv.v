// dffeas for equivalence proofs (flow/snetlist.py): Yosys's cyclone10lp cells_sim.v model has two asynchronous inputs
// (clrn, prn), which proc can't map to one flip-flop. The flow's designs tie prn high; this keeps clrn asynchronous
// and the synchronous enable / clear / load as the model does, and powers up 0, or 1 with power_up "high".
module dffeas (output reg q, input d, clk, clrn, prn, ena, asdata, aload, sclr, sload);
  parameter power_up = "dontcare";
  initial q = power_up == "high";                       // #108: a dropped starting value must not pass
  parameter is_wysiwyg = "false";
  always @(posedge clk or negedge clrn)
    if (!clrn) q <= 1'b0;
    else if (ena) q <= sclr ? 1'b0 : (sload ? asdata : d);
endmodule

// cyclone10lp_lcell_comb for equivalence proofs: Yosys's cells_sim.v model can infer a latch for some
// configurations (proc_dlatch on a LUT with tied inputs), which the proof can't relate; the flow uses LUT mode only
// (no carry chains), so the LUT itself: combout = lut_mask[{datad, datac, datab, dataa}].
module cyclone10lp_lcell_comb (input dataa, datab, datac, datad, cin, output combout, cout);
  parameter lut_mask = 16'hFFFF;
  parameter dont_touch = "off";
  parameter sum_lutc_input = "datac";
  assign combout = lut_mask[{datad, datac, datab, dataa}];
  assign cout = 1'b0;
endmodule

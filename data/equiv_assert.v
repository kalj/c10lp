// flow/eqproof.py: a compared point as an assertion, for the base case of the equivalence proof
(* techmap_celltype = "$equiv" *)
module _equiv_assert (input A, B, output Y);
  wire same = A == B;
  assign Y = A;
  \$assert check (.A(same), .EN(1'b1));
endmodule

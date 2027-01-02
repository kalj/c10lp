# checks/joint96: an independent check of a joint source proof (#96)

`jcheck.py circuit.aag rel.json` answers whether the relations in `rel.json` prove that no output of the comparison circuit is ever 1.
It is written from the stated format of the two files only (the docstring of `flow/jointproof.py`), shares no code with the flow, and
puts the question to CaDiCaL directly (`pip install python-sat`), not to ABC.

- Run on PicoRV32's committed circuit and relations (results branch 4929907, `results/picorv32-proof/picorv32_miter.aag.gz` and
  `picorv32_miter_rel.json.gz`): proven, in under two minutes (2 January 2027).
- Controls: `drop=equal:0` and `drop=mux:3` (one relation removed) are no longer proven.

It checks the proof, not how the circuit was made from the source and the netlist.
- A loop among the gates, an undefined signal, or relations that can never all hold are refused (Tycho's review, 2 January).

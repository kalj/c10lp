# PicoRV32: joint proof of source and synthesized netlist (experimental, #96)

The scripts as used on 1 January 2027, kept here because they are not in the flow yet. They expect their input files in a job folder and don't run from here as they are.

- `srcload.py`, `dc.py`, `sec.py`: load the source and the synthesized netlist (out/TOP.json; corrected 2 January: not the decoded one), match them and write one circuit that compares the two.
- `seqeq.py`: the proof. It simulates both sides, proposes relations between their registers, keeps the largest set that is inductive, and then proves the outputs.
- `seqeq_m.py`: the same, but drops a lost definition instead of stopping. Used for the controls.
- `mutseq2.py`, `mutrun2.sh`: controls. Each flips one bit of one LUT, and skips flips that leave the circuit unchanged.
- `whymut.py`, `sat121.py`: check whether a changed LUT entry can be reached, for the controls that were proved equal.
- `seqeq_d.py`: the search as last used; it also writes the relations to `rel.json` (here `rel.json.gz`).
- `jointcheck.py`: the independent checker. It takes the comparison circuit and the relations, and trusts nothing from the search.
- `jcctl.py`: its controls: 16 altered designs and 9 damaged proofs.

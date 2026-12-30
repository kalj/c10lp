# Wrong bits of standard-mode builds, by feature family (#89)

`classify.py` sorts each differing cell of the committed mode-comparison records into a family, from data only: the
records, the feature-bit table exported by `checks/own77/export_bits.py` (branch checks/77), a list of LUT mask
cells, and the record of branches Quartus did not follow. Families and their order are in the script's docstring.

## Limits (stated, not hidden)

- **The records are cut.** Each "core bits differing" line is cut at 200 characters: `modecmp_e2_large.json` states
  2,110 differing bits and lists 533, lowest frames first and our side first. Counts are of the listed cells.
- **No routes.** The records hold no route, so a cell is attributed to every PIP whose code has it, not to the PIP
  the design used. "Certified owner" therefore means "some certified PIP has this bit", not "a certified PIP was
  wrong". Only the unhonoured-branch record (rebuilt later, at another commit) ties cells to a design's route.
- **Hops outside the table.** A hop Quartus is never seen to use has no bits here; the destination rule covers it.

To close these: a record with every differing cell per side and, per design, the FASM PIP list with each branch
marked honoured or not. Then the script's "routing" families split by the PIP actually used.

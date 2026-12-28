# r3-276 CTL=all flags on certified, unvalidated codes: Quartus probes on zen (2026-12-28)

- `probe39_*`: the 39 such flags of chunks 01-05 (cells.json = flagged cells, absolute (frame, row-space)); run as a
  4-switch trial (t4) and the remaining 35 (t35): `tiersample.py --cells ... --builds 6 --pack 5`.
- `probe2_*`: the 21 new ones of chunks 06-11 (t21).
- Verdicts: 'confirmed' with far verdict 'not with the hop (refuted)' or 'in every control (u's)' -> released
  (31 + 16 = 47); anything else (not measured, far side < 2 controls) -> held in out/assoc_hold.json (8 + 5 = 13).
- `flagcheck.py`: the classification (certified / validated / candidate; validating designs' writers of the cell).

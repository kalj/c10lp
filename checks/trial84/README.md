# #84 trial designs: the 293 PIPs of the trial table (out/entry84t_codes.json, published at 4ad33cee, unchanged)

TRIAL, NOT CERTIFIED. With C10LP_ENTRY84T=1 strict mode lets the 293 PIPs by full name at their own positions (certify's "TRIAL #84" verdict, only
where the assembled cells are exactly the table's); every file design.py writes is renamed .refused. Flag off (the default): no change.

- Both states (2 Jan 18:26-18:33, after the last certify.py change): flag off, the strict database is byte-identical to the one master a22f56f's own
  code builds in this worktree, 612,491 strict switches, examples PASS. Flag on: +262 trial PIPs in the strict walk (+348 walk entries, 0 removed),
  612,755 strict switches; the 5 examples certified by construction and proved, none uses a trial PIP.
- Of the 293: 262 added; 7 already certified without the flag (model bits = the table's); 21 not offered by the database generator's tile walk
  (no design can use them); 3 only added after the spelling fix below. All 293 stay in the draw.
- Note on the table (the published file is not changed): 3 PIPs (C4_X25_Y11_N0_I18->R4_X26_Y14_N0_I2, R4_X31_Y22_N0_I29->C4_X32_Y18_N0_I21,
  R4_X35_Y14_N0_I17->C4_X35_Y10_N0_I12) have a bit spelled (byte 0, plane p). Byte 0 is the frame marker; the model spells that row index as
  (byte 252, plane p+1) (routegraph.cell_of, issue #13). Read raw in the corpus builds routing them (7, 14, 27), the byte-252 bit is set in all and
  the byte-0 bit in none (spell3.py). So for these 3 the table's description ("no feature bits in our model") holds only after converting the
  spelling; certify's trial check converts the table to the model's spelling.
- draw.py / draw.json (dae3cf58: all 293 in random order, seed 20270102), COUNTING.md (the counting rules, hashed before the first build; the
  one-PIP-per-design change written before any build), mkdesign.py (the pilot's design per PIP), prefer293.json (C10LP_PREFER = all 293).

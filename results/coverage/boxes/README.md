# Which parts of the die were inside a validation box (Tycho 31 Dec)
**Source:** every strictval result saved on benny: 481 distinct files (copies across worktrees counted once), 80,554 design records. `boxes_all_validations.json` counts the boxes tried and the boxes a design was certified in.

**All validations together** (goal C/D batches, fill, big-design and rim runs, ev1, ev2, …):
- Every one of the 963 LABs was inside a box where a design was certified.
- The thinnest rows are 13–14 and 20–24, with at least 410–457 certified designs covering each LAB.
- The thinnest columns are 1–8, with at least 410–456.

**ev1 + ev2, the edge entry's validations:** certified designs in only 14 boxes.
- The boxes: 1,1,8,4; 9,1,16,4; 17,1,24,4; 25,1,32,4; 33,1,40,4; 1,13,8,16; 9,13,16,16; 17,13,24,16; 9,17,16,20; 17,17,24,20; 1,25,8,28; 9,25,16,28; 17,25,24,28; 25,25,32,28.
- **580 of 963 LABs were never inside one:**
  - rows 5–12 and 21–24 entirely (36 LABs each);
  - X26–40 of rows 13–19 (14 per row);
  - 22 LABs of row 20;
  - X33–40 of rows 25–28 (7 per row).
- **Entry switches with an end in such a LAB: 10,648 of 29,461.** Released switches: 403,860 of 574,759.

**Why:**
- The grid was SV_GRID=8,4, starting at row 1. SV_GRID_Y=1,2 picks only the boxes starting at row 1, 13,20 the ones at 13 and 17, and 25,25 the one at 25. So rows 5–12 and 21–24 were never in a box.
- Boxes at X ≥ 25 in rows 13–20 never placed (see `../outle/`), nor did 33,25,40,28.
- The entry's groups that target LABs in rows 21–23 (C4->LI row 20) or are driven from row 5 (LE_BUFFER->C4 row 1) therefore got few or no uses.
- ev3 adds boxes in rows 21–24 (X9–24) and rows 1–5 (SV_GRID=8,5).

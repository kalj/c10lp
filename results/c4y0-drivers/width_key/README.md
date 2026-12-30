# c4y0-drivers item 1: the class key needs the destination column's frame width (benny, 31 Dec 00:20–00:40)

**Finding.** Of the 348 driver hops whose own code differed from their class code (`../README.md`), 207 differed by
exactly **4 frames**, almost all at destination X12 (89 of 102 hops) and X29 (148 of 229) (`keyfind2.py`).
- The LAB columns' frame widths explain it: 35 frames everywhere except X29 (39), X17 and X33 (60), and X12 and X24
  (followed by the M9K columns, ~330 frames to the next LAB column). With x mod 8 alone, those columns share a class
  with normal ones.
- This matches lib/switchmodel.py, which shifts corner codes by 4 frames at the clock spine (X12, X29).

**Features tried** (`keyfind.py`, `keyfind3.py`), counting hops whose class code then equals their own:

| Added to the key | the 222* | 348 differing | 6,753 agreeing | classes |
|---|---|---|---|---|
| (none) | 0 | 0 | 6,753 | 2,871 |
| **frame width of the destination column** | **222** | **272** | **6,749** | **3,587** |
| widths of x-1 and x | 226 | 293 | 6,748 | 4,543 |
| x mod 16 | 159 | 187 | 6,659 | 4,629 |
| distance to the nearest non-LAB column | 227 | 306 | 6,746 | 6,157 |
| source x mod 8, destination I parity or mod 4, source I mod 4 | 0 | 0 | 6,753 | 2,871 |

\* The hops whose own code passed half B with dual 0. The source row is already in the key (dy).

**On half B** (`c4chk2.py`; same codes, split and controls):

| | First key | Width key |
|---|---|---|
| class code = own code | 6,753 | **7,159** |
| class code differs from own | 348 | 80 |
| two-site classes without a code | 140 | 2 |
| sweep pass / flag / too few | 6,826 / 266 / 12 | **7,189 / 41 / 12** |
| dual 0 / (0, 0.1%] / > 0.1% | 6,860 / 93 / 149 | 7,126 / 48 / 66 |

- Controls: 44/44 sweep seeds flagged; 12/12 dual seeds > 1%.
- **The width key holds on half B.** `entry_candidates.json.gz` here supersedes `../entry_candidates.json.gz`.
- Every hop now carries the verdict of its **own** code on half B (sweep, dual, far cells; "same as class code" where
  they agree). Where the two codes differ, the own code decides nothing; that question goes to Kepler on #74.

| Reason | R4 | C4 |
|---|---|---|
| **in** | **5,031** | **1,979** |
| fewer than 10 half-A uses | 3,005 | 417 |
| far cells | 105 | 4 |
| no class code (two sites) | 2 | 0 |
| fewer than 3 half-B uses | 9 | 2 |
| sweep flag | 34 | 5 |
| dual k > 0 | 63 | 10 |

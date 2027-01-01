# multi-val: 2-3 memories per design (#106 / #96, Tycho 1 Jan ~11:10)

romval with `RV_MULTI=1` in a fresh worktree c10lp-mv106 at research/106-multi **f339b5d**, nextpnr-mv106 (binary ee1851ea in build/ and
build-strict/, the one built for bl7; nextpnr/ identical between 6a62d09 and f339b5d), tables d5fa1acdfe8f410e. C10LP_GOALD=1
C10LP_RAM106=1, `--jobs 14`, benny, 1 Jan 11:15-12:24. Scripts: setup.sh, mv.sh; log driver.log.

| set | settings | from | designs | certified | identical | not compared | false certificates | positions with an identical design |
|---|---|---|---|---|---|---|---|---|
| sanity | RV_RAM RV_NARROW | 860000 | 9 | 9 | 9 | 0 | 0 | — |
| (a) | RV_RAM RV_NARROW RV_COMB | 870000 | 300 | 261 | 261 | 0 | 0 | 6 of 6 |
| (b) | RV_RAM RV_MIX RV_NARROW RV_SHALLOW RV_COMB | 871000 | 300 | 263 | 263 | 0 | 0 | 6 of 6 |
| (c) | ROMs only | 872000 | 300 | 277 | 277 | 0 | 0 | 37 of 37 |

Every certified design is bit-identical to Quartus's build of the same design (`identical`), and every contents control passed.
Records: multi_{sanity,a,b,c}.json.gz.

## Kinds (counts.txt)

Memories per design, and designs where two memories are the same module (so the same size and contents; read from the design's Verilog):

| set | 2 memories | 3 memories | two alike | identical, with two alike |
|---|---|---|---|---|
| (a) all RAM | 213 | 87 | 90 | 86 |
| (b) RAM + ROM | 204 | 96 | 95 | 84 |
| (c) all ROM | 209 | 91 | 92 | 86 |

(b) by kind: RAM+ROM 131, RAM+RAM 73, RAM+RAM+ROM 59, RAM+ROM+ROM 37.

## Refusals by cause (refusals.txt)

| cause | (a) | (b) | (c) |
|---|---|---|---|
| netlist: "RAM pin D*n* is constant: not supported" (the known cause) | 38 | 24 | — |
| a register leaves its LAB region (region widened, no legal place) | — | 12 | 6 |
| nextpnr: "Routing design failed" (in (c) one after "no pin-fed end to narrow") | — | — | 15 |
| nextpnr place / route, other | 1 | 1 | 2 |
| total | 39 | 37 | 23 |

## Blocks used: Quartus's file against the record (blocks.py, blocks_{a,b,c}.log)

30 certified designs drawn per set (seeded). Every M9K position is read with `m9kblock.read(..., ram=True)` in Quartus's forced build
and in ours:

- (a) 30/30: the number of used blocks = the record's `memories`, and ours uses the same blocks with the same layout and mode.
  65 blocks, all 18x512 "dual old".
- (b) 30/30 the same. 42 blocks 36x256 "dual old" + 29 blocks 18x512 ROM; 11 of the 30 have 3 memories.
- (c) 30/30 the same. 69 blocks 18x512 ROM.

Each block reports one "problem", the same in both files: the block's routing cells, which read() names only when it is given the owned set.

## Evidence table (entry106ram_seen_multi.json, m9kused_a.log)

`m9kused.py --ram --table` in a scratch copy (git archive of the worktree + links to the designs' files), over set (a):
- 261 identical RAM designs, 0 left out, all 6 positions.
- 593 of 1,934 RAM entry switches used, and 2,355 port codes.
- m9kused counts every ready position whose block is used, so a design's 2nd and 3rd memories count too.

Set (b) is not in the table. m9kused --ram leaves out 179 of its 263 identical designs.
- Their files are fine: they compare identical again, and the decoded sha matches.
- Each has a ROM block at a ready position. `ram_ports()` reads its ports as a RAM's and finds problems: RAM+ROM 120, RAM+RAM+ROM 31,
  RAM+ROM+ROM 28.
- The other 84 are counted: 65 RAM+RAM, and 19 RAM+RAM+ROM whose ROM is outside the ready positions.
- `--table` refuses when any design is left out, so there is no (b) table. This is a limit of the tool, not a problem of the designs.

Set (c) has no RAM.

## Set (b) with m9kused at 48628dd (entry106ram_seen_multi_b.json, m9kused_b.log, m9kused_ab.log)

Tycho fixed m9kused at research/106-ram 48628dd: a ROM beside the RAMs is skipped (told apart by the block's mode), instead of failing
the design. Its mapping/m9kused.py and flow/m9kdecode.py were put into the same scratch copy; nothing else changed.
- (b) alone: 263 identical RAM designs, 0 left out. All are 16-256 words; 526 of 1,934 RAM entry switches used, 1,803 port codes.
  `--table` still refuses, because it needs a 512-word design.
- (a) and (b) together, `--table`: 524 designs, 0 left out, 6 positions for 512 words and 6 for 16-256 words; 614 of 1,934 switches
  used, 2,426 port codes. This is entry106ram_seen_multi_b.json, so it covers (a) as well.

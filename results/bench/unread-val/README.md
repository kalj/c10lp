# unread-val: RAMs with data bits that nothing reads (#106, Tycho 1 Jan ~12:20)

romval with `RV_RAM=1 RV_UNREAD=1` in a fresh worktree c10lp-uv106 at research/106-multi **f059757** ("RAM: logic that only fed unread
data bits goes too"). nextpnr-uv106 is a copy of nextpnr-mv106: nextpnr/ is unchanged since f339b5d, binary ee1851ea in build/ and
build-strict/. Tables 7f590a408d0a8da6, chipdb 5be264cb493fa4f0. C10LP_GOALD=1 C10LP_RAM106=1, `--jobs 14`, benny, 1 Jan 12:25-13:03.
Scripts: setup.sh, uv.sh; log driver.log.

| set | settings (+ RV_RAM RV_UNREAD) | from | designs | certified | identical | not compared | false certificates | positions |
|---|---|---|---|---|---|---|---|---|
| sanity | RV_NARROW RV_SHALLOW RV_COMB | 880000 | 9 | 9 | 9 | 0 | 0 | 6 of 6 |
| (a) | RV_NARROW RV_COMB | 882000 | 200 | 196 | 196 | 0 | 0 | 6 of 6 |
| (b) | RV_NARROW RV_SHALLOW RV_COMB | 883000 | 200 | 192 | 192 | 0 | 0 | 6 of 6 |
| (c) | RV_MULTI RV_NARROW RV_SHALLOW RV_COMB | 884000 | 200 | 190 | 189 | 1 | 0 | 6 of 6 |

Records: unread_{sanity,a,b,c}.json.gz. (c) has 134 designs with 2 memories and 66 with 3.

**Refusals** (counts.txt): all are the known netlist cause "RAM pin D*n* is constant: not supported": (a) 4, (b) 8, (c) 10.

**The one not compared: rv884035** (X13_Y10, set (c); reported to Tycho at once).
- It was certified, with 313 of 314 branches honoured.
- Memories: 256x6, 256x6 (the same module) and 64x4. The module's read bits 1 and 2 are unread.
- The unhonoured branch (ycheck_rv884035_unhonoured.json): our net r_pt56 runs to the X13_Y9 block's write-enable line (into
  M4K_LEFT_CONTROL_INPUT I11). On that path Quartus's RCF names the signal `altsyncram:u2|...|q_b[0]`.
- 7 core bits differ. The record and driver.log give the count only; the bits themselves (decoded bitstream content) stay on benny.
- The design's files are kept on benny.

## Evidence table (entry106ram_seen_unread.json, m9kused_abc.log)

`m9kused.py --ram --table` over (a), (b) and (c), in a scratch copy: git archive of the worktree, links to the designs' files, and
mapping/m9kused.py + flow/m9kdecode.py from research/106-ram 48628dd (a ROM beside the RAMs is skipped; the only difference from
f059757's m9kused is that fix).
- 577 identical RAM designs, 0 left out.
- Positions: 512 words at 6, 16-256 words at 6.
- 528 of 1,048 RAM entry switches used, and 2,148 port codes.

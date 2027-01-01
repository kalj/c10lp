# RAM in a memory block (#106): records from the coordinator's machine, 1 Jan 2027

- `validation/`: romval.py records (`RV_RAM=1`; refusal texts cut to the last line). `ramreal1`, `ramcomb1`, `ramcomb2`, `ramcombn2` (512 words) and
  `shal1`, `shal2` (16 to 256 words) are the 77 designs behind `out/entry106ram_seen.json` (`mapping/m9kused.py --ram --table` compares the files again).
  `gate1`, `gate2`, `final2` ran with `RV_GATED=1`: no trial switch, so only positions in that table are accepted. `final2` is with the c5 X13 entry.
- `board/`: `hwtests/romalltest.py ram:ramall` (`examples/ramall.v`), the file certified and identical to Quartus's build except the RCF-mode bit.
  18,432 of 18,432 bits right: contents from the configuration, the old word read on the writing edge, the new contents, a new load. Control: 2,273 bits
  differ between old and new contents. The all-zero design before and after: D5 low.
- The worker's validation is in `results/bench/ram-val`, `ram-narrow-val`, `ram-comb-val`, `ram-small-val`; the switches' evidence in `results/bench/ram-in`.

# Two builds with the same top name at once in one checkout (31 Dec, benny)

**Why:** design.py and flow/ycheck.py write out/<top>.* and out/ypnr_<top>.*. Two designs with the same top name running at once in one checkout can therefore check one build's verdict against the other's bitstream.
- Found on 31 Dec: m5 and c0 seed 520048 (both rd520048) overlapped in c10lp-m33. The m5 run reported "cross-check DIFFERENT, 4,526 core bits".
- Its saved files, rechecked alone with flow/ycheck.py --timing --fresh, are identical except the RCF-mode bit.
- design.py now refuses a second build of the same top in one checkout (master cc2fd11).

## Check over all of benny's batches

- **Scope:** every checkout's out/sv/<batch>/ directory, i.e. 1,755 design records with res files plus the older batches without them (goald_*, filler, bl2, ev1, ev2r, r3-303, ...).
- **Same top name in two batches of one checkout:** 399 pairs (bl2 30, ev2r 300, r3-303 4, ev1 1, today's batches 64).
- **Timing:**
  - Batches with res files: each design's span from its recorded seconds and last file time.
  - Older batches: the spans of their batch directories, and per design for the close cases.
- **Overlapping: 2, both from 31 Dec, both rerun alone:**
  - c10lp-m33 rd520048 (m5 / c0 520048, 8 x 3 boxes, master 33d2df8): the false alarm above. Rerun alone: certified, IDENTICAL.
  - c10lp-cf12 rd520031 (a6 m5 / c0 520031, research/100-bench a665c92): both reported certified and identical, but the overlap had crossed their records (the regions were swapped).
    - Rerun alone: m5 in 37,1,40,3 and c0 in 1,4,4,6, both certified and IDENTICAL.
    - The alone runs are the records. No pushed file had the crossed regions.
- **Older batches: no overlap.**
  - bl2: the bl2b reruns (09:41-09:42) ran after the big / wd batches (08:17-09:32).
  - ev2r: res_A ended 11 s before res_B began, res_A2 4 s before res_B2.
  - r3-303: r3303 and r3303b overlapped in time but share no top; the rerun came after both.
  - ev1: fc_rebuild ran after b1_low.

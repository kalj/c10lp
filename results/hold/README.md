# Quartus warning 170086 ("routing constraint removed ... internal hold time guarantees") on M9K inputs (1 Jan 2027)

No bitstreams, RCF files or decoded bits here. Route names are wire names, as in the RCF. All timing is from quartus_sta on copies of
finished ycheck work dirs, with clock K at 20.833 ns (as ycheck's timing check), at the three corners. The ic delay is the
interconnect from the register's q to the block input.

## Step 1: count
- 170086 appears in 2 of 99,569 fit reports: rv884035 (uv106) and rv820440 (ram106).
- Both are the write enable (PORTAWE) of the M9K at X13_Y9.
- Over the ycheck RCFs there are 76,709 branches into M9K ports (m9k_branches.json, local). Dropped per port: PORTAWE 2 of 2,976; A address 0 of 32,204; B address 0 of 21,998; data in 0 of 15,421; CLK0 0 of 4,110. See we_shapes.txt.

## Step 2: STA on 22 designs (sta22_summary.txt)
- All 399 register -> M9K-register hold results are positive.
- Smallest slack per input: B address +0.140, A address +0.146, data in +0.152, write enable +0.309 ns. All are at the Fast 1200mV 0C corner.
- For a write enable fed by a register on K, the fast-corner hold slack = ic + 0.003 ns.

## Write-enable branches (we_registered.txt, we_reg_ic.txt)
- 1,764 branches have a register on K as source: 1,263 one-R4 kept, 1 one-R4 dropped, 499 other shapes kept, 1 other dropped.
- 1,212 are pin- or LUT-driven, all kept.
- STA on all 1,163 designs with a registered one-R4 WE (fast corner):
  - kept ic: min 0.284, 5% 0.302, median 1.245 ns
  - no kept route between 0.35 and 0.50

## Our dropped routes' delay (pin-driven twins)
The twins rv871194 and rv871128 use the same wires from a LUT driven by a pin (no hold relation). Measured ic:
- LE_BUFFER X8Y9 I10 -> R4 X9Y9 I3 -> LI X13Y9 I18 -> control I11: 0.224 (fast) / 0.430 (slow 0C) / 0.480 (slow 85C)
- LE_BUFFER X9Y9 I11 -> same wires: 0.228 / 0.441 / 0.493

## Step 3: direct test (direct_test.json, scripts/holdtest.py + analyse.py)
Method (lib/rcfforce's): in a copy of a finished ycheck project, replace the WE register's PORTAWE branch in Quartus's back-annotated RCF
and refit. For "moved" cases the register is also moved to the route's LE. "solo" keeps only the WE branch, and Quartus routes the
register's other fan-outs. Then check for 170086, back-annotate (is the branch exactly the route?) and run STA.

**Dropped with 170086** (Quartus rerouted, replacement ic 0.32-0.44):
- rv884035's route from a register at X8Y9, single WE branch on the R4: rv884035 (twice), rv871068, rv820014, rv860004, rv870204.
- rv820440's route from X9Y9 I11: rv820002, rv883014, rv820194.
- X9Y10 I11 -> R4 X9Y10 I3 -> LI X13Y10 I18 -> I11: rv870193.

**Kept:**
- X9Y9 I11 -> R4 X9Y9 I3 -> LI X13Y9 I18 -> I11, ic 0.256: rv883128 and rv820440 (solo). In both, the same R4 also carries another of the register's fan-outs (an LI at X11/X12 Y9), which raises the ic from 0.228 to 0.256.
- X8Y10 I10 -> R4 X9Y10 I3 -> LI X13Y10 I18 -> I11: ic 0.248.
- X25 rows 9-10 from X20/X21 over R4 X21 I3 -> LI I18: ic 0.300, 0.302, 0.307.

**Not a hold test** (the route is illegal, or my first method was at fault):
- 170085 "cannot route": R4 X9Y11 I3 -> LI X13Y11 I18 (both LEs); X20/X21 Y11 -> R4 X21Y11 I3 -> LI X25Y11 I18.
- 170090 (clock): X20Y9 I10 -> R4 X21Y9 I3.
- 170093: rv820440 with only the WE branch replaced; two LE outputs were used. Redone as solo (kept above).

## Reading
- Quartus's choice follows the ic delay, not the wire names or the position. The same wires (X9Y9 I11 -> R4 X9Y9 I3 -> LI X13Y9 I18 -> I11) are dropped at ic 0.228 (the R4 carries only the WE) and kept at 0.256 (the R4 also feeds another LI).
- Threshold, fast-corner ic: above 0.228 (largest dropped) and at most 0.248 (smallest kept). That is hold slack about +0.23 dropped, +0.25 kept.
- No negative slack in Quartus's model anywhere. This is a fitter margin, not a violation shown by STA.
- fast_we_routes.txt lists every WE route measured below 0.30 ns: source LE output -> wires -> control input, ic range, kept/dropped, designs.
- Limits:
  - ic of a forced route can only be read when kept, or from a pin-driven twin. rv870193's dropped route (Y10, from X9) has no ic.
  - Only X13 and X25, rows 9-11, write enable on control inputs I9/I11.

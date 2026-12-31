# Designs still refused after the 4062e7f reruns (research/100-bench)

From the reruns of 31 Dec (127 designs refused in m5 / c0 / g4b / g4b2, each rerun with its batch's settings on 4062e7f): 99 certified, all identical to Quartus's build, 0 false certificates. These are two of the groups that stay refused.

## Over 600 connections: placement (`placement_over600.txt`)

- 14 designs (m5 11, c0 3), all refused by nextpnr's placer: "Unable to find legal placement for cell ... after N attempts".
- Each design gets a 4 x 3 LAB region (`SV_GRID=4,3`): 12 LABs, 192 LEs.
- **9 of the 14 need more LUTs than the region has** (196-216 LUT4 for 192 LEs).
- The other 5 fill it to 93-99% (178-190 LUT4).
- So these refusals come from the size of the batch's region, not from routing or the router1 cap.
- The file lists each design's connections, cell counts, regions tried and the last lines of the nextpnr log of the last region tried.

## Netlist step: pin-fed carry chains (`pinfed_netlist.txt`)

- 9 designs (m5 8, g4b2 1).
- None says "no output-LE candidate" any more.
- All say "carry chain from leN: its pin-fed members share no reachable LAB".

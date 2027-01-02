# Trial designs with the 293-PIP trial table: how results are counted (written 2 Jan ~17:25, with the draw, before any design is made)

Conditions (Tycho, Kepler): every PIP of the table, by full name (no class keys); the draw (draw.json) fixes the order and the groups before any design.

Per design (make design's flow, flow/design.py --strict, C10LP_ENTRY84T=1, C10LP_PREFER = all 293 PIPs, placement region near the group's PIPs; Quartus cross-check ycheck --timing --fresh):
- identical: RCF errors 0, every branch honoured, core bits equal except the RCF-mode bit (ycheck's exact rule);
- different: honoured, but bits differ;
- routing not honoured: RCF errors or unhonoured branches. Not a comparison: counted as not checked, never as identical, and listed;
- no route: nextpnr / the flow stopped before a bitstream (listed with the reason).

Per trial PIP:
- used, bits its own: the design's route uses it, and no other routed PIP of the design has one of its feature bits (model bits of every other routed PIP, as the assembler writes them);
- used, a bit shared: used, but another routed PIP has one of its bits (counted apart; the design's verdict does not count for the PIP);
- no design in 3 attempts: no design of its group or its 2 later attempts uses it.
- A PIP counts for "identical" only from a design that is identical and where its bits are its own.
- A different design counts against every trial PIP in it (used, own bits or shared) until the difference is attributed by name to something else (another PIP, with the evidence). No replacement by a new seed.
- Reported per kind: C4->R4, R4->C4, R4->R4, R4->LOCAL_INTERCONNECT.

Control (condition 4): in 10 designs that come out identical, one trial PIP's feature bits changed by one bit (5 with a bit missing, 5 with one bit too many, the bit drawn with seed 20270102), the design assembled again and compared with the same Quartus build: all 10 must be reported different.

First step: 20 designs (the first 20 groups), to see how many use their PIPs; a change of the group size afterwards is written here, the draw's order stays.
Files are renamed .refused by design.py when the trial flag is on (TRIAL, NOT CERTIFIED): none is to be loaded. Nothing here is a certificate or a table entry.

## Change before the first build (2 Jan ~17:55): one trial PIP per design in the pilot
A design here (make design's template: ports K, A..D, Q) has one placement region for its logic and one for its output LE, so it can't be steered near 4 PIPs scattered over the die. The pilot's 20 designs target one PIP each: the first 20 PIPs of the draw's order (draw.json, unchanged), logic region = the LAB at the source wire's coordinates, output LE region = the LAB at the target wire's coordinates (a block column moves the box one column right), design = examples/cnt4.v under a new module name per design (t84_NNN). The draw's order stays; groups of 4 in draw.json are no longer used as design groups. Every trial PIP a design routes through is counted for that design, targeted or not.

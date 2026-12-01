Update from the 10CL016 (EP4CE15 die) side: small Verilog designs now go to a working bitstream with no Quartus at all.

**1. Verilog → Yosys → nextpnr → our assembler.**
`make design V=my.v TOP=top` synthesises with Yosys, places and routes with nextpnr-himbaechel and assembles the
bitstream. nextpnr uses a `c10lp` uarch whose chip database is generated from our models. Supported so far:
- LUT logic;
- registers with clock enable and asynchronous or synchronous clear;
- the Vidor's D1..D4 as inputs and D5 as the output;
- a ROM of up to 512 × 4 in an M9K (`$readmemh`);
- an 8 × 8 multiply in an embedded multiplier.

Twelve designs have run on the board. Among them are a combination lock (24/24 steps), the ROM (16/16 addresses) and
the multiply (16/16 input combinations).

The routing model now covers LAB lines, R4 and C4 wires with their drivers, taps and corner turns, and R24/C16 long
wires. It also covers the global clock over every LAB-clock region, the pin paths, and the M9K and multiplier ports.

**2. The empty baseline without Quartus.**
Until now, one Quartus compile of an empty design was the starting point for every bitstream. That file is now
generated:
- Rules explain 96.6% of its core cells: a per-LAB pattern, the M9K, multiplier and clock-spine columns, and I/O-tile
  cells keyed by slot class and pin function.
- A committed defaults table holds the rest as bit positions of unknown meaning: 855 core cells and the periphery
  frames. This is how Project Trellis's base configs and X-Ray's required features work.
- The result is byte-identical to Quartus's build, checked against its SHA-256 on every run.

The table is derived only from RBF files; no Quartus binaries or databases are read.

**3. How reliable.**
In the latest runs, fresh random register networks came out bit-exact against Quartus's build of the same placement
and routing on the first build: 120/120 small ones (3-8 registers) and 23/30 bigger ones (10-37 registers). When the
cross-check is run, Quartus fits our netlist with our placement and routing forced, and the two files must be equal.
A correction loop learns from each mismatch.

Without Quartus, though, a user can't tell which file is right. So that is the next step: a flow that certifies a file
from the evidence behind every bit it sets, or refuses it.
- A first version grades each routing hop by its source: die-wide rules, tables learnt with strict evidence, or hops
  verified in exact designs.
- The evidence comes from about 12,600 Quartus corpus builds. A table key counts when it was used at 3 or more
  positions and never contradicted.
- So far it has certified no wrong design, but it refuses many good ones. It is a statistical grade, not a proof: one
  wrong hop had a key with clean evidence.
- The plan follows IceStorm and Trellis: a decoder that lists unexplained bits, a decompile-and-prove-equivalent check
  against the Yosys netlist, and exhaustive per-mux enumeration with the RCF oracle instead of corpus statistics.

Code and the full record are in [kalj/c10lp](https://github.com/kalj/c10lp): `make baseline`, `make design`,
`flow/certify.py`, `STATUS.md`, `RESEARCH_LOG.md`. The derived tables ship in the repo, so a fresh clone builds designs
with neither Quartus nor the corpus. I checked that the clone's output is byte-identical to a local build.

Since the 10CL006 is the EP4CE6 die, most of this should carry over to your chip. I'm happy to try it there if that's
useful.

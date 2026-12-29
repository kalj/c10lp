# Static bit ownership of the feature-bit table (#77)

## Question

#77 asks that every set bit of a Quartus bitstream be explained by one feature. That needs bitstreams. This check
asks the part that needs none: **is the table itself consistent about who owns each bit?** A bit sits in one mux.
If the table gives it to PIPs of two different muxes, one of those codes is wrong, whatever any bitstream says.

## Input

`export_bits.py` dumps, for every PIP Quartus is seen to use, the bits the switch model gives it and its status
(one JSON line each). That dump is the object under test. `own_static.py` reads it and imports nothing from the
main flow.

## Rules

| Rule | Level | Statement |
|---|---|---|
| S1 shared-bit | error if two destinations have a certified PIP on the bit; else a note | one bit is a feature bit of PIPs into two different destination wires |
| S2 same-code | error if two are certified; warning if one | two PIPs from different sources into one destination with exactly the same bits |
| S3 contained | counted | a PIP's bits are a proper subset of a sibling's |
| S4 odd-count | warning | a PIP's number of bits differs from at least 90% of the PIPs with its signature (>= 20 positions) |

## What it cannot see

A class-carried code that lacks a far bit at one position (the 21 flaws of #102) looks exactly like its class
everywhere, so no static rule on the table flags it: of the 21, S4 flags none. That needs the bitstream side
(below). S1 does catch the opposite error: a code that claims a bit belonging to a neighbour on the same path.

## Results at master 5300c2f (`findings_5300c2f.json`)

1,151,246 PIPs seen used; 620,990 have bits (482,775 certified); 519,956 distinct bits; 94,526 muxes.

| Rule | Count |
|---|---|
| S1, two certified destinations (**error**) | 13 bits |
| S1, one certified destination (note) | 3,452 bits |
| S1, none certified | 846 bits |
| S2, two certified | 0 |
| S2, one certified (warning) | 32 groups |
| S2, none certified | 293 groups |
| S3 contained in a sibling | 109,857 PIPs (88,430 certified) |
| S4 odd count (warning) | 447 PIPs (228 certified: 212 inside, 16 at the rim) |

## Next step (needs Tycho: bitstreams are not committed)

`own_design.py` (not written yet): per design, the PIP list and the list of set routing bits; every set bit owned
by exactly one PIP that is on, every bit of every PIP that is on set. Run over Quartus builds this gives #77's
unknown bits per build from a second implementation; run over the probe builds of the 21 flaws it must report the
missing far bit of each (the control).

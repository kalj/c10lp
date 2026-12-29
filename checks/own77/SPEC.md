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

## The bitstream side: `own_design.py`

Karl's decision (2026-12-29): set-bit lists of Quartus builds stay off GitHub. So this part runs where the builds
are (benny), on a builds file in the format of the docstring, and only its findings file comes back.

| Check | Statement |
|---|---|
| D1 missing | a bit of an on-PIP's code is not set in the build |
| D2 unowned | a set bit is in no on-PIP's code; split into "owned in the table by a PIP that is off" and "in nobody's code"; builds with uncoded PIPs are marked, since unowned bits are expected there |
| D3 double | a set bit is in the codes of two on-PIPs into different destinations |
| A1 candidate missing bit | over all builds: a bit set and unowned in n >= 3 builds with PIP p and in no build without p ("n of m builds with p") |
| A2 shared-bit verdict | for each bit the table gives to two destinations: in builds with exactly one side on, is it set? |

Controls (`test_own_design.py`, synthetic builds): clean builds report nothing; a cleared code bit (D1); a stray
bit (D2, nobody); a bit of an off PIP (D2, off-owner); a PIP that carries a far bit its code lacks in 4 of its 5
builds (A1 names PIP and bit); the same bit also set without the PIP (no candidate); a bit given to two
destinations (A2 shows it set with the true owner alone and clear with the other; the wrong claim also shows as D1).

How to run (benny):

    C10LP_GOALD=1 python3 checks/own77/export_bits.py /tmp/bits.jsonl.gz      # the table at the commit in use
    python3 checks/own77/own_design.py /tmp/bits.jsonl.gz BUILDS.jsonl.gz --out findings.json

What comes back to the issue: `findings.json` (counts, PIP names, bit positions, per-build totals; no bit lists
of builds). Two inputs, kept apart: the corpus sample (about 500 builds), and the probe builds of the 21 flaws
with their controls. The second is the checker's real control: A1 must name each flaw's PIP with its missing far
bits. If it names fewer than 21, the difference is the finding.

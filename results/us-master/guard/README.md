# Release guard for wires read as "clean: u has no certified driver" (1 Jan 2027, Kepler / Tycho)

A far bit of a u's reading on these wires went with a driver of u that had no feature bits in our model. That is harmless while no driver of u is certified. If one becomes certified, its feature bits must contain the far bits that were set with it in every probe build. Otherwise that driver must not be released at that position.

## Files
- **wires.json:** the 200 guarded wires u (names), with their PIPs, sources (us602: 193 PIPs; us978 w1-w3: 27, o1-o3 to follow; 6 PIPs in both) and the drivers seen. No bits.
- **guard.py:** the check. It needs guard_u.json, which holds the far-bit positions per wire and per driver seen (set in all / none / some of its builds). That file stays with the worker, because bit positions don't go on GitHub.

## Use, at each table batch (run by the worker)
    cd <worktree of the new table> && C10LP_GOALD=1 python3 guard.py guard_u.json NEW_strict.json [OLD_strict.json]
- The script prints each newly certified driver x->u on a guarded u, with ok / not ok and the reason:
  - ok: far bits in its feature bits.
  - not ok: N far bits set with this driver are missing from its feature bits.
  - not ok: driver not seen in the probes (it needs a probe first).
- A driver whose far bits were set in none of its builds needs no bits.

## Control
`guard.py guard_u.json --selftest` runs on every recorded (u, driver) with far bits set always, 316 cases:
- complete feature bits → ok
- one far bit removed → not ok
- an unseen driver → not ok

Result on 1 Jan: 0 failures.

## Checked on master 1895d23
0 of the 200 wires has a certified driver (run against the full strict table, no old table).

## The data behind it
- Per driver and far bit, the bits are all-or-nothing across that driver's builds: 232 driver records with all far bits always set, 78 with some always and the rest never, 0 mixed.

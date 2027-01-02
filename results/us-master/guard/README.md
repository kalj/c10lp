# Release guard for wires read as "clean: u has no certified driver" (1 Jan 2027, Kepler / Tycho)

A far bit of a u's reading on these wires went with a driver of u that had no feature bits in our model. That is harmless while no driver of u is certified. If one becomes certified, its feature bits must contain the far bits that were set with it in every probe build. Otherwise that driver must not be released at that position.

## Files
- **wires.json:** the 237 guarded wires u (names), with their PIPs, sources (us602: 193 PIPs; us978: 84, of them w1-w3 27 and o1-o3 57; a few PIPs in both) and the drivers seen. No bits. (Was 200 wires before o1-o3, 2 Jan 01:2x.)
- **guard.py:** the check. It needs guard_u.json, which holds the far-bit positions per wire and per driver seen (set in all / none / some of its builds). That file stays with the worker, because bit positions don't go on GitHub.

## Use, at each table batch (run by the worker)
    cd <worktree of the new table> && C10LP_GOALD=1 python3 guard.py guard_u.json NEW_strict.json [OLD_strict.json]
- The script prints each newly certified driver x->u on a guarded u, with ok / not ok and the reason:
  - ok: far bits in its feature bits.
  - not ok: N far bits set with this driver are missing from its feature bits.
  - not ok: driver not seen in the probes (it needs a probe first).
- A driver whose far bits were set in none of its builds needs no bits.

## Control
`guard.py guard_u.json --selftest` runs on every recorded (u, driver) with far bits set always, 432 cases since o1-o3 (316 before):
- complete feature bits → ok
- one far bit removed → not ok
- an unseen driver → not ok

Result on 1 Jan: 0 failures.

## Checked on master 1895d23
0 of the 237 wires has a certified driver (and 0 of the first 200) (run against the full strict table, no old table).

## The data behind it
- Per driver and far bit, the bits are all-or-nothing across that driver's builds: 297 driver records with all far bits always set, 135 with some always and the rest never, 0 mixed (since o1-o3; 232 / 78 / 0 before).

## Against the #56-on table (2 Jan 2027, ~02:57)
origin/research/56-default e82739b, fresh worktree (c10lp-g56, copy.txt inputs), C10LP_GOALD=1 with C10LP_ENTRY56 unset (on by default there). The strict PIP list from flow/sdecode.py build has 612,491 PIPs (611,984 LAB PIPs + 507 from pin paths), as expected.
- Compared with master 1895d23's list here (602,727): 9,765 only in the #56-on list, and 1 only in master's: R4_X35_Y20_N0_I9->LOCAL_INTERCONNECT_X38_Y20_N0_I34.
- Guard: selftest 432 (u, driver) cases, 0 failures. 237 guarded wires; certified drivers on them, in the new list and against master's: 0; not ok: 0. No wire leaves the guard list.

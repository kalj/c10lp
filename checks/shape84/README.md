# checks/shape84: a class border from the wires' shapes (#84)

Question (Tycho, #84, 1 Jan 2027): can a key read from the wires alone say where a code can't be carried from one
position to another? No builds and no bitstream: the inputs are `out/goald_exists.json`, the accepted class codes and
the probe records.

`shape.py`: for a wire, where it really taps LABs (from the list of switches that exist), and what lies under it and
one step beyond: LAB (L), memory column (M), multiplier column (D), die edge (E), the hole (H), a clock spine (P).
The key of a switch is its turn, both wires' shapes, x mod 8 and y mod 4.

`test_shape.py`: run from anywhere; see its head. Result on master 1895d23 (1 Jan 2027):

| Test | Result |
|---|---|
| keys whose classes have different accepted codes | 4 of 101,770 (all LE_BUFFER -> C4 I12, row Y2 against rows 6, 10, ...) |
| leave one class out | right 250,617, wrong 42, no other class with the key 256,881 |
| r3-288's wrong switches sharing a key with a right one | 0 of 64 |
| the three standing flaws (FLAWS.md) | two separated from their siblings; `LE_BUFFER_X5_Y10 -> LOCAL_INTERCONNECT_X4_Y10` is not (13 positions at X20 / X36 share its key) |

Without x mod 8 and y mod 4 the key fails (2,251 keys mix codes): the shapes alone are not a class border.
Two causes of different codes had to be put in by hand: the clock spine next to a vertical wire, and the die edge
next to one. That is a warning: the key knows only the causes already found.

# Hold part 3: the 76 unmeasured one-wire WE routes (results/hold/we_routes_todo.json, 1b3d163)

- Method: as part 2 (hold-run/test/holdtest.py). A register on K is moved to the route's LE, only the WE branch is fixed in Quartus's back-annotated RCF, then refit, 170086 check, fresh back-annotation and STA (fast-corner ic).
- For 3 routes no build had shown the line -> control hop (X13_Y9 line 29 and one more). For these the control input was taken as I11 (cases_p3_routes_only.json, "ctl_guessed").

**Result for the 76: 74 kept, 2 dropped, 0 illegal.**
- **Kept:** every kept route was alone on its wires. Fast-corner ic 0.289-0.338, median 0.31.
- **Dropped (170086):**
  - LE_BUFFER X8Y9 I31 -> R4 X9Y9 I15 -> LI X13Y9 I29 -> control I11
  - LE_BUFFER X9Y9 I30 -> R4 X9Y9 I15 -> LI X13Y9 I29 -> control I11
  - Both follow the line-18 pattern: from X8/X9 into R4 X9 running to X13.
  - X13_Y9 line 29 thus has no kept route.
- **Congestion on the first base:** 8 routes first failed with 170090 ("constraints ... seem to be causing unresolvable routing congestion ... removed", at 0% usage). A wire of the route was already used by another constrained net in that base design.
  - Retried on two base designs whose RCF uses neither the wire nor the line: all 16 attempts kept (ic 0.290-0.334).
  - They count as kept. line_tests.json has both attempts ("attempt").

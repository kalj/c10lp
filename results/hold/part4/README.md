# Hold part 4: 24 two-wire WE routes (results/hold/we_routes_two.json, 0a66f6d; Kepler)

- Method: as parts 2-3. A register on K is moved to the route's LE, only the WE branch is fixed, then refit, 170086 check, fresh back-annotation and STA.
- Each base design was chosen so that its RCF uses none of the route's wires or its line.
- Control input: the one seen for the line in the builds. For X13_Y9 line 29 no build shows it, so I11 was taken (cases_p4_routes_only.json).

**Result: 24 of 24 kept, 0 dropped, 0 illegal.**
- All were alone on their wires in Quartus's final routing.
- Fast-corner ic 0.400-0.475: X13 0.400-0.475, X25 0.405-0.454.
- So all are well above the one-wire routes (kept from 0.258) and the margin of about 0.25.
- X13_Y9 line 29, which had no kept one-wire route (part 3: both dropped), has a kept two-wire route: LE_BUFFER X14Y13 I21 -> C4 X14Y9 I20 -> R4 X11Y9 I32 -> LI X13Y9 I29 -> control I11, ic 0.469.

## Clock in the forced projects (parts 2-4, 880 work folders checked)
All 880 are the same:
- K is on PIN_E2 with `GLOBAL_SIGNAL "GLOBAL CLOCK"`, and AUTO_GLOBAL_REGISTER_CONTROLS is OFF.
- K~input (IOIBUF_X0_Y14_N1) feeds K~inputclkctrl: CLKBUF_IN X0Y14, CLK_BUFFER X0Y14, then CLKBUF_OUT, on the global clock network.
- From there the clock goes to every register's CLK port and to the RAM block's **CLK0** port.
- The clock routes were as in each base design: they come with Quartus's back-annotated RCF, so they were constrained to its own earlier routing. Only the WE branch was changed.
- When the WE register was moved, its old clock branch (to the register's previous location) gave an RCF error. Quartus rerouted that one branch, still from the same global clock buffer.

# r3-303 probes (tiersample over the 4,322 not-yet-proven PREFER switches, prefer303 minus new303), 2026-12-29 23:48 - 05:52

c10lp-r3-303 at a9642aa (RIM_RULE=0, PREFER=prefer303.json), --builds 8 --controls 2 --pack 5 --workers 5, batches of 200,
far: --farspan 4 --hops (3,263 long-wire PIPs, batches 0-16, seeds 303000+b, up to four streams), near: --near (1,059 in-LAB
PIPs, batches 0-5) plus a re-pass (seed 304000) over the 174 near keys left without a >= 6-honoured verdict. A verdict
counts with >= 6 honoured builds. Per-PIP verdicts (no bit data): probe303_verdicts.json (the re-pass under "repass").

| | far (3,263) | near (1,054 + 5 seeded controls) |
|---|---|---|
| confirmed, >= 6 honoured | 846 | 929 |
| confirmed, < 6 honoured | - | 55 |
| possible extra cell, >= 6 / < 6 | 0 / 0 | 10 / 7 |
| code cell not set | 0 | 0 (seeded controls only) |
| not measured (no path in 10 tries) | 2,367 | 35 |
| too few honoured | - | 18 |
| far side not measured / undecided | 48 / 2 | - |

- Every "possible extra cell" is an edge LE_BUFFER -> LOCAL_INTERCONNECT PIP (X1, X3, X8, X36-40); the extra cells sit at
  frame offset 10 (LE configuration?). Screening results, held.
- Seeded controls (near only): caught in batches 0, 1, 3, 4, 5 ("code cell not set"); batch 2 and the re-pass drew a seeded
  control with no path (not measured). The far batches carry no seeded control, so far's 0 wrong has no positive control.
- Far "not measured" = the planner found no path with --farspan 4 for 2,367 PIPs (mostly LE_BUFFER / R4 / C4 short-wire
  sources); a fresh seed is unlikely to help; another probe mode would.

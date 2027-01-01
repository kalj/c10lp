# open135: us602's 135 "open" PIPs probed with u forced through a certified driver (1 Jan 2027)

Research track (#56 entry, worktree c10lp-own56, the #56 routed file, farspan 4). Counts and names only; no bit lists.

## Question
The us602 driver test left 135 PIPs u->v "open": only one driver of u was seen, and u has certified drivers. Could a far bit of the u's reading be a bit that a certified driver's feature bits lack?

## Method
- **Forcing the driver:** a local wrapper (open135-run/fdrv.py) runs tiersample unchanged. It puts u's other drivers into the planner's `used` set for the path back from u, and drops a path whose node before u isn't the chosen certified driver. Probe nets and controls (u to another target) both keep the driver.
- **Passes:**
  - Pass 0: first certified driver, all 135 + control; 4 builds + 2 controls per PIP, pack 5, seed 113510; 164 builds.
  - Pass 1: second certified driver (the same one where u has only one), for the 78 PIPs not in results/own56/us602/open_identical.json + control; seed 113512; 95 builds.
- **Judge** (open135-run/judge.py):
  - The far bits are those of each PIP's us602 record, common to all its honoured builds.
  - A build counts as honoured when it routes u->v with a certified driver of u.
  - A far bit is not counted in a build where another routed PIP's feature bits explain it. The PIP's own bits are never among the explaining ones.
  - Verdicts:
    - **clean:** every far bit is off in every honoured build.
    - **needed:** a far bit is set in every honoured build with some certified driver, and off in that driver's controls.
    - **open:** anything else, with the reason, including fewer than 4 honoured builds.
- **Control:** the #60 control R4_X5_Y14_N0_I28->C4_X6_Y10_N0_I20, whose far bit is known to be missing from its feature bits. It must read "needed".

## Result
| Verdict | PIPs |
|---|---|
| clean | 131 |
| needed | 0 |
| open (3 honoured builds, 1 short) | 4 |

- **Control:** reads "needed". Its far bit is set in 8/8 honoured builds over both certified drivers (LE_BUFFER_X8_Y14_N0_I29 4, R4_X9_Y14_N0_I32 4) and off in 6/6 controls with the same drivers.
- **The 131 clean:**
  - 36 over 2 or more certified drivers.
  - 80 over the only certified driver of u.
  - 15 over 1 of 2 or more drivers; these were skipped in pass 1 because they are in open_identical.json.
- **The 4 open:** R4_X19_Y13_N0_I6->C4_X20_Y9_N0_I16, R4_X14_Y7_N0_I6->C4_X16_Y3_N0_I16, R4_X26_Y9_N0_I4->C4_X27_Y10_N0_I4, R4_X14_Y22_N0_I6->C4_X16_Y18_N0_I16.
  - All 4 are in open_identical.json, so identical designs settle them.
- **Agreement with the identical designs:** of the 57 PIPs in open_identical.json, 53 read clean and 4 open. No conflict.
- **Honoured builds per PIP:** 8 for 68, 4 for 52, 5-10 for 11, 3 for 4.
- **Forcing held:** builds where u had a driver other than the chosen one exist only for the control (3, probably pin nets, which the wrapper doesn't constrain). The judge doesn't count them.

So no certified driver's feature bits lack a far bit of these PIPs.

records.json: per PIP, the verdict, reason, far-bit count, honoured builds per driver, controls per driver, whether it is in open_identical.json, and u's certified drivers.

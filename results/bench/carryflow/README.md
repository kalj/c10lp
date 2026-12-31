# Validation of the flow's carry pass and init-1 registers (research/100-bench 97aebfc; Tycho, 31 Dec)

**Setup:**
- Worktree c10lp-cf at 97aebfc. Tables are unchanged: strict switches 602,597, the same strict-db as master.
- Decoder cache rebuilt with C10LP_GOALD=1.
- nextpnr-bench: the pinned build plus placer-region.patch, the same patch as in the branch.
- Router1 cap 600 (the branch default).
- `record.py` makes one record per design:
  - certified, identical (RCF-mode bit only), all checks PASS;
  - source check (proven / out of time / refused);
  - pass elements (from the flow's log);
  - init-1 register bits in the source (a flattened Yosys read);
  - sums at LE13 / LE15 (a chain LE there whose sum is read, from ypnr_TOP.v and the placement);
  - time.

## Step 1: the original UART (`step1/`)

The source is the vendor's uart_tx / uart_rx: `reg txd_reg = 1`, `reg rxd_reg = 1`, no "= 0" change. The wrapper is `../uart/uart_loop.v`.
- The flow stores both registers inverted ("registers that start at 1, stored inverted"; 2 init-1 bits).
- It adds 4 pass elements (2 per 19-bit prescale chain).
- 225 LEs.

| Box | Result | Round | Identical | Source check | Sums at LE13 / LE15 | Time |
|---|---|---|---|---|---|---|
| b0, default regions | **certified**, all checks PASS | 1 (router2) | yes | out of time (60 s a step) | none | 232 s |
| b1 5,6,10,9 | **certified**, PASS | 2 | yes | out of time | none | 231 s |
| b2 26,1,33,3 | routing: no net named (router1 at the 600-arc cap) | - | - | - | - | 23 s |
| b3 35,25,40,28 | placement: the place-only diagnosis failed (#115, not on this branch) | - | - | - | - | 8 s |
| b4 2,20,9,22 | routing: net n74, no pin-fed end has another LAB (X3Y20 / X2Y21: row Y20) | - | - | - | - | 20 s |
| b5 26,11,33,15 | **certified**, PASS | 1 | yes | out of time | none | 232 s |
| b6 10,14,17,19 | routing: no net named | - | - | - | - | 19 s |
| b7 1,24,8,28 | routing: no net named (router1 at the cap) | - | - | - | - | 16 s |
| b8 19,8,29,15 | **certified**, PASS | 2 | yes | out of time | none | 230 s |
| b9 1,1,10,8 | routing: net n374, no pin-fed end has another LAB (X1Y1 / X2Y1: the corner) | - | - | - | - | 257 s |
| b10 3,12,12,22 | placement: the place-only diagnosis failed (#115) | - | - | - | - | 4 s |

- **Certified:** 4 of 11, all identical to Quartus's build. 0 different. No sum at LE13 / LE15 in any certified build.
- **Against master** (`../uart/builds.json`, the "= 0" source): the default regions now certify (before: 23 unroutable arcs, 16 from LE13 / LE15). The interior boxes b1 / b5 / b8 certify as before.
- **The others fail as on master, but not on carries:**
  - b3 / b10 on the diagnosis step (fixed by research/115-diagnosis).
  - b4 in row Y20 and b9 in the corner (see `../edge-exits/`).
  - b2 / b6 / b7 with no net named.

Steps 2 and 3 (strictval SV_GEN=5 and SV_GEN=4) are on hold for Tycho's fix: a chain member driving the output pin.

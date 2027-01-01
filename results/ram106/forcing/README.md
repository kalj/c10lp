# #106 forcing run (1 Jan 2027)

- Setup:
  - Fresh worktree c10lp-frc at research/106-multi c51f5f7 (prefer fix 7f7301b).
  - nextpnr-frc (binary ee1851ea).
  - C10LP_GOALD=1 C10LP_RAM106=1 C10LP_RAM_UNSEEN=1 for strict-db, sdecode, fingerprint and the runs.
  - C10LP_PREFER = the unused RAM entry switches: all 383 in round 1. Round 2 had the 348 not yet seen, with strict-db and sdecode rebuilt.
- Each round: 60 romval designs, --jobs 10, in 3 batches of 20: RV_RAM; RV_RAM RV_COMB (direct inputs); RV_RAM RV_SHALLOW (16-256 words).
- Stop rule: the first design that differs, or a round adding fewer than 10 new switches.

| round | designs | certified | identical | not compared | false | new listed switches seen | listed left | of the 324 "alone" left |
|---|---|---|---|---|---|---|---|---|
| 1 | 60 | 60 | 60 | 0 | 0 | 35 | 348 | 290 |
| 2 | 60 | 59 | 59 | 0 | 0 | 4 | 344 | 287 |

- Round 2 added 4 (< 10): stopped there, no round 3.
- The one design not certified, rv902302, was refused by the netlist step: "RAM pin D2 is constant: not supported".
- Seen in all: 39 of the 383 listed switches, 37 of them among the 324 "alone".
- ram106_forced_seen.json: switch -> designs that used it. Names only.
  - Rule: only certified designs whose two bitstreams compare identical (rechecked from the files; hashes checked).
  - Designs per switch: 9 for 17 switches, 12 for 6, and 1 to 8 for the rest.
- Per-design yield repeats with period 6: romval's six sites in turn pick much the same switches.
  - Round 1: 1-9 listed switches per design.
  - Round 2: almost none new.
  - The 344 left are not reached by romval's designs at these six sites, even when preferred. More yield would need other sites or designs.

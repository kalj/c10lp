# Border probes (#74; benny, 2026-12-30)

Coordinator's task: the border switches whose predicted code passed the corpus sweep with ≥ 3 uses
(research/74 `bordval`, spine columns X12/X29 excluded): 14,716 in all. By rule: R4 X0 763, C4 Y1 I48-59 3,654,
C4 Y0 10,299. Rules are reported in that order (smallest first), each as soon as all its batches are in.

**Method.**
- `mapping/tiersample.py --farspan 4 --hops` in worktree c10lp-bprobe. The commit is **research/74-pcodes 4d7b2f2**
  (reviewed, merged into master as 4368393).
- `--pcodes`: the switch's predicted absolute code is tested, not the switch model's (13,039 of the switches have no
  model code).
- `--far-seeded`: every batch carries one seeded wrong code (a code cell moved one row), which must come out "code cell
  not set".
- Builds: `--builds 8 --controls 3 --pack 5 --workers 5`, batches of 200.
- Planner edges: corpus-routed hops via `C10LP_FUZZ_ROUTED_FILE`. Without them a pilot reached 1 of 31 switches.
- **A verdict counts with ≥ 6 honoured builds.** Below that the switch is "too few honoured".

Files: `<rule>_verdicts.json`, one entry per PIP (verdict, honoured builds, no-path tries, controls, far verdict) plus
the seeded controls. No bits. Bitstreams stay on benny.

**Verdicts**
- **confirmed**: every code cell set in every honoured build, and no far cell left unexplained.
- **code cell not set**: the predicted code is wrong.
- **far side not measured / undecided**: the code itself held; the far side had fewer than 2 usable controls, or a cell
  that was set in some controls.
- **far flag (to replicate)**: a far cell was set in every honoured build and in no control. Per DECISIONS 2026-12-29
  this is a screening result. It counts as a flaw only if it replicates with a fresh seed (≥ 12 honoured builds,
  6 controls, ≥ 90% with the PIP, none in a control).

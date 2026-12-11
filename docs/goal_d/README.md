# Goal D: solved class codes, and how the accepted table is made

Current files (the worker's run r3-081, the coordinator's run at 7e5611f):

- `out/measured_classsolve.json`: the coordinator's solve (mapping/classsolve.py) over the Quartus corpus and its own
  clean fuzz builds; `out/classsolve_accepted_coordinator.json`: its keys that passed mapping/holdout.py;
  `out/holdout_report_coordinator.json`: the failing keys and uses.
- `out/classsolve_worker.json`, `out/classsolve_accepted_worker.json`, `out/holdout_report_worker.json`: the same for the
  worker's solve over its clean fuzz builds (`holdout_worker_r3081.txt`: its output). The fuzz builds are bitstreams and
  stay on the worker.
- `out/measured_classsolve_accepted.json`: `mapping/mergesolved.py coordinator=... worker=...`: every key accepted by at
  least one machine, except keys whose codes differ between them; each entry records `accepted_by` and
  `heldout_uses_by`. certify uses it only with C10LP_GOALD=1, and there only where the code also equals the switch
  model's cells.
- Acceptance (holdout.py): builds held out from solving (Quartus corpus by template position, fuzz builds by build),
  split by sha256 into a selection half (a key needs >= 3 uses at >= 2 positions there and no failure) and an evaluation
  half (the residual error of the accepted keys); Quartus's recorded corrections replayed, also with a model that lacks
  them. Keys accepted by both machines have had two tests; single-machine keys are provisional (external review, PR #1).

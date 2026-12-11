# Goal D: solved class codes, and how the accepted table is made

- `out/measured_classsolve.json`: this machine's solve (mapping/classsolve.py) over the Quartus corpus and its own
  clean fuzz builds; `out/classsolve_accepted_coordinator.json`: the keys of it that passed mapping/holdout.py here.
- `out/classsolve_worker_r3078.json` / `out/classsolve_accepted_worker_r3078.json`: the worker's solve over its 2,300
  clean fuzz builds and the keys that passed holdout.py there (worker task r3-078; its report:
  `holdout_worker_r3078.txt`). The fuzz builds are bitstreams and stay on the worker.
- `out/measured_classsolve_accepted.json`: the merge: every key accepted by at least one machine, except keys whose codes
  differ between the machines; each entry records `accepted_by`. certify uses it only with C10LP_GOALD=1, and there only
  where the code also equals the switch model's cells.
- Keys accepted by both machines have had two tests; single-machine keys are provisional (external review, PR #1).

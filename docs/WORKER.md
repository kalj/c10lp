# A second machine as a worker

Measurement campaigns (goal C, milestones R2–R7) are mostly Quartus fits of about 5 s each, independent of each other.
A second machine can run them through a git repository used as a work queue. The coordinating session pushes tasks;
the worker pushes back results. No SSH access is needed.

Two repositories are involved:
- **`kalj/c10lp`** (public) holds the code the worker runs.
- **`kalj/c10lp-queue`** (**private**) holds the tasks, claims and results.

Keep the queue private. Its contents are harmless (task names and derived JSON), but claims record the worker's
hostname, and nobody else needs to see the history.

## Setup on the worker (once)

1. **Linux, Python 3, git**, and **Quartus Prime Lite 21.1.1**. The version must be exactly 21.1.1: the tables and the
   baseline's SHA-256 are tied to it. Set `QUARTUS_BIN` if it isn't in `~/intelFPGA_lite/21.1/quartus/bin`.
2. Clone both repositories. Use a separate clone of c10lp, because the worker checks out a different commit for each
   task:
   ```bash
   git clone https://github.com/kalj/c10lp c10lp-worker
   git clone git@github.com:kalj/c10lp-queue.git        # the queue repository (private)
   ```
   If you cloned the queue while it was still empty, its `master` has no upstream and the worker can't pull. Fix it
   once:
   ```bash
   cd c10lp-queue && git fetch origin && git checkout -B master origin/master
   ```
3. Check the Quartus install. This must print "matches the recorded build":
   ```bash
   cd c10lp-worker && make baseline-quartus
   ```
4. Start the worker. At start it compiles the empty design once (about 15 s) and refuses to run if the result
   doesn't match the recorded Quartus 21.1.1 build. Then it polls every 60 s; `--once` handles the waiting tasks and
   exits:
   ```bash
   python3 c10lp-worker/tools/queue_worker.py c10lp-queue c10lp-worker
   ```

## Credentials

Give the worker a fine-grained GitHub token with **read/write** access to `kalj/c10lp-queue` and **read-only** access
to `kalj/c10lp`. Then not even a compromised worker can change the code that runs.

## What the worker does and doesn't do

- **Claiming:** it claims a task by pushing `claims/<id>`.
- **Running:** it checks out the task's c10lp commit, which must be on the main branch. It regenerates the baseline
  and checks its SHA-256 (it refuses on a mismatch). Then it runs one script from an allowlist (`ALLOWED` in `tools/queue_worker.py`) with the task's
  arguments. No shell is involved, and only a few environment variables can be set (`ENV_KEYS`).
- **Results:** it pushes back only `out/*.json` files named by the task, plus the tail of the log. It never returns RBF,
  SOF or RCF files, nor anything from Quartus's databases.
- **Who can make it run something:** write access to the queue lets someone run the allowlisted scripts with
  arguments of their choosing. Changing what those scripts do also needs write access to c10lp's main branch.
  Issues, pull requests and forks can't reach the worker. Running it means trusting c10lp's code at the named commit,
  so review it as you would any code you run.

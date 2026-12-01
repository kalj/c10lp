# A second machine as a worker

Measurement campaigns (goal C, milestones R2–R7) are mostly Quartus fits of about 5 s each, independent of each other.
A second machine can run them through a git repository used as a work queue. The coordinating session pushes tasks;
the worker pushes back results. No SSH access is needed.

## Setup on the worker (once)

1. **Linux, Python 3, git**, and **Quartus Prime Lite 21.1.1**. The version must be exactly 21.1.1: the tables and the
   baseline's SHA-256 are tied to it. Set `QUARTUS_BIN` if it isn't in `~/intelFPGA_lite/21.1/quartus/bin`.
2. Clone both repositories. Use a separate clone of c10lp, because the worker checks out a different commit for each
   task:
   ```bash
   git clone https://github.com/kalj/c10lp c10lp-worker
   git clone git@github.com:kalj/c10lp-queue.git        # the queue repository (private)
   ```
3. Check the Quartus install. This must print "matches the recorded build":
   ```bash
   cd c10lp-worker && make baseline-quartus
   ```
4. Start the worker. It polls every 60 s; `--once` handles the waiting tasks and exits:
   ```bash
   python3 c10lp-worker/tools/queue_worker.py c10lp-queue c10lp-worker
   ```

## What the worker does and doesn't do

- **Claiming:** it claims a task by pushing `claims/<id>`.
- **Running:** it checks out the task's c10lp commit and regenerates the baseline, checking the SHA-256 (it refuses on
  a mismatch). Then it runs one script from an allowlist (`ALLOWED` in `tools/queue_worker.py`) with the task's
  arguments. No shell is involved, and only a few environment variables can be set (`ENV_KEYS`).
- **Results:** it pushes back only `out/*.json` files named by the task, plus the tail of the log. It never returns RBF,
  SOF or RCF files, nor anything from Quartus's databases.
- **Trust:** the scripts it runs are c10lp code at the named commit. Running the worker means trusting that code, so
  review it as you would any code you run.

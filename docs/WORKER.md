# A second machine as a worker

Measurement campaigns (goal C, milestones R2–R7) are mostly Quartus fits of about 5 s each, independent of each other.
A second machine runs them in its own **Claude Code session**, coordinated through a private git repository used as
a work queue (`kalj/c10lp-queue`). The coordinating session writes tasks; the worker session does them and pushes back
results. Neither session can reach the other's machine directly.

## How it works

- **Tasks** are short Markdown files (`tasks/<id>.md`): the c10lp commit, the commands, the outputs to return, and
  any limits (parallelism, time).
- **The worker session** follows the queue repository's `CLAUDE.md`:
  - it claims a task by pushing `claims/<id>`, runs it in its c10lp clone at the named commit, and pushes
    `results/<id>/report.md` and the outputs;
  - it fixes local setup problems itself, and otherwise reports what failed instead of improvising.
- **Rules** (in that `CLAUDE.md`):
  - clean-room: no reading Quartus's binaries or databases, and only derived results (JSON, reports) leave the
    machine, never bitstreams;
  - read-only access to c10lp, and nothing posted anywhere else;
  - a machine budget that the user can override at any time.

## Setup on the worker (once)

1. Linux, git, Python 3, Yosys, and **Quartus Prime Lite 21.1.1** (exactly this version: the tables and the baseline's
   SHA-256 are tied to it).
2. Clone both repositories side by side:
   ```bash
   git clone https://github.com/kalj/c10lp
   git clone git@github.com:kalj/c10lp-queue.git
   ```
   If the queue was cloned while still empty: `cd c10lp-queue && git fetch origin && git checkout -B master origin/master`.
3. Credentials: write access to the queue repository, read-only access to c10lp (a fine-grained token is the
   cleanest).
4. Start Claude Code in `c10lp-queue` with a prompt like:
   > Read CLAUDE.md. You're the c10lp worker on this machine. Do the setup check it describes, then work through
   > tasks/ and keep checking for new tasks every 5 minutes.

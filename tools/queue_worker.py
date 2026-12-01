#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Work-queue worker for a second machine (more cores for Quartus fits), coordinated through a git repository.

The queue repository has tasks/ (pushed by the coordinating session) and results/ (pushed back here).  A task file
tasks/<id>.json:
  {"id": "<id>", "commit": "<c10lp commit>", "script": "mapping/muxenum.py", "args": ["--region", "2,2,12,10"],
   "outputs": ["out/muxenum.json"], "env": {"NPAR": "24"}}
The worker claims a task by committing claims/<id> (a push conflict means another worker won: it pulls and moves on),
checks out exactly that c10lp commit in its own work tree, regenerates the baseline (make baseline: models, SHA-256
checked), runs the script, and pushes results/<id>/: the named outputs (JSON only) and
log.txt (the last 200 lines).

Safety: only commits on c10lp's main branch run (BRANCH: not a fork's or a pull request's commit served by hash);
only scripts in ALLOWED, with the task's arguments as a list (no shell); env keys limited to ENV_KEYS (no paths);
only .json outputs under out/ are copied back (never RBF / SOF / RCF files or Quartus databases).  The trust
boundary is write access to c10lp and to the queue: give the worker a token with read access to c10lp only.

  queue_worker.py QUEUE_DIR C10LP_DIR [--once] [--poll SECONDS] [--skip-quartus-check]
                                     (at start it compiles the empty design once to check the Quartus version)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time

ALLOWED = {"mapping/muxenum.py", "mapping/designcheck.py", "mapping/corpusledger.py", "flow/regress.py",
           "mapping/basegen.py"}
ENV_KEYS = {"NPAR", "DC_JOBS", "NPNR_PAR", "C10LP_DB_JOBS"}           # no paths (DC_RES could write anywhere)
BRANCH = "origin/master"                                          # only commits on c10lp's main branch run


def git(repo: str, *args, check=True):
    # commits need an identity: the worker's own when git has none configured on this machine
    ident = []
    if args and args[0] == "commit" and not subprocess.run(["git", "-C", repo, "config", "user.email"],
                                                           capture_output=True, text=True).stdout.strip():
        ident = ["-c", "user.name=c10lp queue worker", "-c", f"user.email=worker@{os.uname().nodename}"]
    r = subprocess.run(["git", "-C", repo, *ident, *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args[:2])} failed: {(r.stdout + r.stderr).strip()[-400:]}")
    return r


def claim(queue: str, tid: str) -> bool:
    # start from the remote's state: no stale local claim or result can hide a task (a crashed claim left one staged)
    git(queue, "fetch", "-q", "origin")
    git(queue, "reset", "-q", "--hard", "@{u}")
    git(queue, "clean", "-qfd")
    os.makedirs(os.path.join(queue, "claims"), exist_ok=True)
    p = os.path.join(queue, "claims", tid)
    if os.path.exists(p) or os.path.exists(os.path.join(queue, "results", tid)):
        return False
    open(p, "w").write(f"{os.uname().nodename} {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    git(queue, "add", p)
    git(queue, "commit", "-qm", f"claim {tid}")
    if git(queue, "push", "-q", check=False).returncode:
        git(queue, "reset", "-q", "--hard", "HEAD~1")    # someone else pushed first: drop the claim, try later
        return False
    return True


def run_task(queue: str, c10lp: str, t: dict) -> None:
    tid = t["id"]
    out = os.path.join(queue, "results", tid)
    os.makedirs(out, exist_ok=True)
    log = []
    if t["script"] not in ALLOWED:
        log.append(f"refused: script {t['script']} not allowed")
    else:
        git(c10lp, "fetch", "-q", "origin")
        # only a commit on the main branch (not one GitHub serves by hash from a fork or a pull request)
        if git(c10lp, "merge-base", "--is-ancestor", t["commit"], BRANCH, check=False).returncode:
            log.append(f"refused: {t['commit']} is not on {BRANCH}")
            return finish(queue, out, tid, log)
        git(c10lp, "checkout", "-q", "--detach", t["commit"])
        env = dict(os.environ, **{k: str(v) for k, v in t.get("env", {}).items() if k in ENV_KEYS})
        b = subprocess.run(["make", "baseline"], cwd=c10lp, capture_output=True, text=True)
        log.append(b.stdout[-500:] + b.stderr[-500:])
        if b.returncode:
            log.append("refused: the baseline doesn't match the recorded build (another Quartus version?)")
        else:
            t0 = time.time()
            r = subprocess.run([sys.executable, t["script"], *map(str, t.get("args", []))], cwd=c10lp, env=env,
                               capture_output=True, text=True)
            log.append((r.stdout + r.stderr)[-20000:])
            log.append(f"exit {r.returncode}, {time.time() - t0:.0f} s")
            for o in t.get("outputs", []):
                src = os.path.normpath(os.path.join(c10lp, o))
                if not (o.startswith("out/") and o.endswith(".json") and src.startswith(os.path.join(c10lp, "out"))):
                    log.append(f"skipped output {o}: only out/*.json is returned")
                elif os.path.exists(src):
                    shutil.copy(src, os.path.join(out, os.path.basename(o)))
    finish(queue, out, tid, log)


def finish(queue: str, out: str, tid: str, log: list) -> None:
    lines = "\n".join(log).splitlines()[-200:]
    open(os.path.join(out, "log.txt"), "w").write("\n".join(lines) + "\n")
    git(queue, "add", out)
    git(queue, "commit", "-qm", f"result {tid}")
    for _ in range(5):
        if not git(queue, "push", "-q", check=False).returncode:
            return
        git(queue, "pull", "-q", "--rebase", check=False)
        time.sleep(5)


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        raise SystemExit(__doc__)
    queue, c10lp = map(os.path.abspath, args)
    poll = int(sys.argv[sys.argv.index("--poll") + 1]) if "--poll" in sys.argv else 60
    # once at start: this machine's Quartus must build the empty design byte-identical to the recorded 21.1.1 build
    # (make baseline generates it from models since M7, so that alone doesn't check Quartus); about 15 s
    if "--skip-quartus-check" not in sys.argv:
        q = subprocess.run(["make", "-B", "baseline-quartus"], cwd=c10lp, capture_output=True, text=True)
        if q.returncode:
            print("Quartus check failed (not 21.1.1, or not found; QUARTUS_BIN?):", (q.stdout + q.stderr)[-500:])
            return 1
        print("Quartus check: the empty design matches the recorded 21.1.1 build", flush=True)
    last = None
    while True:
        pl = git(queue, "pull", "-q", "--rebase", check=False)
        if pl.returncode:                                # say why (wrong branch, credentials), once per new error
            err = (pl.stdout + pl.stderr).strip()
            if err != last:
                print(f"{time.strftime('%H:%M:%S')} git pull failed in {queue}: {err[-400:]}", flush=True)
            last = err
        else:
            last = None
        tdir = os.path.join(queue, "tasks")
        for f in sorted(os.listdir(tdir)) if os.path.isdir(tdir) else []:
            if not f.endswith(".json"):
                continue
            try:
                t = json.load(open(os.path.join(tdir, f)))
                if claim(queue, t["id"]):
                    print(f"{time.strftime('%H:%M:%S')} running {t['id']}", flush=True)
                    run_task(queue, c10lp, t)
                    print(f"{time.strftime('%H:%M:%S')} done {t['id']}", flush=True)
            except (RuntimeError, ValueError, KeyError, OSError) as e:   # report, keep polling (retried next round)
                print(f"{time.strftime('%H:%M:%S')} {f}: {e}", flush=True)
        if "--once" in sys.argv:
            return 0
        if not os.path.isdir(tdir) and last is None:
            print(f"{time.strftime('%H:%M:%S')} no tasks/ in {queue} yet (branch: "
                  f"{git(queue, 'branch', '--show-current', check=False).stdout.strip()})", flush=True)
        time.sleep(poll)


if __name__ == "__main__":
    sys.exit(main())

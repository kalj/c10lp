# SPDX-License-Identifier: GPL-3.0-or-later
"""Where the local corpus copy is (builds' .rbf + .route.json that some mapping/ tools read besides out/fuzz_corpus).

  get()      C10LP_CORPUS when set, else default()
  default()  the first that exists of: c10lp-corpus beside this checkout; c10lp-corpus beside the main checkout when
             this is a git worktree; ~/.cache/c10lp-corpus (the place until 2026-12-30, and the fallback: a machine
             with neither directory gets that path, as before, and the tools find no builds there)."""
from __future__ import annotations

import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = os.path.expanduser("~/.cache/c10lp-corpus")


def _main_checkout() -> str | None:
    """The main checkout of a git worktree (its .git is a file: 'gitdir: <main>/.git/worktrees/<name>')."""
    g = os.path.join(HERE, ".git")
    if os.path.isfile(g):
        line = open(g).read().strip()
        if line.startswith("gitdir:") and "/.git/worktrees/" in line:
            return line[len("gitdir:"):].strip().split("/.git/worktrees/")[0]
    return None


def default() -> str:
    cands = [os.path.join(os.path.dirname(HERE), "c10lp-corpus")]
    m = _main_checkout()
    if m:
        cands.append(os.path.join(os.path.dirname(m), "c10lp-corpus"))
    for c in cands:
        if os.path.isdir(c):
            return c
    return OLD


def get() -> str:
    return os.path.expanduser(os.environ["C10LP_CORPUS"]) if os.environ.get("C10LP_CORPUS") else default()

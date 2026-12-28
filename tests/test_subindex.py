#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#103: a corpus-check chunk on its sub-index (mapping/subindex.py) gives the same result as on the full index.
On a local index (the #56 aimed index or out/corpus_index.pkl, if present): 40 muxes of #56's candidates, corpuscheck
run on both, outputs (certified counts, seeded counts, findings, undecided) and per-hop verdicts compared.  Control: a
sub-index holding only half the needed builds changes the result (so the comparison can fail)."""
import glob
import gzip
import json
import os
import pickle
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import subindex as SI  # noqa: E402

idx = os.environ.get("C10LP_TEST_INDEX") or os.path.join(HERE, "out", "corpus_index.pkl")
cand = os.path.join(HERE, "out", "entry56_candidates.json")
if not (os.path.exists(idx) and os.path.exists(cand)):
    print("SKIP: no local corpus index / candidates"); sys.exit(0)
tmp = tempfile.mkdtemp()
c = json.load(open(cand)); ks = sorted(c)[500:540]
entry = os.path.join(tmp, "e.json"); json.dump({k: c[k] for k in ks}, open(entry, "w"))
ix = pickle.load(open(idx, "rb"))
if ix.get("fmt") != 2:
    print("SKIP: index not format 2"); sys.exit(0)
keep = SI.needed_builds(ix, json.load(open(entry)))
pickle.dump(SI.subset(ix, keep), open(os.path.join(tmp, "sub.pkl"), "wb"))
pickle.dump(SI.subset(ix, keep[::2]), open(os.path.join(tmp, "bad.pkl"), "wb"))          # half the needed builds


def run(index, tag):
    env = dict(os.environ, C10LP_GOALD="1", C10LP_INDEX=index, C10LP_CC_ALLOW_NOLONG="1")
    subprocess.run([sys.executable, os.path.join(HERE, "mapping", "corpuscheck.py"), "--entry", entry, "--target", "R4",
                    "--out", os.path.join(tmp, f"{tag}.json.gz"), "--verdicts", os.path.join(tmp, f"{tag}.v.json.gz")],
                   cwd=HERE, env=env, capture_output=True, text=True, check=True)
    return json.load(gzip.open(os.path.join(tmp, f"{tag}.json.gz"))), json.load(gzip.open(os.path.join(tmp, f"{tag}.v.json.gz")))


ok = True
full, sub, bad = run(idx, "full"), run(os.path.join(tmp, "sub.pkl"), "sub"), run(os.path.join(tmp, "bad.pkl"), "bad")
if full != sub:
    print("FAIL: the sub-index result differs from the full index's"); ok = False
if full == bad:
    print("FAIL: control: a sub-index missing a needed build gave the same result"); ok = False
print(f"{len(keep)} of {len(ix['hops'])} builds kept;", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

# SPDX-License-Identifier: GPL-3.0-or-later
"""The fingerprint of the tables a chip database or decoder cache is built from (issue #15).

Covers every table certify.Strict and the switch model read (sdecode.SOURCES, the model's tables, the localfb oracles,
iopaths.json, the tracked data/*.json), the baseline bitstream, and the goal-D flag (with C10LP_GOALD=1 the accepted
solved table too).  A build writes ARTIFACT.fp beside its output; a consumer calls require(ARTIFACT, how_to_rebuild)
and stops when the artifact was built from other tables or with the other flag.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import subprocess

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")

TABLES = (
    # certify.Strict / sdecode.SOURCES
    "measured_class.json", "measured_class_hold.json", "measured_drv_class.json", "measured_corner_class.json",
    "measured_corner_pooled.json", "measured_sel.json", "measured_iopath.json", "hopfix.json", "iopaths.json",
    "measured_drv_here.json",
    # the switch model
    "c4drv.json", "c4sel.json", "corner.json", "hopsolve_flow.json", "longwire.json", "nbdrv.json", "r4drv_model.json",
    "r4drv_right.json", "r4r4_model.json", "routemap_clean.json", "selmap.json", "switchmodel.json", "tapforce.json",
    "tapmap.json", "tapmap_orig.json", "limux_dw.json", "lo_quartus_0000.rbf")


def goald() -> bool:
    return os.environ.get("C10LP_GOALD") == "1"


def fingerprint() -> str:
    h = hashlib.sha256()
    names = list(TABLES) + sorted(os.path.basename(f) for f in glob.glob(os.path.join(OUT, "localfb_oracle*.json")))
    if goald():
        names.append("measured_classsolve_accepted.json")
    if os.environ.get("C10LP_FULL_HOPSOLVE") == "1":
        names.append("hopsolve.json")
    for f in names:
        p = os.path.join(OUT, f)
        h.update(f.encode() + (open(p, "rb").read() if os.path.exists(p) else b"-"))
    r = subprocess.run(["git", "ls-files", "--", "data/*.json"], cwd=HERE, capture_output=True, text=True)
    for f in sorted(r.stdout.split()):
        h.update(f.encode() + open(os.path.join(HERE, f), "rb").read())
    h.update(b"GOALD=1" if goald() else b"GOALD=0")
    return h.hexdigest()[:16]


def write(artifact: str) -> str:
    fp = fingerprint()
    json.dump({"tables": fp, "goald": goald()}, open(artifact + ".fp", "w"))
    return fp


def require(artifact: str, rebuild: str) -> None:
    """Stop unless ARTIFACT.fp matches the current tables and flag."""
    side = artifact + ".fp"
    if not os.path.exists(side):
        raise SystemExit(f"{os.path.relpath(artifact, HERE)} has no table fingerprint: rebuild it ({rebuild})")
    got = json.load(open(side))
    want = {"tables": fingerprint(), "goald": goald()}
    if got != want:
        why = ("built with C10LP_GOALD=" + ("1" if got.get("goald") else "0") + ", now " + ("1" if want["goald"] else "0")
               if got.get("goald") != want["goald"] else "built from other tables")
        raise SystemExit(f"{os.path.relpath(artifact, HERE)} was {why}: rebuild it ({rebuild})")

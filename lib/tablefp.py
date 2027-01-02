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
    "tapmap.json", "tapmap_orig.json", "limux_dw.json", "lo_quartus_0000.rbf",
    # also read by certify, sdecode, asm, the database generator, the router and basegen (issue #15, reopened:
    # tests/test_tablefp.py greps the readers and keeps this list complete)
    "legality.json", "verified_hops.json", "corpus_keys.json", "corpus_hops_min.json", "design_keys.json",
    "ctlmux.json", "d5mux.json", "zero_own_bits.json", "clockmodel_blink24p_from_blink24q_global.json",
    "delays.json", "m9kpaths.json", "m9k_addr.json", "m9k_taps.json", "m9k_drv.json", "dsp_taps.json", "dsp_drv.json",
    "dsp_port.json", "neighbour_pairs.json", "ioe.json", "pinattr.json", "le_wire_index.json",
    "d1_excluded.json")                                  # #54: switches Quartus refuses and never routes


# the settings that shape a chip database or decoder cache, with their defaults (issue #17): part of the fingerprint
DB_SETTINGS = {"C10LP_STRICT": "0", "C10LP_GOALD": "0", "C10LP_LONG": "1", "C10LP_NO_C4R4": "0", "C10LP_M9K": "1",
               "C10LP_M9K_GENERAL": "1", "C10LP_DSP": "1", "C10LP_TIMING": "1", "C10LP_FULL_HOPSOLVE": "0",
               "C10LP_PREFER": "", "C10LP_GOALD_LONG": "1", "C10LP_ENTRY71": "1"}   # (#59: on by default in goal D since 2026-12-18, Karl; #71 entry since 2026-12-23, Karl)


ROM_DEFAULT = "1"          # #106: ROMs in the M9K blocks, on by default in goal D since 2026-12-31 (Karl); C10LP_ENTRY106=0 turns them off
RAM_DEFAULT = "1"          # #106: and RAMs (C10LP_RAM106=0 turns them off)
ENTRY56_DEFAULT = "1"      # #56: the M9K output entry, on by default in goal D; C10LP_ENTRY56=0 turns it off
REUSE_DEFAULT = "0"        # #84: feature bits reused from other positions of the class (mapping/reuseentry.py); off until its audit has passed


def rom_on(env: dict | None = None) -> bool:
    """Are ROMs in the M9K blocks supported (C10LP_ENTRY106; goal D only)?  The one place that knows the default."""
    env = os.environ if env is None else env
    return env.get("C10LP_GOALD") == "1" and (env.get("C10LP_ENTRY106") or ROM_DEFAULT) == "1"


def ram_on(env: dict | None = None) -> bool:
    """Are RAMs in the M9K blocks supported (C10LP_RAM106; goal D only)?  Needs the ROM's entry.  The one place that knows the default."""
    env = os.environ if env is None else env
    return rom_on(env) and (env.get("C10LP_RAM106") or RAM_DEFAULT) == "1"


def ram_held(env=None) -> frozenset:
    """#106 (Kepler, 1 Jan 2027): the RAM entry's switches that no design identical to Quartus's build has used and whose wire has no released input to
    compare the code with.  Neither certified nor in the router's database, unless C10LP_RAM_UNSEEN=1 (validation, compared with Quartus's build)."""
    if not ram_on(env) or (os.environ if env is None else env).get("C10LP_RAM_UNSEEN") == "1":
        return frozenset()
    keys = json.load(open(os.path.join(OUT, "entry106ram_keys.json")))
    p = os.path.join(OUT, "entry106ram_seen.json")
    return frozenset(keys["alone"]) - frozenset(json.load(open(p))["seen"] if os.path.exists(p) else ())


def settings(env=None) -> dict:
    """The effective values of the database-shaping settings in env (default: the environment)."""
    env = os.environ if env is None else env
    s = {k: env.get(k, d) or d for k, d in DB_SETTINGS.items()}
    if s.get("C10LP_PREFER"):
        # the preference list by its contents, not its path (benny, r3-300: the same list under another path gave a new
        # fingerprint, and an edited list under the same path would have kept the old one)
        p_ = s["C10LP_PREFER"]
        s["C10LP_PREFER"] = ("sha256:" + hashlib.sha256(open(p_, "rb").read()).hexdigest()[:16]) if os.path.exists(p_) \
            else "missing:" + p_
    if s["C10LP_GOALD"] != "1":
        s["C10LP_ENTRY71"] = "0"                                 # #71's entry acts in goal D only: goal C's fingerprint stays
    else:
        # #78 (goal D only): on by default since 2026-12-26 (Karl), =0 turns it off; listed in goal D only, so goal C's
        # settings (and fingerprint) are unchanged
        s["C10LP_ENTRY78"] = env.get("C10LP_ENTRY78", "1") or "1"
        # #56 entry (goal D only): listed only when on
        if (env.get("C10LP_ENTRY56") or ENTRY56_DEFAULT) == "1":
            s["C10LP_ENTRY56"] = "1"
        s["C10LP_ENTRY74"] = env.get("C10LP_ENTRY74", "1") or "1"       # #74's edge C4 entry: on by default since 2026-12-31 (Karl), =0 turns it off
        if env.get("C10LP_ENTRY74_SEEN") == "1":                     # only its switches used in an identical design (Kepler)
            s["C10LP_ENTRY74_SEEN"] = "1"
        if (env.get("C10LP_ENTRY84") or REUSE_DEFAULT) == "1":       # #84, reused feature bits: listed only when on
            s["C10LP_ENTRY84"] = "1"
        if rom_on(env):                                              # #106: listed only when on
            s["C10LP_ENTRY106"] = "1"
        if ram_on(env):
            s["C10LP_RAM106"] = "1"
            if env.get("C10LP_RAM_UNSEEN") == "1":                   # validation only: ram_held()'s switches too, to get their evidence
                s["C10LP_RAM_UNSEEN"] = "1"
    if env.get("C10LP_CARRY", "1") == "0":
        s["C10LP_CARRY"] = "0"                                   # F1 (#98): carry chains on by default since 2026-12-30 (Karl); listed only when off
    if env.get("C10LP_CARRY_LONG") == "1":
        s["C10LP_CARRY_LONG"] = "1"                              # F1: chains over 32 LEs allowed (validation runs only; Kepler)
    if env.get("C10LP_RIM_RULE") == "0":
        # #102: the rim rule off, for evidence runs only (validation designs that may use rim switches; an identical
        # one validates them); listed only when off, so the default fingerprint is unchanged
        s["C10LP_RIM_RULE"] = "0"
    if env.get("C10LP_GUARD_ALL", "1") != "1":
        # #72's die-wide guard off (certify._irregular: certifies more switches); listed only when off (Kepler on #107,
        # 2026-12-30: a walk made with it off was stored under the default's key)
        s["C10LP_GUARD_ALL"] = "0"
    if env.get("C10LP_KEY_ROWPOOL") == "1":
        s["C10LP_KEY_ROWPOOL"] = "1"                             # a solver setting, but the certifier uses the same key_of
    return s


def run_settings(env=None) -> dict:
    """Every C10LP_* / NPNR_* setting in force (for the record next to an output)."""
    env = os.environ if env is None else env
    return {k: v for k, v in sorted(env.items()) if k.startswith(("C10LP_", "NPNR_"))}


def goald(env=None) -> bool:
    return settings(env)["C10LP_GOALD"] == "1"


# Files only the certifier reads (flow/certify.py): no input of the switch model or of the walk without a certifier
# (stwalk 'all' variant). Checked 30 Dec (#107): none of them is opened by lib/switchmodel.py, lib/router.py or
# nextpnr/c10lp_arch_gen.py.
CERTIFIER_ONLY = ("assoc_hold.json", "goald_exists.json", "position_confirmed.json", "corpus_swept.json",
                  "exists_hops.json.gz", "mux_outliers.json", "superseded_goald.json")


# #107 step 2: the membership lists the certifier consults by the exact hop only (certify.Strict.hop_sets()), as
# file -> (the keys holding those lists, the other keys the certifier reads from the file).  fingerprint(hops=False)
# hashes only the other keys of these files and leaves the docs/goal_d/existence* files out (the certifier reads their
# "exists" lists only): the fingerprint of everything that is NOT such a list.  The walk cache compares it to decide
# whether a table change is a change of these lists alone.  Notes, counts and reasons in the files (keys the certifier
# doesn't read) are in neither part.  That includes the reason text of a hold, which changes the wording of a
# refusal: the walk's tiles keep only certified or not, so nobody may store refusal reasons there (Kepler, #107).
# Keep in step with flow/certify.py (tests/test_stwalk_incr.py checks the keys).
HOP_KEYS = {"assoc_hold.json": (("held", "_held_r3276"), ("held_class_keys",)),
            "mux_outliers.json": (("outliers",), ()),
            "position_confirmed.json": (("confirmed",), ()),
            "corpus_swept.json": (("swept",), ()),
            "exists_hops.json.gz": (("routed", "honoured"), ())}


def _other_keys(path: str, keys) -> bytes:
    import gzip
    d = json.load(gzip.open(path, "rt") if path.endswith(".gz") else open(path))
    return json.dumps({k: d.get(k) for k in keys}, sort_keys=True).encode()


def fingerprint(env=None, certifier: bool = True, hops: bool = True) -> str:
    """certifier=False (#107): leave out what only the certifier reads (CERTIFIER_ONLY, the docs/goal_d evidence,
    flow/certify.py, lib/rim.py), for caches of results that don't consult it (the 'all' walk).
    hops=False (#107 step 2): leave out the exact-hop membership lists (HOP_KEYS above)."""
    h = hashlib.sha256()
    names = list(TABLES) + sorted(os.path.basename(f) for f in glob.glob(os.path.join(OUT, "localfb_oracle*.json")))
    if goald(env):
        # goal D's tables: the solved per-row keys, the row-pooled keys and the directly measured codes (2026-12-14)
        names += ["measured_classsolve_accepted.json", "measured_classsolve_accepted_pooled.json", "measured_goald_direct.json",
                  "goald_exists.json", "assoc_hold.json", "mux_outliers.json", "overclaim_fix.json", "superseded_goald.json",
                  "position_confirmed.json", "corpus_swept.json", "exists_hops.json.gz"]                    # (#102: double probe passes exempt rim PIPs)  # (#60, #52: goal D only)
        if settings(env)["C10LP_GOALD_LONG"] == "1":                # #59: default on (Karl, 2026-12-18); =0 turns it off
            names += ["longcodes_goald.json", "longcodes_goald_keys.json"]
        if settings(env)["C10LP_ENTRY71"] == "1":                  # #71 entry: on by default in goal D since 2026-12-23 (Karl); =0 turns it off
            names += ["entry71_codes.json", "entry71_keys.json"]
        if settings(env).get("C10LP_ENTRY78") == "1":              # #78 entry: on by default in goal D since 2026-12-26 (Karl); =0 turns it off
            names += ["entry78_codes.json", "entry78_keys.json"]
        if settings(env).get("C10LP_ENTRY56") == "1":              # #56 entry (ENTRY56_DEFAULT); =0 turns it off
            names += ["entry56_codes.json", "entry56_keys.json"]
        if settings(env).get("C10LP_ENTRY74") == "1":              # #74 edge C4 entry: on by default in goal D since 2026-12-31 (Karl); =0 turns it off
            names += ["entry74_codes.json", "entry74_keys.json", "entry74_seen.json", "entry74_base.json"]
        if settings(env).get("C10LP_ENTRY84") == "1":              # #84, reused feature bits (REUSE_DEFAULT)
            names += ["entry84_codes.json", "entry84_keys.json", "entry84_base.json"]
        if rom_on(env):                                            # #106: ROMs in the M9K blocks
            names += ["entry106_codes.json", "entry106_keys.json", "entry106_seen.json", "m9k_strict.json"]
        if ram_on(env):                                            # #106: and RAMs
            names += ["entry106ram_codes.json", "entry106ram_keys.json", "m9kram_ports.json", "m9kram_strict.json"]
            if os.path.exists(os.path.join(OUT, "entry106ram_seen.json")):     # where a RAM is accepted; no file: nowhere
                names.append("entry106ram_seen.json")
            names.append("m9kram_we_routes.json")           # the write enable's routes that Quartus keeps (certify.we_hold)
    if settings(env)["C10LP_FULL_HOPSOLVE"] == "1":
        names.append("hopsolve.json")
    if settings(env).get("C10LP_CARRY") != "0":
        names.append("carry_links.json")                         # F1 (#98): the carry links' evidence list
    if not certifier:
        names = [f for f in names if f not in CERTIFIER_ONLY]
    missing = [f for f in names if not os.path.exists(os.path.join(OUT, f))]
    if missing and os.environ.get("C10LP_ALLOW_MISSING_TABLES") != "1":
        # Kepler on #95 (2026-12-28): benny lacked three tables and the fingerprint hashed them as '-', silently, so a
        # batch's record named other tables than zen's at the same commit; fail closed
        raise SystemExit(f"STOP: tables missing from out/: {', '.join(missing)} (restore them; "
                         f"C10LP_ALLOW_MISSING_TABLES=1 to fingerprint without them)")
    for f in names:
        p = os.path.join(OUT, f)
        if not hops and f in HOP_KEYS and os.path.exists(p):
            h.update(f.encode() + _other_keys(p, HOP_KEYS[f][1]))
            continue
        h.update(f.encode() + (open(p, "rb").read() if os.path.exists(p) else b"-"))
    # the code that turns the tables into the strict table (benny, r3-296: the same tables and settings gave a
    # 488,935 and a 578,629 database at two commits, since certify.py decides what the holds and the rim rule refuse)
    if goald(env) and certifier:
        for f in ("flow/certify.py", "lib/rim.py"):
            h.update(f.encode() + open(os.path.join(HERE, f), "rb").read())
        # the committed evidence the certifier reads (Strict.validated / observed, and through them the exact-hop gate):
        # without it a change of evidence alone left the fingerprint, and so the walk cache, unchanged (30 Dec, #107)
        for f in sorted(glob.glob(os.path.join(HERE, "docs", "goal_d", "existence*.json*")) if hops else ()):
            h.update(os.path.relpath(f, HERE).encode() + open(f, "rb").read())
    r = subprocess.run(["git", "ls-files", "--", "data/*.json"], cwd=HERE, capture_output=True, text=True)
    for f in sorted(r.stdout.split()):
        h.update(f.encode() + open(os.path.join(HERE, f), "rb").read())
    h.update(json.dumps(settings(env), sort_keys=True).encode())
    return h.hexdigest()[:16]


def write(artifact: str, env=None) -> str:
    fp = fingerprint(env)
    json.dump({"tables": fp, "goald": goald(env), "settings": settings(env)}, open(artifact + ".fp", "w"), sort_keys=True)
    return fp


def require(artifact: str, rebuild: str, env=None) -> None:
    """Stop unless ARTIFACT.fp matches the current tables and settings (env: the settings it is used under)."""
    side = artifact + ".fp"
    if not os.path.exists(side):
        raise SystemExit(f"{os.path.relpath(artifact, HERE)} has no table fingerprint: rebuild it ({rebuild})")
    got = json.load(open(side))
    want = {"tables": fingerprint(env), "goald": goald(env), "settings": settings(env)}
    if got != want:
        diff = [f"{k}={got.get('settings', {}).get(k, '?')}, now {v}" for k, v in want["settings"].items()
                if got.get("settings", {}).get(k) != v]
        why = ("built with " + "; ".join(diff)) if diff else "built from other tables"
        raise SystemExit(f"{os.path.relpath(artifact, HERE)} was {why}: rebuild it ({rebuild})")

#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Rebuild the five examples strictly (area box, connectivity-aware placement) and write data/examples_sha256.txt, the
# expected hashes flow/clonetest.sh checks.  Run after a table change; a file that differs from data/c6_sha256.txt
# (the silicon-passed record) hasn't been on the board.
set -eu
cd "$(dirname "$0")/.."
# GOALD=1 (D5, 2026-12-26): goal D's strict builds -> data/examples_sha256_goald.txt (goal C's file untouched)
if [ "${GOALD:-0}" = 1 ]; then export C10LP_GOALD=1; F=data/examples_sha256_goald.txt; else F=data/examples_sha256.txt; fi
{ echo "# expected strict builds of the examples at this commit (flow/clonetest.sh; regenerate with flow/examples_sha.sh after a table change)"
for t in pins lock cnt_en cnt_clr cnt_sclr; do
    # the whole build must succeed (exit 0: certificate, complete decode, proof; review T3), its output read in full
    # (a grep -q on the pipe could end the build before the decode and the proof ran)
    out=$(C10LP_REGIONS=4,8,9,14 C10LP_STRICTPLACE=1 NPNR_PAR=2 make design V=examples/$t.v TOP=$t STRICT=1 NOCHECK=1 2>&1) \
        || { echo "STOP: $t failed: $(echo "$out" | tail -1)" >&2; exit 1; }
    echo "$out" | grep -q "certified by construction" && echo "$out" | grep -q "decompile: EQUIVALENT (" \
        || { echo "STOP: $t not certified and proven" >&2; exit 1; }
    echo "$t $(sha256sum out/ypnr_$t.rbf | cut -d' ' -f1)"
done; } > "$F.new"
mv "$F.new" "$F"
diff <(grep -v "^#" data/c6_sha256.txt) <(grep -v "^#" "$F") > /dev/null \
    && echo "examples: same files as the silicon-passed record" \
    || echo "examples: differ from the silicon-passed record (data/c6_sha256.txt): not on the board yet"

#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Rebuild the five examples strictly (area box, connectivity-aware placement) and write data/examples_sha256.txt, the
# expected hashes flow/clonetest.sh checks.  Run after a table change; a file that differs from data/c6_sha256.txt
# (the silicon-passed record) hasn't been on the board.
set -eu
cd "$(dirname "$0")/.."
{ echo "# expected strict builds of the examples at this commit (flow/clonetest.sh; regenerate with flow/examples_sha.sh after a table change)"
for t in pins lock cnt_en cnt_clr cnt_sclr; do
    C10LP_REGIONS=4,8,9,14 C10LP_STRICTPLACE=1 NPNR_PAR=2 make design V=examples/$t.v TOP=$t STRICT=1 NOCHECK=1 2>&1 \
        | grep -q "certified by construction" || { echo "STOP: $t not certified" >&2; exit 1; }
    echo "$t $(sha256sum out/ypnr_$t.rbf | cut -d' ' -f1)"
done; } > data/examples_sha256.txt.new
mv data/examples_sha256.txt.new data/examples_sha256.txt
diff <(grep -v "^#" data/c6_sha256.txt) <(grep -v "^#" data/examples_sha256.txt) > /dev/null \
    && echo "examples: same files as the silicon-passed record" \
    || echo "examples: differ from the silicon-passed record (data/c6_sha256.txt): not on the board yet"

#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Goal C, C7: a fresh clone with Quartus unreachable builds and certifies the examples byte-identically.
#   flow/clonetest.sh [WORKDIR] [NEXTPNR_REPO]       (default WORKDIR: a new temporary directory; NEXTPNR_REPO: ../nextpnr)
# Clones this repository's committed HEAD (nothing untracked comes along) and nextpnr at the pinned commit with
# nextpnr/route-caps.patch, builds nextpnr and the strict chip database there, then builds the five board-tested
# examples in strict mode and compares them with the expected builds (data/examples_sha256.txt).  Quartus and the
# Quartus build corpus are made unreachable (QUARTUS_BIN / C10LP_CORPUS point nowhere, quartus off PATH).
set -eu
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${1:-$(mktemp -d -t c10lp-clonetest.XXXXXX)}
NSRC=${2:-$HERE/../nextpnr}
PIN=c54af70
J=${CLONETEST_JOBS:-8}
mkdir -p "$W"
[ -e "$W/c10lp" ] && { echo "STOP: $W/c10lp exists"; exit 2; }
echo "work directory: $W"
git clone -q "$HERE" "$W/c10lp"
git clone -q "$NSRC" "$W/nextpnr"
git -C "$W/nextpnr" checkout -q "$PIN"
git -C "$W/nextpnr" apply "$W/c10lp/nextpnr/route-caps.patch"
git -C "$W/nextpnr" apply "$W/c10lp/nextpnr/placer-region.patch"
ln -s "$W/c10lp/nextpnr/uarch" "$W/nextpnr/himbaechel/uarch/c10lp"
sed -i 's/^\(\s*set(HIMBAECHEL_UARCHES .*\))/\1 c10lp)/' "$W/nextpnr/himbaechel/CMakeLists.txt"
grep -q "c10lp)" "$W/nextpnr/himbaechel/CMakeLists.txt" || { echo "STOP: could not add c10lp to HIMBAECHEL_UARCHES"; exit 2; }
cmake -S "$W/nextpnr" -B "$W/nextpnr/build" -G Ninja -DARCH=himbaechel -DHIMBAECHEL_UARCH=c10lp \
      -DCMAKE_BUILD_TYPE=Release > "$W/cmake.log" 2>&1
nice ninja -C "$W/nextpnr/build" -j "$J" nextpnr-himbaechel bbasm > "$W/ninja.log" 2>&1
echo "nextpnr built: $(sha256sum "$W/nextpnr/build/nextpnr-himbaechel" | cut -c1-16)"

# Quartus unreachable from here on
export QUARTUS_BIN=/nonexistent/quartus/bin C10LP_CORPUS=/nonexistent/corpus
# GOALD=1 (goal D's D5, 2026-12-26): goal D settings, compared with data/examples_sha256_goald.txt
EXP=data/examples_sha256.txt
if [ "${GOALD:-0}" = 1 ]; then export C10LP_GOALD=1; EXP=data/examples_sha256_goald.txt; fi
PATH=$(echo "$PATH" | tr ':' '\n' | grep -vi quartus | paste -sd:)
export PATH
cd "$W/c10lp"
mkdir -p out "$W/nextpnr/build-strict/share/himbaechel/c10lp"
cp "$W/nextpnr/build/nextpnr-himbaechel" "$W/nextpnr/build-strict/"
make baseline > "$W/baseline.log" 2>&1
C10LP_STRICT=1 python3 nextpnr/c10lp_arch_gen.py ../nextpnr out/chipdb-strict.bba > "$W/archgen.log" 2>&1
"$W/nextpnr/build/bba/bbasm" --l out/chipdb-strict.bba "$W/nextpnr/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin"
echo "strict chip database: $(sha256sum "$W/nextpnr/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin" | cut -c1-16)"
# the decoder's strict-switch cache (derived, untracked): the independent decode needs it (2026-12-26: a goal-D clone
# test failed on every example at "decode" because nothing had built it)
JOBS=$J python3 flow/sdecode.py build > "$W/sdecode.log" 2>&1
echo "decoder cache: $(tail -1 "$W/sdecode.log" | cut -c1-60)"
ok=0
while read -r t h; do
    [ "$t" = "#" ] && continue
    rc=0
    out=$(C10LP_REGIONS=4,8,9,14 C10LP_STRICTPLACE=1 NPNR_PAR=2 make design V=examples/$t.v TOP=$t STRICT=1 NOCHECK=1 2>&1) || rc=$?
    # certified, decoded and proven (design.py exits non-zero otherwise; review T3)
    cert=$( [ "$rc" -eq 0 ] && echo "$out" | grep -q "decompile: EQUIVALENT (" && echo "$out" | grep -c "certified by construction" || echo 0)
    echo "$out" | grep -E "WARNING|Traceback|Error" | head -3
    got=$( [ -f out/ypnr_$t.rbf ] && sha256sum out/ypnr_$t.rbf | cut -d' ' -f1 || echo none)
    if [ "$cert" -ge 1 ] && [ "$got" = "$h" ]; then echo "$t: certified, byte-identical"; ok=$((ok + 1))
    else echo "$t: FAILED (certified: $cert, sha256 ${got:0:16} vs ${h:0:16})"; fi
done < "$EXP"
LBL=C7; [ "${C10LP_GOALD:-0}" = 1 ] && LBL="goal D, D5"
echo "clone test: $ok / 5 certified and byte-identical ($LBL)"
[ "$ok" -eq 5 ]

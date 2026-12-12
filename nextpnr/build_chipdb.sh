#!/bin/sh
# Regenerate the c10lp chip database from the current models and install it for nextpnr-himbaechel.
# usage: nextpnr/build_chipdb.sh [NEXTPNR_DIR]      (default ../nextpnr, built in NEXTPNR_DIR/build)
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
NPNR=${1:-$HERE/../nextpnr}
# both files are written under a temporary name and renamed into place, so a nextpnr run started meanwhile (parallel
# stress tests) reads the old database or the new one, never a partial file ("Unable to read chipdb")
T=$$
python3 "$HERE/nextpnr/c10lp_arch_gen.py" "$NPNR" "$HERE/out/chipdb-10CL016.bba.$T"
mv -f "$HERE/out/chipdb-10CL016.bba.$T" "$HERE/out/chipdb-10CL016.bba"
mv -f "$HERE/out/chipdb-10CL016.bba.$T.fp" "$HERE/out/chipdb-10CL016.bba.fp"   # its table fingerprint (issue #15)
mkdir -p "$NPNR/build/share/himbaechel/c10lp"
D="$NPNR/build/share/himbaechel/c10lp"
"$NPNR/build/bba/bbasm" --l "$HERE/out/chipdb-10CL016.bba" "$D/chipdb-10CL016.bin.$T"
mv -f "$D/chipdb-10CL016.bin.$T" "$D/chipdb-10CL016.bin"

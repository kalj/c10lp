#!/bin/bash
# D4 board run (needs Karl's green light: board free, nothing on the header). Per design: rebuild in its region, check the
# hash equals the verified one (2026-12-18 14:22), then the board test (its own gate check against Quartus before loading).
# Stops at the first failure. Quartus builds and board loads never overlap.
cd /home/kalle/dev/fpga/vidor4000/c10lp
export C10LP_GOALD=1
while read t r h test; do
  o=$(C10LP_REGIONS=$r C10LP_OUT_REGION=1,1,40,28 C10LP_STRICTPLACE=1 NPNR_PAR=2 timeout 1200 make design V=examples/$t.v TOP=$t STRICT=1 2>&1 || true)
  got=$(sha256sum out/ypnr_$t.rbf | cut -c1-16)
  echo "$o" | grep -q "all checks PASS" || { echo "STOP: $t not certified / checks failed"; exit 1; }
  [ "$got" = "$h" ] || { echo "STOP: $t hash $got != verified $h"; exit 1; }
  echo "== $t ($r, $got): $test"
  timeout 900 python3 hwtests/$test || { echo "STOP: board test failed for $t"; exit 1; }
done <<'L'
blink 33,22,36,24 af5b6c59b16ac424 blinktest.py --fresh
cnt_en 28,16,31,18 38dc295b72c2a47a cntentest.py
cnt_clr 24,12,27,14 ffc56dc8a9827ba9 cntentest.py --clr
pins 17,8,20,10 95aff392c0ab8beb pinstest.py
cnt_sclr 17,24,20,26 ad70af875c9f94ef cntentest.py --sclr
L
echo "D4: all five passed"

#!/bin/bash
# debug wrapper (Tycho 31 Dec: b2 / b6 / b7 blocking nets): the real patched binary with --debug; every run's full log is also kept in /home/kalle/claude-c10lp-workdir/b6-run/npdbg/logs
f=/home/kalle/claude-c10lp-workdir/b6-run/npdbg/logs/$(date +%H%M%S)_$$.log
echo "ARGS $*" > $f; echo "ENV C10LP_REGION=$C10LP_REGION TOP=$C10LP_DBG_TOP" >> $f
/home/kalle/claude-c10lp-workdir/nextpnr-bench/build-strict/nextpnr-himbaechel "$@" --debug 2>&1 | tee -a $f
exit ${PIPESTATUS[0]}

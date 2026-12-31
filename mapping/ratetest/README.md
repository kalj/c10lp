# The rate test (#74, Kepler's proposal, 2026-12-31)

A bit of a mux is decided by which input is selected. So every bit of a switch u -> v must be set always or never when another
source drives v. A bit with a rate in between belongs to a companion (false certificate rd270156).

    export RT_DIR=<empty work directory> RT_CORPUS=<directory of the builds' .rbf + .route.json>
    python3 mapping/ratetest/codes.py                      # the released switches' codes and tiers (C10LP_GOALD tables of this checkout)
    python3 mapping/ratetest/scan.py all 8 $RT_DIR/full.pkl
    cd $RT_DIR && python3 .../judge.py full.pkl 10         # per tier: used as coded?  other drivers: "0 or 1", "mixed", "no other driver"
    python3 .../control.py                                 # 400 planted companion bits: how many are caught

First run, 39,960 builds: 105,000 used switches as coded, 0 mixed; 396 of 400 planted bits caught. Of the 11 planted bits that were
set in all of their switch's uses, 7 were caught: "no other driver" and few uses mean untested, not clean.

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""flow/precheck.py: a changed nextpnr binary stops the build until NEW_BINARY=1, and `make test` / `make strict-db` run the check."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow")]
import precheck as P  # noqa: E402

checks = {}
with tempfile.TemporaryDirectory() as d:
    os.makedirs(os.path.join(d, "build"))
    b = os.path.join(d, "build", "nextpnr-himbaechel")
    checks["no binary is reported"] = "no nextpnr" in (P.binary(d) or "")
    open(b, "w").write("one")
    checks["looking alone records nothing"] = P.binary(d, record=False) is None and not os.path.exists(os.path.join(d, "binary.sha256"))
    checks["the first one is recorded"] = P.binary(d) is None and P.binary(d) is None
    open(b, "w").write("two")
    checks["another one stops"] = "not the recorded" in (P.binary(d) or "") and "not the recorded" in (P.binary(d, record=False) or "")
    checks["NEW_BINARY accepts it"] = P.binary(d, new=True) is None and P.binary(d) is None
mk = open(os.path.join(HERE, "Makefile")).read()
checks["make strict-db checks the binary first"] = "strict-db: out/lo_quartus_0000.rbf\n\t$(GD) NEXTPNR_DIR=$(NEXTPNR_DIR) python3 flow/precheck.py --binary\n" in mk
checks["make test checks the setup first"] = "|| $(GD) NEXTPNR_DIR=$(NEXTPNR_DIR) python3 flow/precheck.py\n\t@set -e; for t" in mk
for k, v in checks.items():
    print("ok:  " if v else "FAIL:", k)
print("PASS" if all(checks.values()) else "FAIL")
sys.exit(not all(checks.values()))

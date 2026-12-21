#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#72 (Kepler): docs/goal_d/existence_validation.json.gz feeds certify's existence guard, so it must be reproducible from
the committed validation records: mapping/valexist.py --check."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.exit(subprocess.run([sys.executable, os.path.join(HERE, "mapping", "valexist.py"), "--check"]).returncode)

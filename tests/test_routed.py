#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The switches of a design's own route, read from the routing constraint file forced on Quartus (strictval.rcf_switches;
Kepler, #74 comment 8239410722)."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import strictval as V  # noqa: E402

T = """signal_name = n10 {
	label = Label_LOCAL_LINE:X27Y2S0I4, LOCAL_LINE:X27Y2S0I4;
	dest = ( n44, DATAD ), route_port = DATAB;

	label = Label_LE_BUFFER:X27Y2S0I8, LE_BUFFER:X27Y2S0I8;
	label = Label_R4:X24Y2S0I20, R4:X24Y2S0I20;
	label = Label_LOCAL_INTERCONNECT:X26Y2S0I10, LOCAL_INTERCONNECT:X26Y2S0I10;
	dest = ( n42, DATAC ), route_port = DATAA;

	branch_point = Label_R4:X24Y2S0I20;
	C4:X23Y0S0I45;
	LOCAL_INTERCONNECT:X24Y0S0I14;
	dest = ( Q~output, I );
}
signal_name = n12 {
	label = Label_LE_BUFFER:X9Y9S0I1, LE_BUFFER:X9Y9S0I1;
	label = Label_C4:X9Y9S0I3, C4:X9Y9S0I3;
}
"""
want = {"LE_BUFFER_X27_Y2_N0_I8->R4_X24_Y2_N0_I20", "R4_X24_Y2_N0_I20->LOCAL_INTERCONNECT_X26_Y2_N0_I10",
        "R4_X24_Y2_N0_I20->C4_X23_Y0_N0_I45", "C4_X23_Y0_N0_I45->LOCAL_INTERCONNECT_X24_Y0_N0_I14",
        "LE_BUFFER_X9_Y9_N0_I1->C4_X9_Y9_N0_I3"}
got = V.rcf_switches(T)
ok = got == want
print("ok:   branches, branch points, bare lines and signal ends" if ok else f"FAIL: extra {got - want}, missing {want - got}")
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

# Source check of the saved sets (Tycho 31 Dec, #108)
**Check:** `snetlist.prove_source(TOP.v, TOP, TOP.json)` from master 45c329e ("Source check: registers whose names synthesis dropped are paired by simulation"). It compares Yosys's netlist with the Verilog source, read without synthesis.

**How it ran:** `srccheck.py`, in its own checkout (c10lp-src), 8 jobs at nice 19, beside ev2.

**Input:** the 15,540 saved sets on benny that have decoded_TOP.v, TOP.json and ypnr_TOP.rbf (the re-proof's list); all 15,540 also have TOP.v, so 0 lack a source.

**Timing:**
- 100 small sets (TOP.json 28–39 KB): 0.1 s each, peak 36 MB.
- 100 big sets (197–415 KB): mean 2.6 s, peak 229 MB.
- The full run took 854 s. Median 0.1 s, 99th percentile 1.6 s, maximum 125 s; peak 310 MB.

**Result** ("certified" is taken from each batch's results file):

| | Proven | Different | Undecided |
|---|---|---|---|
| Certified | 15,490 | **0** | 1 |
| Not certified | 36 | 0 | 0 |
| No record (13 reruns) | 13 | 0 | 0 |
| **Total** | **15,539** | **0** | **1** |

**Undecided:** rd403825 (fill4, goald_fillbig739), certified. 120 registers in the source (always blocks), 114 dffeas. Reason: time, "no answer within 60 s" (125 s in all).

**Asynchronous set or load** (a dffeas whose prn isn't constant 1 or whose aload isn't constant 0): 0 designs.

**Controls:**
- c3_chain1 / c3_chain2 come out proven, as expected: their starting value was lost after synthesis, in our reader.
- A planted operator change in rd103061.v (`^` → `&`) comes out False; the original comes out True.

`results.json.gz` holds the answer, how, seconds, peak MB, async flag and certified status per set, as "dir|top". It holds no netlists.

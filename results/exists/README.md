# Existence record (#77; benny, 2026-12-30)

| File | Content |
|---|---|
| `hops.json.gz` | every hop routed (consecutive path nodes) in any kept .route.json on benny, plus hops honoured when forced but never routed (`hops_all.py`) |
| `never_honoured.json.gz` | hops forced and never honoured nor routed in any record, with refusal counts and directories (`never_honoured.py`) |
| `never_routed.json.gz` | the 1,060 certified hops that rested on zen's forced probes alone and no kept record routed after the first re-force; now per hop the exact-hop forcing status |
| `exforce/` | exact-hop forcing drivers and `perhop.json` (tries / honoured / messages per target) |

**Exact-hop forcing (30 Dec, coordinator):** 1,060 never-routed certified hops + 39 negative controls (hops refused ≥ 10
times and never honoured).
- 1,051 of the 1,060 start at LE_BUFFER slots 26/27 or 30/31 (LE13 / LE15). rcffuzz's planner leaves those slots out
  unless `C10LP_FUZZ_ALLSLOTS=1`, which is why no fuzz build ever routed them.
- tiersample `--farspan 4 --hops` at master 6cb108a with `C10LP_FUZZ_ALLSLOTS=1` (`run2.sh`; 1,689 builds; builds 6,
  controls 2, pack 5): 974 certified hops honoured. tiersample drops hops with no long wire to read along before
  planning; `force120.py` forced those 120 directly (rcffuzz.Planner().net + rcffuzz.build, 6 tries, 144 builds).
- **All 1,060 certified hops honoured; none refused.** 6,708 of 6,884 forced tries honoured; the rest were reroutes or
  failures elsewhere on the path, each hop honoured in other tries.
- **Negative controls:** 31 of 39 refused in every try ("rcf error at hop 1/2", 6–12 tries), 8 never got a path (all at
  the X0 edge), 0 honoured.

Tables after the forcing: 249,649 records, 1,162,932 routed hops, 14,542 forced and never honoured.

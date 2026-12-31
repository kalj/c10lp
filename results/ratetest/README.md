# Rate test (Kepler's mapping/ratetest, research/74-edge2 6dbf73e) on benny's corpus, 31 Dec

**Setup**
- Tables: master 0519121, `flow/sdecode.py build` with both entry flags off: 574,759 strict switches (as Tycho's).
- The worktree that built the 29,433-hop entry had a stale copy with 541,013 switches.
- RT_CORPUS = c10lp/out/fuzz_corpus (161,911 builds).
- Scan: 299 s at 14 jobs, 1.36 GB peak. At 10,000 builds: 18 s, 1.0 GB. At 40,000 builds: 76 s, 0.87 GB.

## 1–2. Released table (`judge_released.log`, MIN 10)
- Every used switch is exactly as coded, in every tier.
- Under the wire's other drivers: **0 mixed**.
- "No other driver": 169 switches in all. By tier: solved 88, rule 48, class 20, driver 7, correlation 5, pooled corner 1, measured here 0.
- On 39,960 builds this was 9,471 / 4,255 / 679 for the three "measured here" tiers.
- Control (`control.log`): 400 of 400 planted companion bits caught, including the 1 set in all of its switch's uses.

## 3. Released switches with no other driver (`released_no_other_driver.json`, hop names only; `nod.py`)
- 167 with uses (2 have none).
- Onward switches seen across uses: 0 / 1 / 2+. Plus whether two uses have disjoint onward sets, which separates every cell from every onward companion.

| Tier | 2+ onward, disjoint pair | 2+ onward, no disjoint pair | 1 onward | 0 onward |
|---|---|---|---|---|
| measured here (correlation) | 2 | 3 | 0 | 0 |
| measured here (driver) | 7 | 0 | 0 | 0 |
| measured for its class | 20 | 0 | 0 | 0 |
| rule | 40 | 3 | 4 | 0 |
| solved for its class | 68 | 0 | 18 | 2 |

**One onward switch in every use: 25 released switches** (7 rule, 18 solved for class). All are on the right-edge R4_X40 wires (`onward switch in every use` in the JSON). The rate test can't separate these.

## 4. The entries
**Edge entry** (rebuilt in c10lp-cs1 at d30e2d9 with the fresh tables: 29,573 hops; Tycho expects 29,463):
- All 29,573 used ≥ 10 times and as coded.
- Every code cell is "0 or 1" under the wire's other drivers: 0 mixed, 0 without another driver.

**M9K inputs** (in_entry_v3, 2,297), over the 17,248 M9K measurement builds (`scan_m9k.py`):
- All used ≥ 10 times and as coded. 2,037 are "0 or 1", 0 mixed.
- 260 have no other driver: R4 → local line 232, C4 → local line 28. The fuzz corpus never drives those local lines either.
- Companion-scan verdicts for the 260: 215 own by variation, 39 own, 6 undecided (out).

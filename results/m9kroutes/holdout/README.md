# m9k-holdout (#106): the M9K output codes on fresh, held-out builds (benny, 30 Dec 22:46 – 31 Dec 00:40)

**Builds** (`driver_run.sh`; worktree at 186edc4, fresh seeds never used for measurement):
- rom2, seeds 7036–7053: 7,056 builds.
- rom2p --placed, seeds 7108–7111: 1,568 builds.
- **8,624 ok, 0 failed** (`builds.txt`).

**Analysis:** `mapping/m9kholdout.py`, pushed to research/106 cbd7317.
- Codes: the 4,045 two-cell output codes with ≥ 10 uses, after m9kown.py.
- The 9 whose cells an uncertified PIP elsewhere claims are held out and counted apart.
- **Deviating sites: 0.** Kepler's 6 were withdrawn (#106 comment 8235445474, a plane-wrap artefact in his tool).

| | sweep pass | too few (< 3 uses) | flag | dual 0 | dual > 0 |
|---|---|---|---|---|---|
| class code (= the site's own), 4,027 | **3,978** | 49 | **0** | **4,027** | **0** |
| held out (uncertified PIP elsewhere), 9 | 9 | 0 | 0 | 9 | 0 |

- All 4,036 tests have K ≥ 10. No code cell is set in the baseline.

**Controls:** A, 24/24 seeded one-frame moves flagged. B, 12/12 seeded always-set cells above 1%.
- The first run had A 21/24 and B 0/0. Both were weaknesses in the seeding, not in the codes:
  - three moves landed on the code's own neighbouring cell;
  - the always-set search (±2 frames, ±4 bytes) found nothing.
- Fixed (move -1 frame instead, search ±40 frames vectorised); the real-hop results are identical. The first script is kept locally.

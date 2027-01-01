# bl5: BACKLOG items 1+2 at master c9090317 (rerun bl5b, 1 Jan 06:05-07:27)

Fresh seeds, default flags, worktree c10lp-bl5, nextpnr-bl5; strict db a49904189ec01a12, tables 89413d1358e6e982 (.fp equal);
examples_check PASS. Same driver as bl4, jobs lowered to 14 + 6 (was 20 + 10) to run beside the #106 work.

| batch | designs | certified | proven equivalent | Quartus bit-identical | false certificates |
|---|---|---|---|---|---|
| wd: 1000 whole-die from 202000 | 1000 | 1000 (100%) | 1000/1000 | 1000/1000 | 0 |
| big: 200 from 204000, SV_MAXREG=120 | 200 | 195 (97%) | 195/195 | 195/195 | 0 |

Not certified (big, 5): each timed out in both regions it tried (causes ["timeout", "timeout"]; rd204014, rd204074, rd204086,
rd204122, rd204146). MemAvailable min 13 GB.
Files: `strictval_goald_benny_bl_wd20270101b.json.gz`, `..._big20270101b.json.gz`, `summary.txt`, `logs/` (all from bl5b).

**The first attempt (04:11, files without "b") is not a result.** Its memory guard stopped it after 30 s (MemAvailable 7 GB beside
the #116 corpus builds), before any design finished; those two JSON files are empty.

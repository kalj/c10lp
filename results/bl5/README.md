# bl5: no result (stopped by its memory guard)

BACKLOG items 1+2 at master c9090317 (strict db a49904189ec01a12, tables 89413d1358e6e982; examples_check PASS).
- Both batches started at 04:11:52. The driver's guard stopped them at 04:12:22: MemAvailable was 7 GB, under 10. Two corpus builds (#116, 20 parallel Quartus builds) were running alongside.
- **No design ran to the end.** The pushed summary and the two JSON files are empty, not a validation result.
- Not rerun: Tycho's RAM validation batch (#106) takes the CPU next. bl5 may be rerun later with the same seeds (wd 202000, big 204000).

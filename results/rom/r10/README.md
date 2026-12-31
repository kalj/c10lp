# ROM validation on the released tables (#106, Tycho, 31 Dec)

research/106-small f434c81: master 4bb6da5 (edge switches in) + the M9K entry, router1 limit 600.
**Correction, 31 Dec 15:10:** this note said the run used `placer-region.patch`. It didn't: `make strict-db` had copied the unpatched nextpnr
(binary e6480e310879e6a0) over the patched one at 12:28, before the run. The certificates don't depend on it; a refusal may.
`mapping/romval.py 185 360000 --jobs 5`: 185 fresh random designs, 5 at each of the 37 usable sites.

- **178 certified, 178 identical to Quartus's build, 0 different.** All 37 sites have an identical design.
- The 7 others found no route in time: X13_Y16 (4), X25_Y14 (2), X13_Y8 (1).
- `retry_cap600.json`: 12 designs that had always timed out, retried with the limit of 600: 8 certified and identical, 4 not certified.
- `identical_per_site.json`: distinct identical designs per site over all of Tycho's runs, on several versions of the code and tables
  (484 designs; fewest: X13_Y16 with 6).
- Not hidden: three trial designs of 31 Dec 07:22 (rv340000, rv340001, rv340003) were certified and differed from Quartus's build. They had constant
  lower address bits, which we connect differently from Quartus; such designs are refused since 7b561df (#110).

# Drivers into the C4 Y0 wires of the 2,449 C4 Y0 -> LI Y1 entry candidates (#74 / #84). Step 1: overlap (benny, 31 Dec ~00:00)

The 2,449 "in" hops start on **1,337 C4 Y0 wires**. Drivers into them were taken from the hops shown to exist
(c10lp-m9kh/out/exists_hops.json.gz, 214,042 build records). Table export at 20dfaa0:

| Driver kind | Status | Hops |
|---|---|---|
| R4 | not priced (no code) | 11,209 (+247 not in the table) |
| C4 | not priced | 2,834 (+88) |
| LE_BUFFER | not priced | 1,907 (+140) |
| LE_BUFFER | **code, "not measured"** | **1,269 (695 wires)** |
| R24 | not priced | 625 (+20); 29 "measured here (correlation)" |
| C16 | not priced | 306 |
| LE_BUFFER | "not: code outside its mux block" | 25 |

These are close to Tycho's counts (1,322 / 708 wires, master). The difference is presumably the table version.

**Overlap of the 1,269 with the 1,466 replicated switches** (`../border-probes/replication/`):

| Replication verdict | Hops |
|---|---|
| confirmed (right code, no far flag) at the bar (≥ 12 honoured, 6 controls) | **44** |
| confirmed, below the bar | 86 |
| far flag | 2 |
| far side undecided | 1 |
| not among the 1,466 | 1,136 |

`step1_overlap.json` lists the 130 confirmed, with honoured builds (7–16), builds and controls.

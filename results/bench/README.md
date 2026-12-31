# Benchmarks (#96)

Real designs through the strict flow: certified by construction, then Quartus's cross-check with our placement and routing. Per-benchmark details are in its folder.

| Benchmark | Source (licence) | Master commit | LUTs | Registers | Longest carry chain | Builds | Certified | Identical to Quartus | Different | Main failure | Source check |
|---|---|---|---|---|---|---|---|---|---|---|---|
| [uart](uart/) | alexforencich/verilog-uart 1b867e5 (MIT) + loopback wrapper | 4bb6da5 | 220 | 102 | 19 | 11 (default regions + 10 boxes) | 3 | 3 | 0 | carry sums at LE13 / LE15 don't route (few certified exits); placement far from the pins; the row above the hole | undecided in 60 s a step; no difference in 100,000 simulated cycles |
| serv | olofk/serv f200eb2 (ISC) | - | about 250 (core; generic synth) | 163 (core) | - | waits for RAM: its register file is a 576 x 2 RAM (1,152 bits); from logic about 1,790 LUTs / 1,340 registers | | | | | |
| picorv32 | - | - | | | | | | | | | |

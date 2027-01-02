# Benchmarks: real designs through strict mode (#96)

What a real design needs, and how far the flow gets with it. "Identical" is the usual comparison with Quartus's build of the same
placement and routing. A new row is added when something changes; old rows stay.

| Date | Design | LEs | Connections | Area | Result | nextpnr's estimate | Quartus timing at 48 MHz | Commit |
|---|---|---|---|---|---|---|---|---|
| 2026-12-31 | UART loopback with a pattern check | 224 | 866 | seven boxes over the chip | 4 of 7 certified, all identical; b4, b9, b10 refused (the left edge and row Y20) | 66–88 MHz | pass, all 4 | b3b30ee |
| 2026-12-31 | **SERV**, bit-serial RISC-V, 8 registers in flip-flops, 16-word program in logic | 975 | 3,864 | X17–39, Y3–15 | **certified, identical, proven from the Verilog source** | 58 MHz | pass | 021b2ca |
| 2026-12-31 | **SERV with a program for the board** (`mkserv.py --board`) | 1,042 | 4,133 | X17–39, Y3–15 | certified, identical, proven from the Verilog source (4062e7f). **On the board: 28 of 28 words right** (`hwtests/servtest.py`: two loads, one reset) | 62 MHz | pass | 0eee17a |
| 2027-01-01 | **SERV with all 32 registers, the register file in a memory block** (`mkserv.py serv32 32`; RAM is in development and off by default, #106) | 338 | 1,191 | M9K X13_Y9, two boxes round it | certified, identical, proven from the Verilog source | 81 MHz | pass | 9bb6d08 |
| 2027-01-01 | **The same with the program for the board** (`mkserv.py --board`, registers in a RAM) | 416 | 1,228 | M9K X13_Y9, two boxes round it | certified, identical, proven from the Verilog source. **On the board: 28 of 28 words right** (`hwtests/servtest.py`: two loads, one reset) | 72 MHz (nextpnr's estimate) | pass | 49f9085 |
| 2026-12-31 | SERV, other areas | 975 | 3,864 | X17–39, Y14–26 | certified, identical, proven from the Verilog source | 76 MHz | pass | 4062e7f |
| 2026-12-31 | SERV, other areas | 975 | 3,864 | X3–25, Y3–15 | certified, identical, proven from the Verilog source | 43 MHz | fail | 4062e7f |
| 2026-12-31 | SERV, other areas | 975 | 3,864 | X28–50, Y3–15 | certified, identical, proven from the Verilog source | 42 MHz | fail | 4062e7f |
| 2026-12-31 | SERV, other areas | 975 | 3,864 | X3–25, Y14–26 | refused: one net can't be routed |  |  | 4062e7f |
| 2027-01-02 | **PicoRV32**, RISC-V, 32 registers in memory blocks, 16-word program in logic | 1,577 | 5,249 branches | X8–44, Y2–27 | **identical, with certified PIPs (switches) only.** Proven from the Verilog source by the joint proof (`C10LP_JOINT=1`, off by default, in development). Not run on the board: too slow for its 48 MHz clock | 27 MHz | fail: 26 MHz in the slowest corner | 6b8d45d |
| 2027-01-02 | PicoRV32 again, with #56's PIPs and the ways out of an LE that 122 aimed designs validated | 1,577 | 5,241 branches | X8–44, Y2–27 | **certified by the flow, identical, proven from the Verilog source** (`C10LP_JOINT=1`, off by default), 20 minutes. **On the board, 13:52: 1,056,000 clock steps right, 0 wrong** (clock stepped by software; `hwtests/steptest.py`) | 41 MHz | fail: 29 MHz in the slowest corner | daba1e0 |
| 2027-01-02 | UART loopback again, in eleven areas | 229 | 673–682 branches | eleven boxes over the chip | **8 of 11 certified, all identical**, proven from the Verilog source; b4, b9, b10 refused (above and around the hole, bottom-left corner). With every PIP the model knows, b10 routes; b4 is too slow and b9 finds no route | 85–97 MHz where printed | pass, all 8 | 43d10d4 |

Counted as `npnr_io.connections()` does: every input of a cell that isn't a constant.

## How to build them

- **SERV:** `bench/mkserv.py` writes one file from a checkout of olofk/serv (ISC); its header has the commands. Build it with
  `C10LP_SLOW_OK=30 C10LP_ROUNDS=1 C10LP_REGIONS="17,3,39,15" python3 flow/design.py serv8.v serv8 --strict`. The default floor of 60 MHz
  (nextpnr's own estimate) was lowered for it; Quartus's timing check decides.
- **UART:** `uart_bench.v` on the `results` branch (alexforencich/verilog-uart, MIT).

## What SERV needed (31 December)

1. Clock enables that serve few registers become logic: a LAB takes one enable, and the register file had one per word.
2. nextpnr's router2 first for designs of more than 600 connections.
3. The proof of the bitstream: the source's own bit numbers (`reg [4:2]`), and the induction over all points at once.
4. The proof of the source: registers that synthesis removes, and bits that nothing reads.

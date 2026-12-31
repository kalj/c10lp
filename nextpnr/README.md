# nextpnr Himbächel uarch for the 10CL016

The chip database comes from c10lp's validated models only (`c10lp_arch_gen.py`), so nextpnr can only produce
routes our assembler can write. `npnr2asm.py` turns nextpnr's result into our route description and runs `asm.py`.

## Setup (once)

```bash
git clone https://github.com/YosysHQ/nextpnr.git ../nextpnr          # next to c10lp
git -C ../nextpnr checkout c54af70                                   # the pinned version (reproducible builds, C7)
git -C ../nextpnr apply "$PWD/nextpnr/route-caps.patch"              # iteration caps: no wall-clock limit decides a route
git -C ../nextpnr apply "$PWD/nextpnr/placer-region.patch"           # a swapped cell stays in its region (#106)
ln -s "$PWD/nextpnr/uarch" ../nextpnr/himbaechel/uarch/c10lp
# add c10lp to the uarch list in ../nextpnr/himbaechel/CMakeLists.txt:
#   set(HIMBAECHEL_UARCHES example gowin xilinx ng-ultra gatemate c10lp)
cmake -G Ninja -S ../nextpnr -B ../nextpnr/build -DARCH=himbaechel -DHIMBAECHEL_UARCH=c10lp -DCMAKE_BUILD_TYPE=Release
ninja -C ../nextpnr/build nextpnr-himbaechel bbasm
```

## Use

```bash
make baseline            # once: the empty design, generated from models (no Quartus)
make npnr-blinky         # chip database -> netlist -> nextpnr -> npnr2asm.py -> out/ypnr_blink.rbf
python3 flow/ycheck.py out/blink.json blink --fresh --timing    # Quartus with nextpnr's placement and routing forced
```

## Names

- `NEXTPNR_DIR` (Makefile, default `../nextpnr`): the nextpnr checkout the chip databases are built into.
- `NEXTPNR_BIN` (environment, read by `npnr_io.py` / `npnr_flow.py`): the binary the flow runs; `flow/design.py` sets it
  to `../nextpnr/build-strict/nextpnr-himbaechel` for strict builds.

## Limits today

- Strict builds (`make design ... STRICT=1`) route only switches the strict database holds (measured or proven-rule);
  placement is confined to region boxes (`C10LP_REGIONS`), with the connectivity-aware LE assignment of
  `strictplace.py`. Whole-chip placement and routing is goal D (STATUS.md).
- One clock per design; a second clock is refused (`c10lp_netlist.py`).
- M9K and multipliers are in the standard database only, not the strict one.
- Timing in the database is calibrated against Quartus's analysis (`out/delays.json`, `C10LP_TIMING`) but not
  signed off; check designs with Quartus (`ycheck.py --timing`).
- A chip database records the tables and settings it was built from (`OUT.bba.fp`); `design.py` refuses one built from
  other tables or settings (rebuild with `make chipdb` / `make strict-db`).

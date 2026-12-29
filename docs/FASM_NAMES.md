# FASM v2 feature names (c10lp, 10CL016)

Our FASM v2 names, for comparison with other Cyclone IV E / 10 LP tools ([Discussion #86](https://github.com/kalj/c10lp/discussions/86); the EP4CE22 side: AssassinK786/ep4ce22-bitstream `docs/fasm2_names.md`). Definitions: `flow/fasmv2.py`; every file the flow writes is read by the standard `fasm` parser (`tests/test_fasm_lib.py`). Example: `docs/fasm_example_cnt_en.fasm` (the cnt_en example, certified, 704 lines).

| Family | Form | Status |
|---|---|---|
| Routing PIP | `<dest>.<src>`, Quartus's wire names whole (`R4_X3_Y3_N0_I19.LE_BUFFER_X6_Y3_N0_I2`); N = 0 on every routing wire, N > 0 only on `IO_DATAIN` | decoded |
| LAB control mux | `LAB_CONTROL_MUX_X_Y_N0_I<k>.LOCAL_INTERCONNECT_X_Y_N0_I<l>` (a PIP) | decoded |
| Output pin mux | `BLOCK_INPUT_MUX_X6_Y0_N0_I10.LOCAL_INTERCONNECT_X6_Y0_N0_I<l>` (a PIP) | decoded (pin D5) |
| Clock path | PIPs `GLOBAL_CLK_H → GLOBAL_CLK_V → SCLK_TO_ROWCLK_BUF → LAB_CLK → BLK_CLK_BUF` (Quartus's names on this die) | decoded (one global, pin E2) |
| LE number | `LAB_X<x>_Y<y>.LE<N>`, N = Quartus's LCCOMB number (0, 2, … 30) | decoded |
| LUT | `LE<N>.LUT.INIT[15:0]` over logical minterms; `LE<N>.LUT.PERM[7:0]`, 2 bits per logical input, input 3 first: logical k drives physical PERM[k] (0 = DATAC, 1 = DATAD, 2 = DATAB, 3 = DATAA) | decoded |
| LE input select | `LE<N>.<DATAA..D>.<LOCAL_INTERCONNECT or LOCAL_LINE wire>` | decoded |
| LE configuration | `LE<N>.USED`, `.FFPAIR`, `.FEEDBACK`, `.OSEL.DIRECT_LINE`, `.OSEL.SECOND_PATH<p>`, `.CTRL.<ENA/SCLR/CLRN>` | decoded |
| Clock bundles | `LAB_X_Y.CLKDIRECT`, `CLOCK.SPINE_X_Y`, `CLOCK.ROW_X_Y`, `CLOCK.TREE_E2` (the bits beside the clock PIPs; to become per line, `.GCLK<g>`) | partial |
| Output path bundle | `OUTPATH.OUT_LE`, `OUTPATH.D5_LINE<l>` | partial |
| Periphery | `PERIPH.F<k>_B<p>_P<b> = 1'b<v>` (E2's clock-input tile, raw bits) | raw |
| Unnamed bits | `RAW.SET_F<f>_B<b>_P<p>` (and `CLEAR`, `UNSET`, `UNCLEAR`); certify refuses any | raw |
| Arithmetic LE | none yet (carry chains: goal F); planned: the EP4CE22 side's `MODE.ARITH` / `CIN.*` form | — |
| M9K contents | `M9K_X<x>_Y<y>.INIT[9215:0]` in **logical** order, layout-free: bit `addr * width + bit` of the memory as the source sees it (a narrower layout's unused bits are 0); the physical cells come from the layout table (`mapping/m9klayout_export.py`) | named (F2, #106; Kepler's proposal) |
| M9K port configuration | `M9K_X_Y.PORT_<A/B>.WIDTH.X<w>` (w = 1, 2, 4, 9, 18, 36), `.DEPTH.D<d>`, `M9K_X_Y.DOUT<k>.REGISTERED`, `M9K_X_Y.MODE.<ROM/SP/SDP>`, `M9K_X_Y.RDW.<NEW_DATA/OLD_DATA>` (read-during-write) | named (F2, #106) |
| M9K port inputs | `M9K_X_Y.PORT_<A/B>.<pin>.<source wire>` (pin = `ADDR<k>`, `DATA<k>`, `WE`, `RE`, `CLK`, `ENA`), a PIP like any other into the block's input mux | named (F2, #106) |

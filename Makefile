# Open flow for the blinky: Verilog -> Yosys -> ypnr.py (pack, place, route, assemble) -> out/ypnr_blink.rbf
#   make baseline      the all-zero design the assembler starts from (out/lo_quartus_0000.rbf), generated from models
#                      plus data/defaults_10cl016.json (no Quartus; checked against the recorded SHA-256)
#   make baseline-quartus  the same file compiled by Quartus instead (the cross-check)
#   make blinky        build the bitstream (no Quartus)
#   make blinky-check  also build the same netlist in Quartus with our placement/routing forced, and diff (needs Quartus)
#   make npnr-blinky   the same design placed and routed by nextpnr-himbaechel (c10lp uarch, ../nextpnr built with it)
#                      -> out/ypnr_blink.rbf; blinky-check then cross-checks that file
#   make npnr-blinky-io  the same with the output pin as a nextpnr cell (pin path library) -> out/ypnr_blink.rbf
#   make npnr-pins     examples/pins.v, D1..D4 in and D5 out, all through the pin path library -> out/ypnr_pins.rbf
#   make npnr-cnt-en   examples/cnt_en.v, a counter with clock enable from D1 -> out/ypnr_cnt_en.rbf
YOSYS ?= yosys

out/blink.json: examples/blink.v
	$(YOSYS) -q -p "read_verilog $<; synth_intel -family cyclone10lp -nodsp -nobram -top blink; write_json $@"

out/lo_quartus_0000.rbf: mapping/basegen.py data/defaults_10cl016.json
	python3 mapping/basegen.py --write $@

# always regenerated and checked (about 1 s): a stale file from elsewhere (an older checkout, a Quartus build) can't
# stand in for it
baseline:
	python3 mapping/basegen.py --write out/lo_quartus_0000.rbf

baseline-quartus:
	python3 flow/baseline.py

out/ypnr_blink.rbf: out/blink.json out/lo_quartus_0000.rbf flow/ypnr.py flow/ynet.py flow/router.py flow/asm.py lib/switchmodel.py
	python3 flow/ypnr.py $< blink

blinky: out/ypnr_blink.rbf

blinky-check: out/ypnr_blink.rbf
	python3 flow/ycheck.py out/blink.json blink

# the nextpnr checkout (a directory; NEXTPNR_BIN, an environment variable, names the binary the flow runs: issue #18)
NEXTPNR_DIR ?= ../nextpnr

npnr-blinky: out/blink.json out/lo_quartus_0000.rbf
	nextpnr/build_chipdb.sh $(NEXTPNR_DIR)
	python3 nextpnr/c10lp_netlist.py out/blink.json blink out/npnr_blink.json
	# a placement nextpnr can route with the hops we know: retry seeds (each run takes well under a second)
	for s in $$(seq 1 60); do $(NEXTPNR_DIR)/build/nextpnr-himbaechel --device 10CL016 --json out/npnr_blink.json \
	    --pre-place nextpnr/region_row.py --seed $$s --write out/npnr_blink_routed.json > out/npnr_blink.log 2>&1 \
	    && echo "nextpnr: routed with seed $$s" && break; done
	python3 nextpnr/npnr2asm.py out/npnr_blink_routed.json out/npnr_blink_side.json blink

# the output pin as a nextpnr cell: D5 reached over the pin path library (mapping/iopaths.py), the output LE at a
# library LE (X6Y4 N24), the rest placed by nextpnr in X4..X8 row 4 (board-tested 2026-11-26, 2.8611 Hz, at commit
# c2f034e; later database changes route it differently, cross-checked exact again)
npnr-blinky-io: out/blink.json out/lo_quartus_0000.rbf
	nextpnr/build_chipdb.sh $(NEXTPNR_DIR)
	python3 nextpnr/c10lp_netlist.py out/blink.json blink out/npnr_blinkio.json --io --out-le 6,4,24
	for s in $$(seq 1 60); do C10LP_REGION=4,4,8,4 $(NEXTPNR_DIR)/build/nextpnr-himbaechel --device 10CL016 \
	    --json out/npnr_blinkio.json --pre-place nextpnr/region_row.py --seed $$s --router router1 \
	    --write out/npnr_blinkio_routed.json > out/npnr_blinkio.log 2>&1 && echo "nextpnr: routed with seed $$s" && break; done
	python3 nextpnr/npnr2asm.py out/npnr_blinkio_routed.json out/npnr_blinkio_side.json blink

# D1..D4 in, D5 out (examples/pins.v): pin-fed LUTs constrained to the LABs the pin path library reaches, nextpnr
# choosing among them (nextpnr/npnr_io.py narrows the sets when a net doesn't route) -> out/ypnr_pins.rbf;
# cross-check: python3 flow/ycheck.py out/pins.json pins --timing --fresh
out/pins.json: examples/pins.v
	$(YOSYS) -q -p "read_verilog $<; synth_intel -family cyclone10lp -nodsp -nobram -top pins; write_json $@"

npnr-pins: out/pins.json out/lo_quartus_0000.rbf
	nextpnr/build_chipdb.sh $(NEXTPNR_DIR)
	python3 nextpnr/c10lp_netlist.py out/pins.json pins out/npnr_pins.json --io --out-le auto
	python3 nextpnr/npnr_io.py out/npnr_pins.json out/npnr_pins_side.json pins --region "4,5,8,8;5,6,7,7;3,4,9,9;2,3,10,10" --seeds 20 --rounds 12

# a 24-bit counter with clock enable from D1 (examples/cnt_en.v): the enable through LAB_CONTROL_MUX slot 2 (ctlmux.json)
# -> out/ypnr_cnt_en.rbf; cross-check: python3 flow/ycheck.py out/cnt_en.json cnt_en --timing --fresh
out/cnt_en.json: examples/cnt_en.v
	$(YOSYS) -q -p "read_verilog $<; synth_intel -family cyclone10lp -nodsp -nobram -top cnt_en; write_json $@"

npnr-cnt-en: out/cnt_en.json out/lo_quartus_0000.rbf
	nextpnr/build_chipdb.sh $(NEXTPNR_DIR)
	python3 nextpnr/c10lp_netlist.py out/cnt_en.json cnt_en out/npnr_cnt_en.json --io --out-le auto
	python3 nextpnr/npnr_io.py out/npnr_cnt_en.json out/npnr_cnt_en_side.json cnt_en --region "4,5,8,8;5,6,7,7;3,4,9,9;2,3,10,10" --seeds 20 --rounds 12

# the same counter with an async clear from D1 instead (examples/cnt_clr.v): CLRN through LAB_CONTROL_MUX slot 0
out/cnt_clr.json: examples/cnt_clr.v
	$(YOSYS) -q -p "read_verilog $<; synth_intel -family cyclone10lp -nodsp -nobram -top cnt_clr; write_json $@"

npnr-cnt-clr: out/cnt_clr.json out/lo_quartus_0000.rbf
	nextpnr/build_chipdb.sh $(NEXTPNR_DIR)
	python3 nextpnr/c10lp_netlist.py out/cnt_clr.json cnt_clr out/npnr_cnt_clr.json --io --out-le auto
	python3 nextpnr/npnr_io.py out/npnr_cnt_clr.json out/npnr_cnt_clr_side.json cnt_clr --region "4,5,8,8;5,6,7,7;3,4,9,9;2,3,10,10" --seeds 20 --rounds 12

# and a sync clear from D1 (examples/cnt_sclr.v: dffeas instances, Yosys folds a behavioural one into the LUTs)
out/cnt_sclr.json: examples/cnt_sclr.v
	$(YOSYS) -q -p "read_verilog $<; synth_intel -family cyclone10lp -nodsp -nobram -top cnt_sclr; write_json $@"

npnr-cnt-sclr: out/cnt_sclr.json out/lo_quartus_0000.rbf
	nextpnr/build_chipdb.sh $(NEXTPNR_DIR)
	python3 nextpnr/c10lp_netlist.py out/cnt_sclr.json cnt_sclr out/npnr_cnt_sclr.json --io --out-le auto
	python3 nextpnr/npnr_io.py out/npnr_cnt_sclr.json out/npnr_cnt_sclr_side.json cnt_sclr --region "4,5,8,8;5,6,7,7;3,4,9,9;2,3,10,10" --seeds 20 --rounds 12

# a combination lock on D1..D4 (examples/lock.v), the second real design
out/lock.json: examples/lock.v
	$(YOSYS) -q -p "read_verilog $<; synth_intel -family cyclone10lp -nodsp -nobram -top lock; write_json $@"

npnr-lock: out/lock.json out/lo_quartus_0000.rbf
	nextpnr/build_chipdb.sh $(NEXTPNR_DIR)
	python3 nextpnr/c10lp_netlist.py out/lock.json lock out/npnr_lock.json --io --out-le auto
	python3 nextpnr/npnr_io.py out/npnr_lock.json out/npnr_lock_side.json lock --region "4,5,8,8;5,6,7,7;3,4,9,9;2,3,10,10" --seeds 20 --rounds 12

# goal E (#93): one mode. `make design` is the strict flow on goal D's tables: a certified file, or a refusal that
# says why. GOALD=0 selects goal C's frozen setup (tag goal-c); C10LP_GOALD in the environment wins over GOALD.
GOALD ?= 1
GD = C10LP_GOALD=$${C10LP_GOALD:-$(GOALD)}

# your own design: make design V=path/to/file.v TOP=module  (ports K, A..D, Q; see flow/design.py)
#   NOCHECK=1: no Quartus cross-check (a certified file needs none; the cross-check is validation)
#   DEV_UNCERTIFIED=1: developers only (fuzzing, probes, goal F's hard blocks): the uncertified model flow; certify
#   refuses under it, so its file never carries a certificate (STRICT=1 is accepted and changes nothing)
design: out/lo_quartus_0000.rbf
	$(GD) $(if $(DEV_UNCERTIFIED),C10LP_DEV_UNCERTIFIED=1) python3 flow/design.py $(V) $(TOP) $(if $(NOCHECK),--no-check) $(if $(DEV_UNCERTIFIED),,--strict)

# the chip databases from the committed tables (no Quartus): the normal one for nextpnr's build directory, the strict
# one (measured and proven switches only) next to a copy of nextpnr in build-strict, as flow/clonetest.sh does
chipdb: out/lo_quartus_0000.rbf
	$(GD) nextpnr/build_chipdb.sh $(NEXTPNR_DIR)

strict-db: out/lo_quartus_0000.rbf
	$(GD) NEXTPNR_DIR=$(NEXTPNR_DIR) python3 flow/precheck.py --binary
	mkdir -p $(NEXTPNR_DIR)/build-strict/share/himbaechel/c10lp
	cp $(NEXTPNR_DIR)/build/nextpnr-himbaechel $(NEXTPNR_DIR)/build-strict/
	$(GD) C10LP_STRICT=1 python3 nextpnr/c10lp_arch_gen.py $(NEXTPNR_DIR) out/chipdb-strict.bba
	$(NEXTPNR_DIR)/build/bba/bbasm --l out/chipdb-strict.bba $(NEXTPNR_DIR)/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin
	@sha256sum $(NEXTPNR_DIR)/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin | cut -c1-16

# every board-tested example through make design's full check (needs Quartus): after any table change
regress: out/lo_quartus_0000.rbf
	python3 flow/regress.py

.PHONY: chipdb strict-db regress design baseline baseline-quartus blinky blinky-check npnr-blinky npnr-blinky-io npnr-pins npnr-cnt-en npnr-cnt-clr npnr-cnt-sclr npnr-lock npnr-rom test whitelist

# M8: a 16-word ROM in an M9K (examples/rom.v, rom.hex): address from D1..D4, D5 = bit 0 xor bit 1 of the word
out/rom.json: examples/rom.v examples/rom.hex
	$(YOSYS) -q -p "read_verilog -lib yosys/c10lp_m9k_bb.v; read_verilog $<; hierarchy -top rom; proc; opt; memory -nomap; memory_libmap -lib yosys/c10lp_m9k.txt; synth_intel -family cyclone10lp -nodsp -nobram -top rom; write_json $@"

npnr-rom: out/rom.json out/lo_quartus_0000.rbf
	nextpnr/build_chipdb.sh $(NEXTPNR_DIR)
	python3 nextpnr/c10lp_netlist.py out/rom.json rom out/npnr_rom.json --io --out-le auto
	python3 nextpnr/npnr_io.py out/npnr_rom.json out/npnr_rom_side.json rom --region "4,5,8,8;5,6,7,7;3,4,9,9;2,3,10,10" --seeds 20 --rounds 12

# unit / regression tests (tests/test_*.py; each exits non-zero on failure), after a check that the caches, the chip database and nextpnr match
# the tables (flow/precheck.py; PRECHECK=0 skips it, for a checkout without nextpnr)
test:
	@[ "$(PRECHECK)" = 0 ] || $(GD) NEXTPNR_DIR=$(NEXTPNR_DIR) python3 flow/precheck.py
	@set -e; for t in tests/test_*.py; do echo "== $$t"; python3 $$t; done

# the .gitignore whitelist of out/ from the tracked files (tests/test_gitignore.py checks they match)
whitelist:
	python3 flow/whitelist.py

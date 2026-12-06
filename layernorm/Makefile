# make vectors | make sim | make stress | make lint
VEC ?= build/vectors

all: lint sim stress

vectors:
	python3 scripts/gen_vectors.py $(VEC)

lint:
	verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC \
	  -Wno-UNUSEDSIGNAL -Wno-BLKSEQ rtl/layernorm.v

build/obj/Vtb_layernorm: rtl/layernorm.v tb/tb_layernorm.sv
	verilator --binary --timing -Wno-fatal -Wno-lint -Wno-style --top-module tb_layernorm \
	  -Mdir build/obj rtl/layernorm.v tb/tb_layernorm.sv >/dev/null

sim: vectors build/obj/Vtb_layernorm
	./build/obj/Vtb_layernorm +dir=$(VEC)

stress: vectors build/obj/Vtb_layernorm
	./build/obj/Vtb_layernorm +dir=$(VEC) +stress

clean:
	rm -rf build

# ---- after the ORFS run (source /home/user/eda/env.sh first) ----
RES   ?= $(FLOW_HOME)/results/asap7/layernorm/base
STDV   = $(FLOW_HOME)/platforms/asap7/verilog/stdcell
SEQV   = $(wildcard $(STDV)/asap7sc7p5t_SEQ_RVT_TT_*.v)
CELLS  = $(filter-out $(SEQV),$(wildcard $(STDV)/asap7sc7p5t_*_RVT_TT_*.v)) build/seq_cells.v

build/seq_cells.v: scripts/gls_cells.sh
	mkdir -p build
	sh scripts/gls_cells.sh $(SEQV) $@

# Gate-level simulation of the routed netlist (Icarus; ASAP7 cell models use UDPs)
gls: vectors build/seq_cells.v
	mkdir -p build
	iverilog -g2012 -DGLS -o build/gls.vvp tb/tb_layernorm.sv $(RES)/6_final.v $(CELLS)
	vvp -n build/gls.vvp +dir=$(VEC)
	vvp -n build/gls.vvp +dir=$(VEC) +stress

# Full-rate gate-level run that dumps a 2000-cycle activity window for power
build/activity.vcd: vectors build/seq_cells.v
	mkdir -p build
	iverilog -g2012 -DGLS -o build/gls.vvp tb/tb_layernorm.sv $(RES)/6_final.v $(CELLS)
	vvp -n build/gls.vvp +dir=$(VEC) +vcd=build/activity.vcd +vcd_cycles=2000

# Multi-corner timing and power on the routed layout
signoff: build/activity.vcd
	for c in TT SS FF; do RES=$(RES) CORNER=$$c VCD=$(abspath build/activity.vcd) \
	  $(OPENROAD_EXE) -exit -no_init orfs/signoff.tcl > build/signoff_$$c.rpt 2>&1; done
	grep -h -E "CORNER|^worst slack|^tns|Total " build/signoff_*.rpt

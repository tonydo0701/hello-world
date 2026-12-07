# Three 16x16 INT8 systolic arrays: weight-, input- and output-stationary.
#   make rtl        RTL regressions (Verilator), full rate + stress, several seeds
#   make lint       Verilator lint
#   make gls        routed-netlist simulation (Icarus), after the ORFS runs
#   make signoff    TT/SS/FF timing and power on the routed layouts
#   SIZE=8 make gls signoff   the same on the 8x8 layouts (orfs/*8.mk)
#   make sta16      16x16: TT/SS/FF timing and power on the global-routed layouts
#                   (16x16 detailed routing needs more than 15 GB of memory)
DESIGNS = ws is os
SIZE   ?=
TBP     = $(if $(SIZE),-P tb.R=$(SIZE) -P tb.C=$(SIZE))
SEEDS  ?= 1 2 3
LINT    = verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-UNUSEDSIGNAL
VFLAGS  = --binary --timing -Wno-fatal -Wno-lint -Wno-style --top-module tb

all: lint rtl

rtl/sa_ws.v rtl/sa_is.v: scripts/mk_stationary.py
	python3 scripts/mk_stationary.py rtl

lint: rtl/sa_ws.v rtl/sa_is.v
	for d in $(DESIGNS); do $(LINT) rtl/sa_$$d.v || exit 1; done

build/ws/Vtb: rtl/sa_ws.v tb/tb_stat.sv
	verilator $(VFLAGS) -Mdir build/ws $^ >/dev/null
build/is/Vtb: rtl/sa_is.v tb/tb_stat.sv
	verilator $(VFLAGS) +define+IS -Mdir build/is $^ >/dev/null
build/os/Vtb: rtl/sa_os.v tb/tb_os.sv
	verilator $(VFLAGS) -Mdir build/os $^ >/dev/null

rtl: build/ws/Vtb build/is/Vtb build/os/Vtb
	@for d in $(DESIGNS); do \
	  ./build/$$d/Vtb | grep -E "utilisation|PASS|FAIL|ERROR|TIMEOUT"; \
	  for s in $(SEEDS); do ./build/$$d/Vtb +stress +seed=$$s | grep -E "utilisation|PASS|FAIL|ERROR|TIMEOUT"; done; \
	done

clean:
	rm -rf build

# ---- after the ORFS runs (source eda/env.sh first) ----
RESD   = $(FLOW_HOME)/results/asap7
STDV   = $(FLOW_HOME)/platforms/asap7/verilog/stdcell
CELLS  = $(STDV)/asap7sc7p5t_AO_RVT_TT_201020.v $(STDV)/asap7sc7p5t_INVBUF_RVT_TT_201020.v \
         $(STDV)/asap7sc7p5t_OA_RVT_TT_201020.v $(STDV)/asap7sc7p5t_SIMPLE_RVT_TT_201020.v \
         build/seq_cells.v

build/seq_cells.v: scripts/gls_cells.sh
	mkdir -p build
	sh scripts/gls_cells.sh $(wildcard $(STDV)/asap7sc7p5t_SEQ_RVT_TT_*.v) $@

gls: build/seq_cells.v
	iverilog -g2012 $(TBP) -DGLS -s tb -o build/gls$(SIZE)_ws.vvp tb/tb_stat.sv $(RESD)/sa_ws$(SIZE)/base/6_final.v $(CELLS)
	iverilog -g2012 $(TBP) -DGLS -DIS -s tb -o build/gls$(SIZE)_is.vvp tb/tb_stat.sv $(RESD)/sa_is$(SIZE)/base/6_final.v $(CELLS)
	iverilog -g2012 $(TBP) -DGLS -s tb -o build/gls$(SIZE)_os.vvp tb/tb_os.sv $(RESD)/sa_os$(SIZE)/base/6_final.v $(CELLS)
	@for d in $(DESIGNS); do \
	  vvp -n build/gls$(SIZE)_$$d.vvp +vcd=build/act$(SIZE)_$$d.vcd | grep -E "utilisation|PASS|FAIL|TIMEOUT"; \
	  vvp -n build/gls$(SIZE)_$$d.vvp +stress +seed=7 | grep -E "utilisation|PASS|FAIL|TIMEOUT"; \
	done

signoff:
	@for d in $(DESIGNS); do for c in TT SS FF; do \
	  RES=$(RESD)/sa_$$d$(SIZE)/base CORNER=$$c VCD=$(abspath build/act$(SIZE)_$$d.vcd) \
	  $(OPENROAD_EXE) -exit -no_init orfs/signoff.tcl > build/signoff$(SIZE)_$${d}_$$c.rpt 2>&1 & \
	done; done; wait

# 16x16 on the global-routed databases (5_1_grt.odb): netlist -> GLS activity -> STA/power
sta16: build/seq_cells.v
	@for d in $(DESIGNS); do \
	  RES=$(RESD)/sa_$$d/base CORNER=TT NETLIST=$(abspath build/grt_$$d.v) \
	  $(OPENROAD_EXE) -exit -no_init orfs/grt_signoff.tcl; \
	done
	iverilog -g2012 -DGLS -s tb -o build/g16_ws.vvp tb/tb_stat.sv build/grt_ws.v $(CELLS)
	iverilog -g2012 -DGLS -DIS -s tb -o build/g16_is.vvp tb/tb_stat.sv build/grt_is.v $(CELLS)
	iverilog -g2012 -DGLS -s tb -o build/g16_os.vvp tb/tb_os.sv build/grt_os.v $(CELLS)
	@for d in $(DESIGNS); do vvp -n build/g16_$$d.vvp +vcd=build/act16_$$d.vcd | grep -E "utilisation|PASS|FAIL"; done
	@for d in $(DESIGNS); do for c in TT SS FF; do \
	  RES=$(RESD)/sa_$$d/base CORNER=$$c VCD=$(abspath build/act16_$$d.vcd) \
	  $(OPENROAD_EXE) -exit -no_init orfs/grt_signoff.tcl > build/sta16_$${d}_$$c.rpt 2>&1; \
	done; done

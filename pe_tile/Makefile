# 8x8 INT8 systolic arrays built from abutted, pre-routed PE tiles (WS, IS, OS).
#   make rtl       RTL regressions (Icarus): full rate + stress, every dataflow
#   make pins      regenerate tile pin plans and array top-level ports/configs
# after the ORFS runs (source eda/env.sh first; tile_*.mk then arr_*.mk):
#   make gls       routed top level + 64 routed tile netlists, same testbenches, VCD
#   make signoff   hierarchical STA (top SPEF + 64 tile SPEFs) and GLS-activity power
DESIGNS = ws is os
IV      = iverilog -g2012
RESD    = $(FLOW_HOME)/results/asap7
STDV    = $(FLOW_HOME)/platforms/asap7/verilog/stdcell
CELLS   = $(STDV)/asap7sc7p5t_AO_RVT_TT_201020.v $(STDV)/asap7sc7p5t_INVBUF_RVT_TT_201020.v \
          $(STDV)/asap7sc7p5t_OA_RVT_TT_201020.v $(STDV)/asap7sc7p5t_SIMPLE_RVT_TT_201020.v \
          build/seq_cells.v
TB_ws   = tb/tb_sa8_stat.sv
TB_is   = -DIS tb/tb_sa8_stat.sv
TB_os   = tb/tb_sa8_os.sv
OK      = grep -E "utilisation|PASS|FAIL|ERROR|TIMEOUT"

all: rtl

pins:
	python3 scripts/mk_pins.py orfs
	python3 scripts/mk_array.py orfs

rtl:
	@mkdir -p build
	@$(IV) -s tb -o build/rtl_ws.vvp $(TB_ws) rtl/pe_ws.v rtl/sa8_ws.v
	@$(IV) -s tb -o build/rtl_is.vvp $(TB_is) rtl/pe_is.v rtl/sa8_is.v
	@$(IV) -s tb -o build/rtl_os.vvp $(TB_os) rtl/pe_os.v rtl/sa8_os.v
	@for d in $(DESIGNS); do echo "-- $$d"; vvp -n build/rtl_$$d.vvp | $(OK); \
	  vvp -n build/rtl_$$d.vvp +stress +seed=3 | $(OK); done

build/seq_cells.v: ../systolic3/scripts/gls_cells.sh
	@mkdir -p build
	sh $< $(wildcard $(STDV)/asap7sc7p5t_SEQ_RVT_TT_*.v) $@

gls: build/seq_cells.v
	$(IV) -DGLS -s tb -o build/gls_ws.vvp $(TB_ws) $(RESD)/tile_ws/base/6_final.v $(RESD)/arr_ws/base/6_final.v $(CELLS)
	$(IV) -DGLS -s tb -o build/gls_is.vvp $(TB_is) $(RESD)/tile_is/base/6_final.v $(RESD)/arr_is/base/6_final.v $(CELLS)
	$(IV) -DGLS -s tb -o build/gls_os.vvp $(TB_os) $(RESD)/tile_os/base/6_final.v $(RESD)/arr_os/base/6_final.v $(CELLS)
	@for d in $(DESIGNS); do echo "-- $$d"; \
	  vvp -n build/gls_$$d.vvp +vcd=build/act_$$d.vcd | $(OK); \
	  vvp -n build/gls_$$d.vvp +stress +seed=7 | $(OK); done

signoff:
	@for d in $(DESIGNS); do \
	  D=$$d VCD=$(abspath build/act_$$d.vcd) $(OPENROAD_EXE) -exit -no_init orfs/arr_signoff.tcl \
	    > build/signoff_$$d.rpt 2>&1 & \
	done; wait; grep -h -E "^====|worst slack|tns|Total  " build/signoff_*.rpt

clean:
	rm -rf build

.PHONY: all pins rtl gls signoff clean

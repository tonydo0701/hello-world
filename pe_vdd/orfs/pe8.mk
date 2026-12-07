# One PE, INT8, ASAP7, built once at 1 GHz (TT, 0.70 V)
PE_HOME := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
export PLATFORM           = asap7
export CORNER             = TC
export DESIGN_NAME        = pe
export DESIGN_NICKNAME    = pe_int8
export VERILOG_FILES      = $(PE_HOME)/rtl/pe.v
export VERILOG_TOP_PARAMS = BW 8
export SDC_FILE           = $(PE_HOME)/orfs/constraint.sdc
export DIE_AREA           = 0 0 16 16
export CORE_AREA          = 1.08 1.08 14.92 14.92
export PLACE_DENSITY      = 0.60
export TNS_END_PERCENT    = 100

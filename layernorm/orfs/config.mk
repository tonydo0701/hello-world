# OpenROAD-flow-scripts config: LayerNorm unit on ASAP7 at 1 GHz.
# Run from $FLOW_HOME:  make DESIGN_CONFIG=<path>/layernorm/orfs/config.mk
LN_HOME := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)

export DESIGN_NAME     = layernorm
export DESIGN_NICKNAME = layernorm
export PLATFORM        = asap7
# Typical corner: TT libraries, 0.70 V
export CORNER          = TC

export VERILOG_FILES   = $(LN_HOME)/rtl/layernorm.v
export SDC_FILE        = $(LN_HOME)/orfs/constraint.sdc

export CORE_UTILIZATION = 45
export PLACE_DENSITY    = 0.60
export TNS_END_PERCENT  = 100

# Row buffers and gamma/beta tables are built from flip-flops on purpose
# (a production version would use SRAM macros for gamma/beta).
export SYNTH_MEMORY_MAX_BITS = 16384

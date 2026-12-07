# OpenROAD-flow-scripts config: is systolic array at 8x8 (fits detailed routing in 15 GB)
SA_HOME := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
export DESIGN_NAME        = sa_is
export DESIGN_NICKNAME    = sa_is8
export VERILOG_FILES      = $(SA_HOME)/rtl/sa_is.v
export VERILOG_TOP_PARAMS = R 8 C 8
include $(SA_HOME)/orfs/common.mk

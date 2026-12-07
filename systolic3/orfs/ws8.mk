# OpenROAD-flow-scripts config: ws systolic array at 8x8 (fits detailed routing in 15 GB)
SA_HOME := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
export DESIGN_NAME        = sa_ws
export DESIGN_NICKNAME    = sa_ws8
export VERILOG_FILES      = $(SA_HOME)/rtl/sa_ws.v
export VERILOG_TOP_PARAMS = R 8 C 8
include $(SA_HOME)/orfs/common.mk

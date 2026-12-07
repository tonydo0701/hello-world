# OpenROAD-flow-scripts config: ws systolic array, ASAP7, 1 GHz
SA_HOME := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
export DESIGN_NAME     = sa_ws
export DESIGN_NICKNAME = sa_ws
export VERILOG_FILES   = $(SA_HOME)/rtl/sa_ws.v
include $(SA_HOME)/orfs/common.mk

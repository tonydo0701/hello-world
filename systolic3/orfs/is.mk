# OpenROAD-flow-scripts config: is systolic array, ASAP7, 1 GHz
SA_HOME := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
export DESIGN_NAME     = sa_is
export DESIGN_NICKNAME = sa_is
export VERILOG_FILES   = $(SA_HOME)/rtl/sa_is.v
include $(SA_HOME)/orfs/common.mk

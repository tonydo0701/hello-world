# OpenROAD-flow-scripts config: os systolic array, ASAP7, 1 GHz
SA_HOME := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
export DESIGN_NAME     = sa_os
export DESIGN_NICKNAME = sa_os
export VERILOG_FILES   = $(SA_HOME)/rtl/sa_os.v
include $(SA_HOME)/orfs/common.mk

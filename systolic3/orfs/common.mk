# Shared settings for the three arrays (identical, so the comparison is fair)
export PLATFORM         = asap7
# Typical corner: TT libraries, 0.70 V, 25 C
export CORNER           = TC
export SDC_FILE         = $(SA_HOME)/orfs/constraint.sdc
export CORE_UTILIZATION = 45
export PLACE_DENSITY    = 0.60
export TNS_END_PERCENT  = 100

# 8x8 array sign-off constraints. Same edge contract as array.sdc, but the feeder/drain
# blocks outside the array are clocked from the same balanced tree, so their flops see
# the same insertion delay as the array's own flops (top-level tree + tile tree). They
# are modelled by a virtual clock; arr_signoff.tcl overrides the placeholder latency
# below with the array's measured min/max insertion (early for capture, late for launch).
create_clock -name core_clock -period 1000 [get_ports clk]
create_clock -name ext_clock  -period 1000
set_clock_latency -min 130 [get_clocks ext_clock]
set_clock_latency -max 143 [get_clocks ext_clock]
set_clock_uncertainty -setup 20 [get_clocks {core_clock ext_clock}]
set_clock_uncertainty -hold  10 [get_clocks {core_clock ext_clock}]
set_clock_transition 25 [get_clocks core_clock]

set ins  [all_inputs -no_clocks]
set outs [all_outputs]
set_input_delay  -max 120 -clock ext_clock $ins
set_input_delay  -min  30 -clock ext_clock $ins
set_driving_cell -lib_cell DFFHQNx1_ASAP7_75t_R -pin QN $ins

set_output_delay -max 880 -clock ext_clock $outs
set_output_delay -min -20 -clock ext_clock $outs
set_load 1.0 $outs
set_max_transition 60 [current_design]

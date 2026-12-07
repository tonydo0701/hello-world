# 8x8 array: edge ports follow the same contract as a tile edge (the feeder block
# outside the array drives inputs from flops and captures outputs in flops).
create_clock -name core_clock -period 1000 [get_ports clk]
set_clock_uncertainty -setup 20 [get_clocks core_clock]
set_clock_uncertainty -hold  10 [get_clocks core_clock]
set_clock_transition 25 [get_clocks core_clock]

set ins  [all_inputs -no_clocks]
set outs [all_outputs]
set_input_delay  -max 120 -clock core_clock $ins
set_input_delay  -min  30 -clock core_clock $ins
set_driving_cell -lib_cell DFFHQNx1_ASAP7_75t_R -pin QN $ins

set_output_delay -max 880 -clock core_clock $outs
set_output_delay -min -20 -clock core_clock $outs
set_load 1.0 $outs
set_max_transition 60 [current_design]

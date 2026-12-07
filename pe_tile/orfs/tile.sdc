# PE tile timing contract (approved plan). Times in ps, loads in fF.
# Inputs come straight from a neighbour tile's flop; outputs go straight to a
# neighbour tile's input pin. Per 1000 ps cycle across a tile edge:
#   source tile flop -> pin <= 100 | inter-tile skew 20 | dest pin -> flop <= 860 | unc. 20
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

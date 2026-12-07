# 1 GHz; inputs and outputs budgeted at 20% of the cycle for the surrounding logic
set clk_period 1000
set clk_io_pct 0.2
create_clock -name core_clock -period $clk_period [get_ports clk]
set non_clock_inputs [all_inputs -no_clocks]
set_input_delay  [expr $clk_period * $clk_io_pct] -clock core_clock $non_clock_inputs
set_output_delay [expr $clk_period * $clk_io_pct] -clock core_clock [all_outputs]

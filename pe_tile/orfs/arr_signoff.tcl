# Hierarchical sign-off of an abutted 8x8 array: the routed top level (clock buffers +
# stubs) plus 64 copies of the routed tile netlist, each with its own extracted SPEF.
# No abstract timing models: every path crossing a tile boundary is timed through the
# real gates and wires on both sides.
# Env: D = ws|is|os, FLOW_HOME, VCD (optional, GLS activity of tb/dut)
set d    $::env(D)
set res  $::env(FLOW_HOME)/results/asap7
set lib  $::env(FLOW_HOME)/platforms/asap7/lib/NLDM
foreach l [list \
    $lib/asap7sc7p5t_AO_RVT_TT_nldm_211120.lib.gz \
    $lib/asap7sc7p5t_INVBUF_RVT_TT_nldm_220122.lib.gz \
    $lib/asap7sc7p5t_OA_RVT_TT_nldm_211120.lib.gz \
    $lib/asap7sc7p5t_SIMPLE_RVT_TT_nldm_211120.lib.gz \
    $lib/asap7sc7p5t_SEQ_RVT_TT_nldm_220123.lib] { read_liberty $l }
read_lef $::env(FLOW_HOME)/platforms/asap7/lef/asap7_tech_1x_201209.lef
foreach f [glob $::env(FLOW_HOME)/platforms/asap7/lef/asap7sc7p5t_28_R_1x_220121a.lef] { read_lef $f }
read_verilog $res/tile_$d/base/6_final.v
read_verilog $res/arr_$d/base/6_final.v
link_design sa8_$d -hier
read_sdc [file dirname [info script]]/array_signoff.sdc
set_propagated_clock [all_clocks]
read_spef $res/arr_$d/base/6_final.spef
set n 0
foreach r {0 1 2 3 4 5 6 7} { foreach c {0 1 2 3 4 5 6 7} {
    read_spef -path "row\[$r\].col\[$c\].pe" $res/tile_$d/base/6_final.spef; incr n } }
puts "read $n tile SPEFs"
# Feeder/drain flops sit on the same clock tree: give ext_clock this array's measured
# insertion range (min/max propagated latency over all register clock pins).
with_output_to_variable lat { report_clock_latency -digits 1 }
regexp {\n\s*([\d.]+)\s+([\d.]+)\s+latency} $lat -> lmin lmax
set_clock_latency -min $lmin [get_clocks ext_clock]
set_clock_latency -max $lmax [get_clocks ext_clock]
puts "ext_clock latency set to array insertion: min $lmin max $lmax ps"

puts "==== sa8_$d  TT 0.7 V 25C  (1 GHz target) ===="
report_worst_slack -max -digits 1
report_worst_slack -min -digits 1
report_tns -digits 1
puts "---- register-to-register only (all tile-internal and tile-to-tile paths) ----"
report_checks -path_delay max -from [all_registers] -to [all_registers] -format full_clock_expanded -digits 1
report_checks -path_delay min -from [all_registers] -to [all_registers] -digits 1 -format end
puts "---- worst setup path ----"
report_checks -path_delay max -format full_clock_expanded -digits 1
puts "---- 10 worst setup endpoints ----"
report_checks -path_delay max -group_path_count 10 -endpoint_path_count 1 -digits 1 -format end
puts "---- worst hold path ----"
report_checks -path_delay min -digits 1
puts "---- clock ----"
report_clock_skew -digits 1
report_clock_min_period
report_clock_latency -digits 1
if {[info exists ::env(VCD)] && $::env(VCD) ne ""} {
    puts "---- power: gate-level simulation activity ($::env(VCD)) ----"
    read_vcd -scope tb/dut $::env(VCD)
    report_power -digits 4
}

# Multi-corner sign-off on the routed layout (OpenROAD / OpenSTA).
# Env: RES = results dir (6_final.*), CORNER = TT|SS|FF, VCD (optional), OUT = report file
set res    $::env(RES)
set corner $::env(CORNER)
set lib    $::env(FLOW_HOME)/platforms/asap7/lib/NLDM
set libs [list \
    $lib/asap7sc7p5t_AO_RVT_${corner}_nldm_211120.lib.gz \
    $lib/asap7sc7p5t_INVBUF_RVT_${corner}_nldm_220122.lib.gz \
    $lib/asap7sc7p5t_OA_RVT_${corner}_nldm_211120.lib.gz \
    $lib/asap7sc7p5t_SIMPLE_RVT_${corner}_nldm_211120.lib.gz \
    $lib/asap7sc7p5t_SEQ_RVT_${corner}_nldm_220123.lib]
foreach l $libs { read_liberty $l }
read_db   $res/6_final.odb
read_sdc  $res/6_final.sdc
read_spef $res/6_final.spef
set_propagated_clock [all_clocks]

puts "==== CORNER $corner ===="
puts "---- setup (max) ----"
report_worst_slack -max -digits 1
report_tns -digits 1
report_checks -path_delay max -group_path_count 1 -format full_clock_expanded -fields {slew cap fanout} -digits 1
puts "---- hold (min) ----"
report_worst_slack -min -digits 1
report_checks -path_delay min -group_path_count 1 -digits 1
puts "---- clock ----"
report_clock_skew
report_clock_min_period
puts "---- power: vectorless (input activity 0.2, propagated) ----"
set_power_activity -input -activity 0.2
report_power -digits 3
if {[info exists ::env(VCD)] && $::env(VCD) ne ""} {
    puts "---- power: gate-level simulation activity ($::env(VCD)) ----"
    read_vcd -scope tb_layernorm/dut $::env(VCD)
    report_power -digits 3
}

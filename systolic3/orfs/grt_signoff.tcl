# Timing/power on a global-routed (not detail-routed) layout: parasitics estimated from
# the global routes. Env: RES (results dir with 5_1_grt.*), CORNER = TT|SS|FF, VCD (optional),
# NETLIST (optional: write the netlist there and exit)
set res    $::env(RES)
set corner $::env(CORNER)
set lib    $::env(FLOW_HOME)/platforms/asap7/lib/NLDM
foreach l [list \
    $lib/asap7sc7p5t_AO_RVT_${corner}_nldm_211120.lib.gz \
    $lib/asap7sc7p5t_INVBUF_RVT_${corner}_nldm_220122.lib.gz \
    $lib/asap7sc7p5t_OA_RVT_${corner}_nldm_211120.lib.gz \
    $lib/asap7sc7p5t_SIMPLE_RVT_${corner}_nldm_211120.lib.gz \
    $lib/asap7sc7p5t_SEQ_RVT_${corner}_nldm_220123.lib] { read_liberty $l }
read_db  $res/5_1_grt.odb
if {[info exists ::env(NETLIST)]} {
    write_verilog -remove_cells {TAPCELL* FILLER* DECAP*} $::env(NETLIST)
    exit
}
read_sdc $res/5_1_grt.sdc
source $::env(FLOW_HOME)/platforms/asap7/setRC.tcl
set_propagated_clock [all_clocks]
estimate_parasitics -global_routing
puts "==== CORNER $corner (global-route parasitics) ===="
report_worst_slack -max -digits 1
report_tns -digits 1
report_checks -path_delay max -group_path_count 1 -digits 1
report_worst_slack -min -digits 1
report_clock_min_period
set_power_activity -input -activity 0.2
puts "---- power: vectorless (input activity 0.2) ----"
report_power -digits 3
if {[info exists ::env(VCD)] && $::env(VCD) ne ""} {
    puts "---- power: gate-level simulation activity ----"
    read_vcd -scope tb/dut $::env(VCD)
    report_power -digits 3
}

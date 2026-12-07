# Array power grid: M1/M2 rails in the clock-buffer column, M7/M8 straps over the
# whole array, dropping onto each tile's M6 power straps (the tile's power pins).
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VDD$} -power
add_global_connection -net {VSS} -inst_pattern {.*} -pin_pattern {^VSS$} -ground
global_connect
set_voltage_domain -name {CORE} -power {VDD} -ground {VSS}
define_pdn_grid -name {top} -voltage_domains {CORE}
add_pdn_stripe -grid {top} -layer {M1} -width {0.018} -pitch {0.54} -offset {0} -followpins
add_pdn_stripe -grid {top} -layer {M2} -width {0.018} -pitch {0.54} -offset {0} -followpins
add_pdn_stripe -grid {top} -layer {M7} -width {0.288} -spacing {0.192} -pitch {5.4} -offset {1.5}
add_pdn_stripe -grid {top} -layer {M8} -width {0.320} -spacing {0.320} -pitch {10.8} -offset {1.6}
add_pdn_connect -grid {top} -layers {M1 M2}
add_pdn_connect -grid {top} -layers {M2 M7}
add_pdn_connect -grid {top} -layers {M7 M8}
define_pdn_grid -name {tiles} -voltage_domains {CORE} -macro -cells $::env(TILE_CELL) -halo {0 0 0 0}
add_pdn_connect -grid {tiles} -layers {M6 M7}

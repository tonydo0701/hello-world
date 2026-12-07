# Abstract LEF for array assembly: obstructions follow the routed shapes (merged), not a
# full-tile blockage, so the array router can reach abutted M4/M5 pins and the M6 clk pin.
# Env: D = ws|is|os
set r $::env(FLOW_HOME)/results/asap7/tile_$::env(D)/base
read_db $r/6_final.odb
write_abstract_lef $r/pe_$::env(D)_shapes.lef

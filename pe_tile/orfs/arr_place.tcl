# Place the 64 PE tiles abutted, all R0, tile (r, c) at (X0 + c*T, Y0 + (R-1-r)*T).
# Env: TILE_SIZE, TILE_X0, TILE_Y0, ARR_R
set block [ord::get_db_block]
set T  $::env(TILE_SIZE)
set X0 $::env(TILE_X0)
set R  $::env(ARR_R)
set Y0 $::env(TILE_Y0)
set n 0
foreach inst [$block getInsts] {
    if {![string match pe_* [[$inst getMaster] getName]]} { continue }
    if {![regexp {row\\?\[(\d+)\\?\]\.col\\?\[(\d+)\\?\]} [$inst getName] -> r c]} {
        error "cannot parse tile name [$inst getName]"
    }
    $inst setOrient R0
    $inst setLocation [ord::microns_to_dbu [expr {$X0 + $c * $T}]] [ord::microns_to_dbu [expr {$Y0 + ($R - 1 - $r) * $T}]]
    $inst setPlacementStatus FIRM
    incr n
}
puts "Placed $n PE tiles by abutment"

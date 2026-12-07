# PRE_GLOBAL_ROUTE hook for the abutted arrays.
# Every array signal net except the clock joins pins that lie on ONE routing track:
#   tile -> tile   a_out/w_out/p_out of one tile touches a_in/w_in/p_in of its neighbour
#                  (mirrored pin coordinates, tiles abutted): the pins already overlap;
#   port -> tile   an array-edge port sits on the same track as the edge tile's pin.
# Each such net gets one fixed straight wire (dbSWire) covering its pins on their own
# layer and track, and is marked special, so the router routes only the clock tree.
# The script refuses any net whose pins are not collinear on a single layer.
set block [ord::get_db_block]
set tech  [ord::get_db_tech]
set n_abut 0; set n_stub 0; set stub_len 0
proc pin_rects {net} {
    set out {}
    foreach it [$net getITerms] {
        set inst [$it getInst]
        if {![string match pe_* [[$inst getMaster] getName]]} { return {} }
        if {[$inst getOrient] ne "R0"} { error "[$inst getName] is not R0" }
        lassign [$inst getLocation] ox oy        ;# R0: absolute = origin + master coords
        foreach mp [[$it getMTerm] getMPins] {
            foreach g [$mp getGeometry] {
                lappend out [list [[$g getTechLayer] getName] [expr {$ox + [$g xMin]}] [expr {$oy + [$g yMin]}] \
                                  [expr {$ox + [$g xMax]}] [expr {$oy + [$g yMax]}]]
            }
        }
    }
    foreach bt [$net getBTerms] {
        foreach bp [$bt getBPins] {
            foreach b [$bp getBoxes] {
                lappend out [list [[$b getTechLayer] getName] [$b xMin] [$b yMin] [$b xMax] [$b yMax]]
            }
        }
    }
    return $out
}
foreach net [$block getNets] {
    if {[$net getSigType] ne "SIGNAL"} { continue }
    if {[llength [$net getITerms]] + [llength [$net getBTerms]] < 2} { continue }
    set rs [pin_rects $net]
    if {$rs eq ""} { continue }          ;# touches a non-tile cell: clock net, routed normally
    set L [lindex $rs 0 0]
    set x0 [lindex $rs 0 1]; set y0 [lindex $rs 0 2]; set x1 [lindex $rs 0 3]; set y1 [lindex $rs 0 4]
    set ok 1
    foreach r $rs {
        lassign $r l a b c d
        if {$l ne $L} { set ok 0 }
        set x0 [expr {min($x0,$a)}]; set y0 [expr {min($y0,$b)}]
        set x1 [expr {max($x1,$c)}]; set y1 [expr {max($y1,$d)}]
    }
    set w [expr {min($x1-$x0, $y1-$y0)}]
    if {!$ok || $w > 24} { error "net [$net getName]: pins not collinear on one layer: $rs" }
    set len [expr {max($x1-$x0, $y1-$y0)}]
    set sw [odb::dbSWire_create $net ROUTED]
    odb::dbSBox_create $sw [$tech findLayer $L] $x0 $y0 $x1 $y1 NONE
    $net setSpecial
    $net setWireOrdered 0
    if {[llength [$net getBTerms]] > 0} { incr n_stub; set stub_len [expr {$stub_len + $len}] } else { incr n_abut }
}
puts [format "arr_stubs: %d tile-to-tile nets joined by abutment, %d port stubs (%.1f um total)" \
    $n_abut $n_stub [expr {$stub_len / 1000.0}]]

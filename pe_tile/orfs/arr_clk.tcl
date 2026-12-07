# PRE_CTS hook for the abutted arrays: the planned clock spine instead of TritonCTS.
#   clk port -> clkspine_root (BUFx24) -> clkspine_row<r> (BUFx24, one per tile row)
#            -> the 8 tile clk pins of that row
# All nine buffers sit in the west clock column: the root mid-height next to the clk port,
# each row buffer level with its row's tile clk pins. Every tile therefore sees two buffer
# stages plus one row net, so tiles differ only by wire length along their row.
# TritonCTS is disabled for this run (clock_tree_synthesis becomes a logged no-op); the
# flow's detailed placement then legalises the nine buffers in the clock column.
set block [ord::get_db_block]
set db    [ord::get_db]
set bufm  [$db findMaster BUFx24_ASAP7_75t_R]
set T     [expr {round($::env(TILE_SIZE) * 1000)}]
set Y0    [expr {round($::env(TILE_Y0) * 1000)}]
set R     $::env(ARR_R)
set clk   [$block findNet clk]
proc mkbuf {m name x y} {
    set i [odb::dbInst_create [ord::get_db_block] $m $name]
    $i setLocation $x $y
    $i setPlacementStatus PLACED
    return $i
}
proc row_y {y} { return [expr {540 + 270 * round(($y - 540) / 270.0)}] }

# tile row of each instance (names look like row\[r\].col\[c\].pe)
proc tile_row {inst} {
    if {[regexp {row\\?\[(\d+)\\?\]\.col} [$inst getName] -> r]} { return $r }
    return -1
}
# clk pin height inside the tile (same for every tile, all R0)
set ty 0
foreach i [$block getInsts] { if {[tile_row $i] >= 0} { set t0 $i; break } }
foreach mp [[[$t0 findITerm clk] getMTerm] getMPins] {
    foreach g [$mp getGeometry] { set ty [expr {([$g yMin] + [$g yMax]) / 2}] }
}
# root next to the clk port
set bt [lindex [$clk getBTerms] 0]
set bp [lindex [$bt getBPins] 0]
set py [lindex [$bp getBoxes] 0]
set py [expr {([$py yMin] + [$py yMax]) / 2}]
set root [mkbuf $bufm clkspine_root 200 [row_y $py]]
set trunk [odb::dbNet_create $block clk_spine]
$trunk setSigType CLOCK
[$root findITerm A] connect $clk
[$root findITerm Y] connect $trunk

for {set r 0} {$r < $R} {incr r} {
    set y [expr {$Y0 + ($R - 1 - $r) * $T + $ty}]
    set b [mkbuf $bufm "clkspine_row$r" 1400 [row_y $y]]
    set n [odb::dbNet_create $block "clk_row$r"]
    $n setSigType CLOCK
    [$b findITerm A] connect $trunk
    [$b findITerm Y] connect $n
    set k 0
    foreach it [$clk getITerms] {
        set inst [$it getInst]
        if {[tile_row $inst] == $r} { $it disconnect; $it connect $n; incr k }
    }
    if {$k != 8 && $k != $::env(ARR_R)} { error "row $r: moved $k tile clk pins" }
}
set left [llength [$clk getITerms]]
if {$left != 1} { error "clk still drives $left instance pins (expected only the root)" }
puts "arr_clk: clock spine built: 1 root + $R row buffers (BUFx24), each row net drives [expr {64 / $R}] tile clk pins"

rename clock_tree_synthesis _orig_clock_tree_synthesis
proc clock_tree_synthesis {args} { puts "arr_clk: TritonCTS skipped (clock spine built by arr_clk.tcl)" }

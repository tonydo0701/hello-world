# PRE_FINAL_REPORT hook: the ASAP7 tech LEF carries no sheet resistance for M8, which the
# IR-drop solver needs. Use M7's value (M8 is wider, so this overestimates M8 drop).
set t [ord::get_db_tech]
set m7 [$t findLayer M7]; set m8 [$t findLayer M8]
if {[$m8 getResistance] <= 0} { $m8 setResistance [$m7 getResistance]; puts "arr_res: M8 R/sq := M7 [$m7 getResistance]" }

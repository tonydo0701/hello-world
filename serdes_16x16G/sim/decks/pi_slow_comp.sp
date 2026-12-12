* phase interpolator: output phase vs code (slow_comp)
.include ../../netlists/models_placeholder.inc
.include ../../netlists/clocking.sp
vdd vdd 0 0.9
vip ip 0 PULSE(0.45 0.85 0 3.100e-11 3.100e-11 3.1500e-11 1.2500e-10)
vin in 0 PULSE(0.85 0.45 0 3.100e-11 3.100e-11 3.1500e-11 1.2500e-10)
vqp qp 0 PULSE(0.45 0.85 3.1250e-11 3.100e-11 3.100e-11 3.1500e-11 1.2500e-10)
vqn qn 0 PULSE(0.85 0.45 3.1250e-11 3.100e-11 3.100e-11 3.1500e-11 1.2500e-10)
x0 ip in qp qn op0 on0 vdd 0 si0 sq0 pi_core
ii0 si0 0 1.500000e-03
iq0 sq0 0 0.000000e+00
x1 ip in qp qn op1 on1 vdd 0 si1 sq1 pi_core
ii1 si1 0 1.429687e-03
iq1 sq1 0 7.031250e-05
x2 ip in qp qn op2 on2 vdd 0 si2 sq2 pi_core
ii2 si2 0 1.359375e-03
iq2 sq2 0 1.406250e-04
x3 ip in qp qn op3 on3 vdd 0 si3 sq3 pi_core
ii3 si3 0 1.300781e-03
iq3 sq3 0 1.992188e-04
x4 ip in qp qn op4 on4 vdd 0 si4 sq4 pi_core
ii4 si4 0 1.230469e-03
iq4 sq4 0 2.695313e-04
x5 ip in qp qn op5 on5 vdd 0 si5 sq5 pi_core
ii5 si5 0 1.171875e-03
iq5 sq5 0 3.281250e-04
x6 ip in qp qn op6 on6 vdd 0 si6 sq6 pi_core
ii6 si6 0 1.125000e-03
iq6 sq6 0 3.750000e-04
x7 ip in qp qn op7 on7 vdd 0 si7 sq7 pi_core
ii7 si7 0 1.078125e-03
iq7 sq7 0 4.218750e-04
x8 ip in qp qn op8 on8 vdd 0 si8 sq8 pi_core
ii8 si8 0 1.042969e-03
iq8 sq8 0 4.570313e-04
x9 ip in qp qn op9 on9 vdd 0 si9 sq9 pi_core
ii9 si9 0 1.019531e-03
iq9 sq9 0 4.804687e-04
x10 ip in qp qn op10 on10 vdd 0 si10 sq10 pi_core
ii10 si10 0 9.843750e-04
iq10 sq10 0 5.156250e-04
x11 ip in qp qn op11 on11 vdd 0 si11 sq11 pi_core
ii11 si11 0 9.609375e-04
iq11 sq11 0 5.390625e-04
x12 ip in qp qn op12 on12 vdd 0 si12 sq12 pi_core
ii12 si12 0 9.375000e-04
iq12 sq12 0 5.625000e-04
x13 ip in qp qn op13 on13 vdd 0 si13 sq13 pi_core
ii13 si13 0 9.140625e-04
iq13 sq13 0 5.859375e-04
x14 ip in qp qn op14 on14 vdd 0 si14 sq14 pi_core
ii14 si14 0 8.906250e-04
iq14 sq14 0 6.093750e-04
x15 ip in qp qn op15 on15 vdd 0 si15 sq15 pi_core
ii15 si15 0 8.671875e-04
iq15 sq15 0 6.328125e-04
x16 ip in qp qn op16 on16 vdd 0 si16 sq16 pi_core
ii16 si16 0 8.320312e-04
iq16 sq16 0 6.679688e-04
x17 ip in qp qn op17 on17 vdd 0 si17 sq17 pi_core
ii17 si17 0 8.085938e-04
iq17 sq17 0 6.914062e-04
x18 ip in qp qn op18 on18 vdd 0 si18 sq18 pi_core
ii18 si18 0 7.734375e-04
iq18 sq18 0 7.265625e-04
x19 ip in qp qn op19 on19 vdd 0 si19 sq19 pi_core
ii19 si19 0 7.265625e-04
iq19 sq19 0 7.734375e-04
x20 ip in qp qn op20 on20 vdd 0 si20 sq20 pi_core
ii20 si20 0 6.914062e-04
iq20 sq20 0 8.085938e-04
x21 ip in qp qn op21 on21 vdd 0 si21 sq21 pi_core
ii21 si21 0 6.445313e-04
iq21 sq21 0 8.554688e-04
x22 ip in qp qn op22 on22 vdd 0 si22 sq22 pi_core
ii22 si22 0 5.976562e-04
iq22 sq22 0 9.023438e-04
x23 ip in qp qn op23 on23 vdd 0 si23 sq23 pi_core
ii23 si23 0 5.507813e-04
iq23 sq23 0 9.492187e-04
x24 ip in qp qn op24 on24 vdd 0 si24 sq24 pi_core
ii24 si24 0 5.039063e-04
iq24 sq24 0 9.960938e-04
x25 ip in qp qn op25 on25 vdd 0 si25 sq25 pi_core
ii25 si25 0 4.570313e-04
iq25 sq25 0 1.042969e-03
x26 ip in qp qn op26 on26 vdd 0 si26 sq26 pi_core
ii26 si26 0 3.984375e-04
iq26 sq26 0 1.101563e-03
x27 ip in qp qn op27 on27 vdd 0 si27 sq27 pi_core
ii27 si27 0 3.398438e-04
iq27 sq27 0 1.160156e-03
x28 ip in qp qn op28 on28 vdd 0 si28 sq28 pi_core
ii28 si28 0 2.695313e-04
iq28 sq28 0 1.230469e-03
x29 ip in qp qn op29 on29 vdd 0 si29 sq29 pi_core
ii29 si29 0 1.992188e-04
iq29 sq29 0 1.300781e-03
x30 ip in qp qn op30 on30 vdd 0 si30 sq30 pi_core
ii30 si30 0 1.289063e-04
iq30 sq30 0 1.371094e-03
x31 ip in qp qn op31 on31 vdd 0 si31 sq31 pi_core
ii31 si31 0 5.859375e-05
iq31 sq31 0 1.441406e-03
x32 ip in qp qn op32 on32 vdd 0 si32 sq32 pi_core
ii32 si32 0 0.000000e+00
iq32 sq32 0 1.500000e-03
.tran 0.05p 7.5000e-10
.control
run
let d0 = v(op0)-v(on0)
let d1 = v(op1)-v(on1)
let d2 = v(op2)-v(on2)
let d3 = v(op3)-v(on3)
let d4 = v(op4)-v(on4)
let d5 = v(op5)-v(on5)
let d6 = v(op6)-v(on6)
let d7 = v(op7)-v(on7)
let d8 = v(op8)-v(on8)
let d9 = v(op9)-v(on9)
let d10 = v(op10)-v(on10)
let d11 = v(op11)-v(on11)
let d12 = v(op12)-v(on12)
let d13 = v(op13)-v(on13)
let d14 = v(op14)-v(on14)
let d15 = v(op15)-v(on15)
let d16 = v(op16)-v(on16)
let d17 = v(op17)-v(on17)
let d18 = v(op18)-v(on18)
let d19 = v(op19)-v(on19)
let d20 = v(op20)-v(on20)
let d21 = v(op21)-v(on21)
let d22 = v(op22)-v(on22)
let d23 = v(op23)-v(on23)
let d24 = v(op24)-v(on24)
let d25 = v(op25)-v(on25)
let d26 = v(op26)-v(on26)
let d27 = v(op27)-v(on27)
let d28 = v(op28)-v(on28)
let d29 = v(op29)-v(on29)
let d30 = v(op30)-v(on30)
let d31 = v(op31)-v(on31)
let d32 = v(op32)-v(on32)
wrdata ../out/pi_slow_comp.dat d0 d1 d2 d3 d4 d5 d6 d7 d8 d9 d10 d11 d12 d13 d14 d15 d16 d17 d18 d19 d20 d21 d22 d23 d24 d25 d26 d27 d28 d29 d30 d31 d32
.endc
.end

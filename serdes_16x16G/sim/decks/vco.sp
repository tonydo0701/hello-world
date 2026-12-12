* LC-VCO: start-up and tuning (cap-bank bands x VTUNE)
.include ../../netlists/models_placeholder.inc
.include ../../netlists/clocking.sp
vddvco vddvco 0 0.9
iref vddvco vbn 6m
mref vbn vbn 0 0 nch w=40u l=0.1u
vt0 vtune0 0 0.0
x0 p0 n0 vtune0 vddvco 0 vbn lc_vco cbank=7.500e-13
ik0 p0 0 PULSE(0 100u 10p 5p 5p 20p 1)
vt1 vtune1 0 0.3
x1 p1 n1 vtune1 vddvco 0 vbn lc_vco cbank=7.500e-13
ik1 p1 0 PULSE(0 100u 10p 5p 5p 20p 1)
vt2 vtune2 0 0.6
x2 p2 n2 vtune2 vddvco 0 vbn lc_vco cbank=7.500e-13
ik2 p2 0 PULSE(0 100u 10p 5p 5p 20p 1)
vt3 vtune3 0 0.9
x3 p3 n3 vtune3 vddvco 0 vbn lc_vco cbank=7.500e-13
ik3 p3 0 PULSE(0 100u 10p 5p 5p 20p 1)
vt4 vtune4 0 0.0
x4 p4 n4 vtune4 vddvco 0 vbn lc_vco cbank=6.000e-13
ik4 p4 0 PULSE(0 100u 10p 5p 5p 20p 1)
vt5 vtune5 0 0.3
x5 p5 n5 vtune5 vddvco 0 vbn lc_vco cbank=6.000e-13
ik5 p5 0 PULSE(0 100u 10p 5p 5p 20p 1)
vt6 vtune6 0 0.6
x6 p6 n6 vtune6 vddvco 0 vbn lc_vco cbank=6.000e-13
ik6 p6 0 PULSE(0 100u 10p 5p 5p 20p 1)
vt7 vtune7 0 0.9
x7 p7 n7 vtune7 vddvco 0 vbn lc_vco cbank=6.000e-13
ik7 p7 0 PULSE(0 100u 10p 5p 5p 20p 1)
vt8 vtune8 0 0.0
x8 p8 n8 vtune8 vddvco 0 vbn lc_vco cbank=4.500e-13
ik8 p8 0 PULSE(0 100u 10p 5p 5p 20p 1)
vt9 vtune9 0 0.3
x9 p9 n9 vtune9 vddvco 0 vbn lc_vco cbank=4.500e-13
ik9 p9 0 PULSE(0 100u 10p 5p 5p 20p 1)
vt10 vtune10 0 0.6
x10 p10 n10 vtune10 vddvco 0 vbn lc_vco cbank=4.500e-13
ik10 p10 0 PULSE(0 100u 10p 5p 5p 20p 1)
vt11 vtune11 0 0.9
x11 p11 n11 vtune11 vddvco 0 vbn lc_vco cbank=4.500e-13
ik11 p11 0 PULSE(0 100u 10p 5p 5p 20p 1)
.tran 0.2p 6n
.control
run
wrdata ../out/vco.dat v(p0)-v(n0) v(p1)-v(n1) v(p2)-v(n2) v(p3)-v(n3) v(p4)-v(n4) v(p5)-v(n5) v(p6)-v(n6) v(p7)-v(n7) v(p8)-v(n8) v(p9)-v(n9) v(p10)-v(n10) v(p11)-v(n11)
.endc
.end

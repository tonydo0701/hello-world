* 3-stage CML repeater chain at 8 GHz, shunt-peaked vs plain RC load
.include ../../netlists/models_placeholder.inc
.include ../../netlists/clocking.sp
.subckt cml_plain inp inn outp outn vdd vss vbn
m1 outn inp s vss nch_lvt w=8u l=30n
m2 outp inn s vss nch_lvt w=8u l=30n
rl1 vdd outn 200
rl2 vdd outp 200
mt s vbn vss vss nch w=10u l=0.1u
.ends
.subckt wire a b
* 400 um of shielded line ~ R 20 ohm, C 80 fF (pi model)
c1 a 0 40f
r1 a b 20
c2 b 0 40f
.ends
vdd vdd 0 0.9
iref vdd vbn 2m
mref vbn vbn 0 0 nch w=10u l=0.1u
vip ip 0 SIN(0.7 0.2 8g)
vin in 0 SIN(0.7 -0.2 8g)
x1 ip in a1p a1n vdd 0 vbn cml_buf
xw1 a1p b1p wire
xw2 a1n b1n wire
x2 b1p b1n a2p a2n vdd 0 vbn cml_buf
xw3 a2p b2p wire
xw4 a2n b2n wire
x3 b2p b2n a3p a3n vdd 0 vbn cml_buf
c3p a3p 0 40f
c3n a3n 0 40f
xq1 ip in q1p q1n vdd 0 vbn cml_plain
xw5 q1p r1p wire
xw6 q1n r1n wire
xq2 r1p r1n q2p q2n vdd 0 vbn cml_plain
xw7 q2p r2p wire
xw8 q2n r2n wire
xq3 r2p r2n q3p q3n vdd 0 vbn cml_plain
c4p q3p 0 40f
c4n q3n 0 40f
.tran 0.2p 2n
.control
run
let vi = v(ip)-v(in)
let vpk = v(a3p)-v(a3n)
let vpl = v(q3p)-v(q3n)
let idd = 0-i(vdd)
wrdata ../out/cml.dat vi vpk vpl idd
.endc
.end

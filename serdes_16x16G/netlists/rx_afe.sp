* ============================================================================
* 16 Gb/s RX analog front end: termination, CTLE, VGA (+ AC testbench)
* ============================================================================
.include models_placeholder.inc

* ---- Input network: T-coil + ESD + 2x50 ohm termination + AC coupling ---------
.subckt rx_input padp padn vinp vinn vcm vdda vss
l1p padp ep 0.21n
l2p ep tp 0.21n
kp l1p l2p 0.5
cbp padp tp 21f
d1p ep vdda dio_esd
d2p vss ep dio_esd
l1n padn en 0.21n
l2n en tn 0.21n
kn l1n l2n 0.5
cbn padn tn 21f
d1n en vdda dio_esd
d2n vss en dio_esd
rtp tp ct 50
rtn tn ct 50
ccm ct vss 2p
cacp tp vinp 1p
cacn tn vinn 1p
rbp vinp vcm 20k
rbn vinn vcm 20k
.ends rx_input

* ---- CTLE: split-tail degenerated pair, R_D + shunt-peaking inductor ------------
* rs/cs are parameters here; in silicon they are 5b / 4b switch banks.
.subckt ctle inp inn outp outn vdda vss vbn rs=150 cs=0.4p
m1 outn inp s1 vss nch_lvt w=16u l=30n
m2 outp inn s2 vss nch_lvt w=16u l=30n
rd1 vdda x1 150
ld1 x1 outn 1.1n
rd2 vdda x2 150
ld2 x2 outp 1.1n
rsd s1 s2 {rs}
csd s1 s2 {cs}
mt1 s1 vbn vss vss nch w=20u l=0.1u
mt2 s2 vbn vss vss nch w=20u l=0.1u
.ends ctle

* ---- VGA: degenerated pair, programmable R_deg / R_L ---------------------------
.subckt vga inp inn outp outn vdda vss vbn rdeg=100 rl=200
m3 outn inp s3 vss nch_lvt w=10u l=30n
m4 outp inn s4 vss nch_lvt w=10u l=30n
rl1 vdda outn {rl}
rl2 vdda outp {rl}
rdg s3 s4 {rdeg}
mt3 s3 vbn vss vss nch w=12u l=0.1u
mt4 s4 vbn vss vss nch w=12u l=0.1u
.ends vga

* ---- AC testbench --------------------------------------------------------------
vdda vdda 0 1.0
vcm  vcm  0 0.65
vbn  vbn  0 0.55
vinp padp 0 dc 0 ac  0.5
vinn padn 0 dc 0 ac -0.5
xin padp padn vinp vinn vcm vdda 0 rx_input
xct vinp vinn cop con vdda 0 vbn ctle rs=150 cs=0.4p
xvg cop con vop von vdda 0 vbn vga
cl1 vop 0 30f
cl2 von 0 30f
.ac dec 50 10meg 30g
.control
run
let hdiff = (v(cop)-v(con))
let hvga  = (v(vop)-v(von))
meas ac g8g find vdb(hdiff) at=8g
meas ac g100m find vdb(hdiff) at=100meg
plot vdb(hdiff) vdb(hvga) xlog
.endc
.end

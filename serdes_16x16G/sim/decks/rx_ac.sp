* RX input network S11 + CTLE/VGA AC response
.include ../../netlists/models_placeholder.inc
.include ../../netlists/rx_afe.sp
vdda vdda 0 1.0
vcm vcm 0 0.65
iref vdda vbn 3m
mref vbn vbn 0 0 nch w=60u l=0.1u
irefv vdda vbnv 2m
mrefv vbnv vbnv 0 0 nch w=40u l=0.1u
* ---- port A: input network WITH T-coil, loaded by one CTLE (pad + bump 130 fF per side)
vsp sp 0 dc 0 ac 1
vsn sn 0 dc 0 ac -1
rsp sp padp 50
rsn sn padn 50
cpadp padp 0 130f
cpadn padn 0 130f
xin padp padn ap an vcm vdda 0 rx_input
xca ap an cap can vdda 0 vbn ctle rs=150 cs=0.4p
* ---- port B: same network with the T-coil removed (inductors ~ 0, no bridge cap)
vqp qp 0 dc 0 ac 1
vqn qn 0 dc 0 ac -1
rqp qp padq 50
rqn qn padqn 50
cqp padq 0 130f
cqn padqn 0 130f
xpl padq padqn bp bn vcm vdda 0 rx_input lt=1p cb=0.001f
xcb bp bn cbp cbn vdda 0 vbn ctle rs=150 cs=0.4p
* ---- CTLE codes, driven directly (ideal differential source at the CTLE gates)
vgp vinp vcm dc 0 ac 0.5
vgn vinn vcm dc 0 ac -0.5
xct1 vinp vinn o1p o1n vdda 0 vbn ctle rs=0.001 cs=0.4p
xct2 vinp vinn o2p o2n vdda 0 vbn ctle rs=75 cs=0.4p
xct3 vinp vinn o3p o3n vdda 0 vbn ctle rs=150 cs=0.4p
xct4 vinp vinn o4p o4n vdda 0 vbn ctle rs=225 cs=0.4p
xct5 vinp vinn o5p o5n vdda 0 vbn ctle rs=300 cs=0.4p
xvg o5p o5n gp gn vdda 0 vbnv vga
cg1 gp 0 40f
cg2 gn 0 40f
cl1 o1p 0 80f
cl2 o1n 0 80f
cl3 o2p 0 80f
cl4 o2n 0 80f
cl5 o3p 0 80f
cl6 o3n 0 80f
cl7 o4p 0 80f
cl8 o4n 0 80f
.control
op
print v(xct3.s1) v(o3p) v(vinp) @m.xct3.m1[id] @m.xct3.mt1[id] v(vbn)
ac dec 60 100meg 40g
let s11 = v(padp)-v(padn)-1
let s11p = v(padq)-v(padqn)-1
let h1 = (v(o1p)-v(o1n))/(v(vinp)-v(vinn))
let h2 = (v(o2p)-v(o2n))/(v(vinp)-v(vinn))
let h3 = (v(o3p)-v(o3n))/(v(vinp)-v(vinn))
let h4 = (v(o4p)-v(o4n))/(v(vinp)-v(vinn))
let h5 = (v(o5p)-v(o5n))/(v(vinp)-v(vinn))
let hv = (v(gp)-v(gn))/(v(vinp)-v(vinn))
wrdata ../out/rx_ac.dat s11 s11p h1 h2 h3 h4 h5 hv
.endc
.end

* ============================================================================
* 16 Gb/s SST TX driver: building blocks
* ============================================================================
.include models_placeholder.inc

* ---- Unit inverter (Wn/Wp = 0.4u/0.6u) scaled by S -------------------------
.subckt inv in out vdd vss S=1
mp out in vdd vdd pch_lvt w={0.6u*S} l=30n
mn out in vss vss nch_lvt w={0.4u*S} l=30n
.ends inv

* ---- Pre-driver: 1x -> 3x -> split 9x (P-gate / N-gate drivers) --------------
* gp drives MP gate, gn drives MN gate. INV3P is P-heavy (fast rise -> turns MP off
* quickly); INV3N is N-heavy (fast fall -> turns MN off quickly): no crowbar overlap.
.subckt predrv in gp gn vdd vss
x1 in  n1 vdd vss inv S=1
x2 n1  n2 vdd vss inv S=3
mp3p gp n2 vdd vdd pch_lvt w=6.3u l=30n
mn3p gp n2 vss vss nch_lvt w=3.0u l=30n
mp3n gn n2 vdd vdd pch_lvt w=4.5u l=30n
mn3n gn n2 vss vss nch_lvt w=4.2u l=30n
.ends predrv

* ---- One SST slice: base devices + 4 binary ZCAL legs per side ----------------
* zp<3:0> active-low enables for P legs, zn<3:0> active-high enables for N legs.
* Leg gating: each leg transistor has a series enable switch (sized 2x the leg).
.subckt sst_slice gp gn out vddtx vss zp0 zp1 zp2 zp3 zn0 zn1 zn2 zn3
* pull-up
mpb  dp  gp vddtx vddtx pch_lvt w=4.8u l=30n
mp0  dp  gp sp0   vddtx pch_lvt w=0.2u l=30n
mp0e sp0 zp0 vddtx vddtx pch_lvt w=0.4u l=30n
mp1  dp  gp sp1   vddtx pch_lvt w=0.4u l=30n
mp1e sp1 zp1 vddtx vddtx pch_lvt w=0.8u l=30n
mp2  dp  gp sp2   vddtx pch_lvt w=0.8u l=30n
mp2e sp2 zp2 vddtx vddtx pch_lvt w=1.6u l=30n
mp3  dp  gp sp3   vddtx pch_lvt w=1.6u l=30n
mp3e sp3 zp3 vddtx vddtx pch_lvt w=3.2u l=30n
rp   dp  out 1.2k
* pull-down
mnb  dn  gn vss vss nch_lvt w=2.4u l=30n
mn0  dn  gn sn0 vss nch_lvt w=0.1u l=30n
mn0e sn0 zn0 vss vss nch_lvt w=0.2u l=30n
mn1  dn  gn sn1 vss nch_lvt w=0.2u l=30n
mn1e sn1 zn1 vss vss nch_lvt w=0.4u l=30n
mn2  dn  gn sn2 vss nch_lvt w=0.4u l=30n
mn2e sn2 zn2 vss vss nch_lvt w=0.8u l=30n
mn3  dn  gn sn3 vss nch_lvt w=0.8u l=30n
mn3e sn3 zn3 vss vss nch_lvt w=1.6u l=30n
rn   dn  out 1.2k
.ends sst_slice

* ---- Slice with its own pre-driver (the unit that is replicated 30x per side) --
.subckt sst_unit din out vddtx vdd vss zp0 zp1 zp2 zp3 zn0 zn1 zn2 zn3
xpd din gp gn vdd vss predrv
xsl gp gn out vddtx vss zp0 zp1 zp2 zp3 zn0 zn1 zn2 zn3 sst_slice
.ends sst_unit

* ---- Half-rate 2:1 final mux: OUT = EVEN*CK + ODD*CKB --------------------------
.subckt nand2 a b y vdd vss
mpa y a vdd vdd pch_lvt w=1.2u l=30n
mpb y b vdd vdd pch_lvt w=1.2u l=30n
mna y a x   vss nch_lvt w=1.6u l=30n
mnb x b vss vss nch_lvt w=1.6u l=30n
.ends nand2
.subckt mux21 even odd_l ck ckb out vdd vss
* odd_l = D_ODD after the CK-transparent latch (latch not shown)
xn1 even  ck  y1 vdd vss nand2
xn2 odd_l ckb y2 vdd vss nand2
xn3 y1 y2 out vdd vss nand2
.ends mux21

* ---- Driver, one side, example tap map (preset P3: 3 / 22 / 5 slices) ----------
* dpre = inverted d[n+1], dmain = d[n], dpost = inverted d[n-1] (all at 16 Gb/s)
.subckt tx_side dpre dmain dpost pad vddtx vdd vss zp0 zp1 zp2 zp3 zn0 zn1 zn2 zn3
xpre  dpre  bus vddtx vdd vss zp0 zp1 zp2 zp3 zn0 zn1 zn2 zn3 sst_unit m=3
xmain dmain bus vddtx vdd vss zp0 zp1 zp2 zp3 zn0 zn1 zn2 zn3 sst_unit m=22
xpost dpost bus vddtx vdd vss zp0 zp1 zp2 zp3 zn0 zn1 zn2 zn3 sst_unit m=5
* bridged T-coil: bus -L2- ctap -L1- pad, ESD on ctap (coupling k=0.5, C_B=21f)
l2 bus ctap 0.21n
l1 ctap pad 0.21n
k12 l1 l2 0.5
cb bus pad 21f
cesd ctap vss 250f
.ends tx_side

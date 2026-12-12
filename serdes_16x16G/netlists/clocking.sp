* ============================================================================
* Clocking cells: CML repeater, LC-VCO core, phase interpolator core
* ============================================================================
.include models_placeholder.inc

* ---- Shunt-peaked CML clock buffer (spine repeater / lane tap) ------------------
.subckt cml_buf inp inn outp outn vdd vss vbn
m1 outn inp s vss nch_lvt w=8u l=30n
m2 outp inn s vss nch_lvt w=8u l=30n
rl1 vdd a1 200
ll1 a1 outn 0.8n
rl2 vdd a2 200
ll2 a2 outp 0.8n
mt s vbn vss vss nch w=10u l=0.1u
.ends cml_buf

* ---- LC-VCO core (8 GHz) ---------------------------------------------------------
* Centre-tapped inductor modelled as two coupled halves; tank Q set by rp.
* Cap bank shown as one capacitor (cbank) - in silicon: 5b switched MIM.
.subckt lc_vco vcop vcon vtune vddvco vss vbn cbank=0.55p
lh1 vddvco vcop 0.15n
lh2 vcon vddvco 0.15n
klc lh1 lh2 0.5
rpar vcop vcon 680
* rpar = 2 x R_p (Q ~ 15 at 8 GHz) - lumped tank loss
cbk vcop vcon {cbank}
* varactor pair (accumulation-mode MOS in silicon): junction-varactor stand-in,
* reverse-biased by (tank DC ~ VDDVCO) - VTUNE, so C falls as VTUNE falls.
dv1 vt vcop dvar
dv2 vt vcon dvar
rvt vtune vt 10k
m1 vcop vcon tail vss nch_lvt w=12u l=30n
m2 vcon vcop tail vss nch_lvt w=12u l=30n
mt tail vbn vss vss nch w=40u l=0.1u
ctail tail vss 2p
.ends lc_vco
* Note: lh1 (VDD->VCOP) and lh2 (VCON->VDD) are wound so their mutual adds for the
* differential current: L_diff = 2*0.15n*(1+0.5) = 0.45 nH.

* ---- Phase interpolator core (one quadrant pair, current-summing) ----------------
* itail_i/itail_q are the DAC currents (I0*w_I, I0*w_Q); supplied externally.
.subckt pi_core ip in qp qn outp outn vdd vss si sq
mai outn ip si vss nch_lvt w=4u l=30n
mbi outp in si vss nch_lvt w=4u l=30n
maq outn qp sq vss nch_lvt w=4u l=30n
mbq outp qn sq vss nch_lvt w=4u l=30n
rl1 vdd outn 250
rl2 vdd outp 250
cl1 outn vss 60f
cl2 outp vss 60f
.ends pi_core
* Example: code k in 0..31 within quadrant 0, I0 = 1.5 mA
* ii si 0 dc {1.5m*(1-k/32)}
* iq sq 0 dc {1.5m*k/32}

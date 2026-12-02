# Device & block characterisation - sky130

SkyWater SKY130 open PDK (Apache-2.0); 1.8 V core devices. Used to validate the flow with real corner/mismatch models.

VDD = 1.8 V, Lmin = 0.15 um. Simulator: ngspice. Netlists of every testbench: `netlists/`. Raw numbers: `summary.json`.

## 1. Devices

### gm/Id operating points (TT, 27 C, Vds = VDD/2)

| Device | L [um] | gm/Id [1/V] | ft [GHz] | Id/W [uA/um] | gm/gds | Vgs [V] |
|---|---|---|---|---|---|---|
| nmos | 0.15 | 10 | 49.2 | 23.5 | 18.0 | 0.860 |
| nmos | 0.15 | 15 | 21.5 | 6.2 | 20.3 | 0.750 |
| nmos | 0.3 | 10 | 12.2 | 12.7 | 60.7 | 0.830 |
| nmos | 0.3 | 15 | 6.4 | 4.3 | 67.3 | 0.740 |
| nmos | 0.5 | 10 | 4.9 | 8.8 | 90.4 | 0.820 |
| nmos | 0.5 | 15 | 2.5 | 2.6 | 112.1 | 0.720 |
| pmos | 0.15 | 10 | 8.6 | 5.1 | 9.2 | 0.820 |
| pmos | 0.15 | 15 | not reachable (max gm/Id = 14.3 above 0.1 uA/um) | | | |
| pmos | 0.3 | 10 | 3.5 | 3.8 | 56.8 | 1.070 |
| pmos | 0.3 | 15 | 1.3 | 0.8 | 65.1 | 0.940 |
| pmos | 0.5 | 10 | 1.4 | 2.4 | 104.4 | 1.120 |
| pmos | 0.5 | 15 | 0.6 | 0.5 | 130.8 | 1.000 |

### Noise (W = 4 um, L = Lmin, Vov = 0.15 V)

| Device | gm [mS] | Id [uA] | gamma | 1/f corner |
|---|---|---|---|---|
| nmos | 1.26 | 143 | 1.62 | 251 MHz |
| pmos | 0.21 | 22 | 1.18 | 1 MHz |

### Local mismatch (100 MC instances per size, `sky130` *_mm models)

| Device | sizes W/L [um] | sigma Vgs@const-I [mV] | A_VT [mV*um] | sigma dId/Id (strong inv.) | A_beta [%*um] |
|---|---|---|---|---|---|
| nmos | 1/0.15, 2/0.15, 4/0.15, 2/0.5, 8/0.5 | 15.1, 11.0, 10.7, 6.3, 3.0 | **6.25** | 2.00%, 1.30%, 0.88%, 0.79%, 0.34% | 0.74 |
| pmos | 1/0.15, 2/0.15, 4/0.15, 2/0.5, 8/0.5 | 23.8, 18.6, 11.3, 8.8, 3.9 | **9.35** | 4.27%, 3.33%, 2.04%, 2.20%, 1.00% | 1.74 |

### Unit capacitor mismatch

| Type | sizes | C mean [fF] | sigma dC/C [%] | A_C [%*um] |
|---|---|---|---|---|
| MIM | (2, 2), (3, 3), (4, 4), (6, 6), (8, 8) | 9.30, 19.98, 34.63, 75.95, 133.20 | 1.578, 0.764, 0.723, 0.470, 0.342 | **2.88** |
| MOM | 1, 2, 4, 8, 16 | 4.64, 9.28, 18.56, 37.11, 74.24 | 0.363, 0.302, 0.203, 0.138, 0.092 | **1.29** |

MOM sizes are numbers of parallel unit cells (the PDK cell has a fixed geometry). The extracted MIM A_C can be compared with the coefficient written in the model file (2.8 %*um) as a check of the extraction.

### Capacitor process/temperature corners (one 4x4 um MIM cell, one MOM cell)

The sky130 cap models have zero temperature coefficient, so only the process corner moves the value (MIM -16/+15 %, MOM -29/+30 %).

| Corner@T | MIM [fF] | MOM [fF] |
|---|---|---|
| rc_typ@-40C | 34.62 | 4.640 |
| rc_typ@27C | 34.62 | 4.640 |
| rc_typ@125C | 34.62 | 4.640 |
| rc_hh@-40C | 39.95 | 6.045 |
| rc_hh@27C | 39.95 | 6.045 |
| rc_hh@125C | 39.95 | 6.045 |
| rc_ll@-40C | 29.22 | 3.273 |
| rc_ll@27C | 29.22 | 3.273 |
| rc_ll@125C | 29.22 | 3.273 |

### Device PVT (fixed |Vgs| = Vth(TT) + 0.15 V, W=1/2 um, Lmin)

| Corner | T | nmos Id [uA] | nmos ft [GHz] | pmos Id [uA] | pmos ft [GHz] |
|---|---|---|---|---|---|
| tt | -40 | 33.7 | 65.5 | 1.2 | 2.1 |
| tt | 27 | 39.4 | 62.3 | 10.0 | 8.5 |
| tt | 125 | 44.5 | 58.6 | 35.6 | 14.5 |
| ff | -40 | 70.6 | 98.7 | 11.3 | 11.4 |
| ff | 27 | 73.4 | 89.9 | 28.0 | 15.7 |
| ff | 125 | 74.2 | 81.6 | 53.5 | 18.1 |
| ss | -40 | 13.7 | 34.7 | 0.1 | 0.2 |
| ss | 27 | 19.1 | 37.0 | 2.9 | 3.4 |
| ss | 125 | 24.8 | 37.7 | 22.6 | 10.9 |
| fs | -40 | 9.4 | 25.8 | 18.3 | 15.2 |
| fs | 27 | 14.4 | 29.8 | 36.1 | 18.4 |
| fs | 125 | 20.2 | 31.8 | 60.2 | 19.5 |
| sf | -40 | 81.0 | 106.4 | 0.1 | 0.1 |
| sf | 27 | 82.6 | 96.8 | 1.7 | 2.2 |
| sf | 125 | 82.3 | 87.7 | 16.7 | 8.8 |

## 2. Blocks

### Sampling switch (W = 10 um, L = Lmin, Cs = 100 fF, Vcm = 0.5 V, 0.25 V peak, track mode @ 1 GHz)

| Style | Ron @ Vcm | tau = Ron*Cs | BW | HD2 | HD3 | held error range (charge inj. + feedthrough) |
|---|---|---|---|---|---|---|
| nmos | 111 ohm | 11.1 ps | 13.5 GHz | -33.4 dBc | -44.3 dBc | -76.1 .. -59.6 mV |
| cmos | 111 ohm | 11.1 ps | 12.8 GHz | -32.8 dBc | -43.4 dBc | -52.6 .. -28.9 mV |
| bootstrap | 67 ohm | 6.7 ps | 21.6 GHz | -65.1 dBc | -81.1 dBc | -100.5 .. -86.2 mV |

'bootstrap' uses an ideal bootstrap gate drive (Vg = Vin + VDD): it bounds what a real bootstrap circuit can reach; the real bootstrap block is a next step.

### CDAC driver (inverter, Wp = 2 Wn, C_load = 100 fF)

| Wn [um] | delay | t_settle 6/7/8 b | tau_eff | energy |
|---|---|---|---|---|
| 1 | 269.2 ps | 1016 / 1124 / 1231 ps | 154.7 ps | 337 fJ |
| 2 | 149.2 ps | 522 / 575 / 628 ps | 76.8 ps | 347 fJ |
| 4 | 85.5 ps | 274 / 301 / 328 ps | 39.1 ps | 369 fJ |
| 8 | 54.2 ps | 157 / 172 / 187 ps | 21.9 ps | 410 fJ |
| 16 | 37.7 ps | 99 / 108 / 118 ps | 13.8 ps | 491 fJ |

### Source-follower buffer (TT)

W_in = 20.0 um, I = 1.09 mA (1.96 mW), C_L = 200 fF: gain 0.840, BW 6.88 GHz, HD2 -53.0 dBc, HD3 -65.8 dBc at 1 GHz / 0.2 V peak, output noise 181 uV rms (to 3x BW), V(out) = 0.54 V. Single-ended: a differential pair would cancel most of HD2. Gain < 1 is the body effect of the NMOS follower (bulk at ground).

### StrongARM comparator (TT)

Regeneration tau = **29.0 ps**, delay = 9.1 ps + tau*ln(1 V/dV) (e.g. 209 ps at 1 mV), energy 48 fJ per decision. Offset (local mismatch MC, 40 instances, 1.0 mV resolution): **sigma = 10.2 mV**, mean -0.5 mV.

Cross-check: input pair alone from device A_VT predicts sqrt(2)*A_VT/sqrt(WL) = 11.4 mV.

Comparator *noise* needs a transient-noise / periodic-noise analysis (Spectre trnoise / pnoise); ngspice has no transient device noise, so it is not extracted here.

### PVT summary (11 cases: 5 corners, T and VDD extremes at TT, 2 worst combos)

| Metric | TT | min | max | worst case |
|---|---|---|---|---|
| switch tau [ps] | 6.69 | 3.75 | 13.23 | ss/125C/0.90VDD |
| FO4 [ps] | 56.14 | 34.28 | 96.65 | ss/125C/0.90VDD |
| driver tau [ps] | 39.10 | 26.40 | 56.84 | ss/125C/0.90VDD |
| buffer BW [GHz] | 6.88 | 4.51 | 10.79 | ss/125C/0.90VDD |
| buffer HD3 [dBc] | -65.84 | -70.12 | -62.32 | ss/125C/0.90VDD |
| comparator tau [ps] | 28.98 | 15.31 | 47.35 | ss/27C/1.00VDD |

## 3. Extracted system-model parameters

| ProcessParams field | value | source |
|---|---|---|
| t_logic | 253.96 ps | 3 x FO4 + CDAC-driver delay (assumption: 3 FO4 of SAR logic per bit) |
| t_comp0 | 12.15 ps | StrongARM delay fit intercept |
| tau_comp | 28.98 ps | StrongARM delay-vs-dV slope |
| v_comp_out | 0.9 | VDD/2 (decision threshold) |
| tau_dac | 39.10 ps | CDAC driver tail tau (Wn = 4 um, 100 fF) |
| tau_track | 6.69 ps | bootstrap switch Ron x Cs (100 fF) |
| t_reset | 224.56 ps | 4 x FO4 (assumption) |
| cap_unit | 4.64 fF | MOM unit cell |
| a_cap | 0.003635 | MOM unit-cell sigma(dC/C) |
| temperature | 300 | - |

SAR core speed with these numbers (synchronous model of Phase A/B):

| N | t_DAC | t_comp | t_bit | t_conv | fs_core,max |
|---|---|---|---|---|---|
| 6 | 190 ps | 210 ps | 654 ps | 4179 ps | 239 MS/s |
| 7 | 217 ps | 230 ps | 701 ps | 5168 ps | 194 MS/s |
| 8 | 244 ps | 250 ps | 748 ps | 6251 ps | 160 MS/s |

### Check against the Phase B 1-dB tolerances

| N | Item | value | limit | OK | action |
|---|---|---|---|---|---|
| 6 | unit-cap mismatch sigma | 0.36 % | 4.9 % | yes | unit cap can shrink |
| 6 | Cs (2^N units) vs kT/C min | 297.1 fF | 1.6 fF | yes | oversized for kT/C |
| 6 | comparator offset (pre-cal) | 0.65 LSB | 0.15 LSB | **no** | calibrate by 4x |
| 6 | buffer HD3 | -65.84 dBc | -47.20 dBc | yes |  |
| 6 | sampling switch HD3 | -81.13 dBc | -47.20 dBc | yes |  |
| 7 | unit-cap mismatch sigma | 0.36 % | 3.3 % | yes | unit cap can shrink |
| 7 | Cs (2^N units) vs kT/C min | 594.1 fF | 6.0 fF | yes | oversized for kT/C |
| 7 | comparator offset (pre-cal) | 1.30 LSB | 0.15 LSB | **no** | calibrate by 9x |
| 7 | buffer HD3 | -65.84 dBc | -48.20 dBc | yes |  |
| 7 | sampling switch HD3 | -81.13 dBc | -48.20 dBc | yes |  |
| 8 | unit-cap mismatch sigma | 0.36 % | 2.3 % | yes | unit cap can shrink |
| 8 | Cs (2^N units) vs kT/C min | 1188.3 fF | 25.0 fF | yes | oversized for kT/C |
| 8 | comparator offset (pre-cal) | 2.61 LSB | 0.15 LSB | **no** | calibrate by 17x |
| 8 | buffer HD3 | -65.84 dBc | -54.20 dBc | yes |  |
| 8 | sampling switch HD3 | -81.13 dBc | -54.20 dBc | yes |  |

# 4. Clock generation and distribution (clock tree)

One central LC-PLL makes a low-jitter 8 GHz clock. A center-fed CML spine
carries it to all 16 lanes. Each lane then builds the clocks it needs locally:

```
                         ┌───────────────────── per lane (×16) ─────────────────────────────┐
REFCLK ─► LC-PLL ─► splitter ─► CML spine ─► tap buffer ─┬─► CML2CMOS ─► DCC ─► CK8/CK8B ─► TX final mux
100 MHz   8 GHz      (centre)   (2 arms × 8 lanes)        │                       └─► ÷2÷2÷2÷2 ─► serializer
                                                         └─► ILRO (I/Q) ─┬─► PI_D ─► CML2CMOS+DCC ─► CK_D 0°/180°
                                                                         └─► PI_E ─► CML2CMOS+DCC ─► CK_E 90°/270°
                                                                               ▲ code (BB-CDR)
```

Design rules for the tree:

* **Distribute one differential 8 GHz phase only.** The 4 phases the RX needs
  are made locally, so no I/Q skew can build up along a 1.6 mm wire.
* **Use CML on the long wires and CMOS only at the last ≈ 100 µm.** CML has
  constant supply current and a small swing, which gives ≈ 5–10× lower
  supply-induced jitter than CMOS inverter chains.
* **Fix the duty cycle (TX) and quadrature (RX) locally with calibration
  loops,** because half-rate turns both directly into UI error.

---

## 4.1 LC-PLL

```
REFCLK ─► PFD ─► CP (400 µA) ─┬─► VCO (LC, 8 GHz) ─┬─► to splitter
100 MHz    ▲                  R=5k                 │
           │                  C1=64p   C2=6.4p     │
           │                  │        │           │
           │                 GND      GND          │
           └──── ÷20 (CMOS) ◄── ÷2 (CML) ◄── ÷2 (CML) ◄┘      N = 2·2·20 = 80
```

| Parameter | Value |
|---|---|
| Type | Integer-N, type-II, 3rd-order charge-pump PLL |
| f_ref / N / f_out | 100 MHz / 80 / 8.000 GHz |
| VCO | NMOS cross-coupled LC, L = 0.45 nH (Q ≈ 15), C_tot ≈ 0.88 pF |
| Tuning | 5-bit switched-MIM bank (7.2–8.8 GHz, band select at start-up) + varactor, K_VCO ≈ −500 MHz/V (simulated; sign handled by the PFD polarity) |
| Loop | I_CP = 400 µA, R = 5 kΩ, C1 = 64 pF, C2 = 6.4 pF → f_c ≈ 1.8 MHz, PM ≈ 56° |
| Phase noise (VCO) | ≤ −112 dBc/Hz @ 1 MHz offset |
| Integrated jitter | target ≤ 200 fs rms (10 kHz–100 MHz). The model gives 409 fs with a −103 dBc/Hz in-band floor; meeting 200 fs needs ≈ −110 dBc/Hz (open item, see the PDF report) |
| Supply | VDDVCO 0.9 V from a dedicated low-noise LDO (PSRR ≥ 40 dB @ 1 MHz) |
| Power | ≈ 15 mW (VCO 5.4 mW, dividers, CP, LDO overhead) |

![LC VCO](../schematics/10_lc_vco.svg)

**Operating principle (VCO):** the LC tank resonates at f0 = 1/(2π√(LC)). Its
loss is an equivalent parallel resistance R_p = Q·ω·L ≈ 340 Ω. The
cross-coupled pair M1/M2 is a negative resistance of −2/gm. When
gm/2 > 1/R_p (designed with 3× margin), the loss is cancelled and the tank
oscillates. The tail current then limits the amplitude. A current-limited
LC-VCO has much better phase noise than a ring because the tank's Q filters
the device noise: L(Δf) ∝ (f0 / (2Q·Δf))².

**Loop:** ω_c ≈ I_CP·R·K_VCO/N (K_VCO in Hz/V) gives ≈ 1.8 MHz, which is ≈ f_ref/50. That is
low enough to stay continuous-time stable and to filter reference/CP noise, and
high enough to suppress VCO noise below ≈ 2 MHz. The zero (1/RC1 ≈ ω_c/4) gives
phase margin. C2 adds a pole at ≈ 2.7·ω_c to attenuate reference spurs.

---

## 4.2 Distribution spine

![Clock spine](../schematics/06_clock_tree_spine.svg)

* **Topology:** the PLL drives a splitter in the middle of the macro. Two
  arms, west (lanes 7…0) and east (lanes 8…15), each run 1.6 mm. A center feed
  halves the worst-case wire length compared with an end feed, and it makes the
  two halves symmetric.
* **Line:** a differential pair in thick top metal, shielded
  GND–CLKP–CLKN–GND, Z_diff ≈ 100 Ω. Loss ≈ 1.2 dB/mm at 8 GHz. Delay
  ≈ 7 ps/mm.
* **Repeaters:** a shunt-peaked CML buffer (below) every 2 lanes (≈ 400 µm). It
  restores ≈ 400 mV single-ended swing after the ≈ 0.5 dB of wire loss and the
  two tap loads.
* **Lane taps:** each lane taps the spine with an identical small CML buffer,
  so each segment carries the same load. A dummy load ends each arm so that the
  last lane sees the same impedance as the others.
* **Skew:** the end-to-end arm delay is ≈ 55 ps (wire + 4 repeaters). This does
  not matter to the RX, because each lane's CDR picks its own phase. For the
  TX, lane-to-lane skew is ≤ 55 ps (< 1 UI), and the link partner deskews it.
  If a tighter TX skew spec is ever needed, a per-lane TX PI can be added
  (same cell as §4.5).
* **Jitter added:** ≈ 30 fs rms per CML stage, so ≤ 150 fs rms total including
  the lane buffer.

### CML repeater / tap buffer

![CML buffer](../schematics/07_cml_clock_buffer.svg)

**Operating principle:** a differential pair steers a constant tail current
(2 mA) between two loads, so the supply current is (ideally) constant. That
makes the buffer insensitive to, and quiet on, the supply. The output swing is
I_T·R_L = 400 mV. A series inductor in the load (shunt peaking, m = R²C/L ≈ 2.4)
makes the load impedance rise with frequency to cancel the output capacitance.
That gives ≈ 1.7× bandwidth for no extra power, which keeps the 8 GHz edges
sharp. Sharp edges matter because the jitter added by noise is
σ_t = σ_v / slew-rate.

---

## 4.3 Lane clock buffer, CML→CMOS and duty-cycle correction (DCC)

```
 spine ─► tap CML buf ─► AC-coupled CML2CMOS ─► DCC stage 1 ─► DCC stage 2 ─► CK8 / CK8B (to TX muxes)
                          (Rf self-biased inv)       ▲ P/N strength trim  ▲
                                                     └──── 6-bit counter ◄── CMP ◄── [RC LPF(CK8) − RC LPF(CK8B)]
```

* **CML2CMOS:** the input is AC-coupled (200 fF) into an inverter that a
  feedback resistor (20 kΩ) self-biases at its switching threshold. That makes
  it largely PVT-independent. A second inverter then gives full rail swing.
* **DCC actuator:** two inverter stages. Each has 6 binary-weighted extra NMOS
  (or PMOS) fingers that can be switched in. A stronger pull-down speeds up the
  falling edge relative to the rising edge, which shifts the duty cycle.
  Range ±6 ps (±5 %), step 0.2 ps.
* **Duty-cycle detector:** CK8 and CK8B each go through an RC low-pass (≈ 1 MHz
  corner). The DC difference is proportional to (D − 50 %). A chopped
  comparator compares them and steps the counter.
* **Result:** |DCD| ≤ 0.5 ps, which is ≤ 1 ps even/odd UI mismatch at the TX.
  The detector sits at the last clock buffer before the muxes, so it corrects
  everything upstream.

---

## 4.4 RX quadrature generation: injection-locked ring oscillator (ILRO)

![ILRO](../schematics/08_ilro_quadrature.svg)

**Operating principle**

* A 2-stage differential ring with a swap in the feedback (the 180° inversion).
  Each stage gives 90°, so stage outputs are 0°/180° (I) and 90°/270° (Q). A
  2-stage ring of plain single-pole stages could not reach 180°. Each delay
  cell therefore has a cross-coupled NMOS pair (negative-resistance load),
  which adds the extra phase and makes 2 stages oscillate reliably at
  f0 ≈ 8 GHz.
* The 8 GHz clock from the lane buffer is injected as a current (I_inj) into
  stage 1 through a small differential pair. When |f_inj − f0| is inside the
  lock range, the ring runs at exactly f_inj. Adler's relation gives:

  ```
  lock range   Δf_L ≈ (f0 / 2Q) · (I_inj / I_osc)        Q_ring ≈ 1.2, I_inj/I_osc ≈ 0.2 → ±600 MHz
  phase offset sin(Δφ) = (f_inj − f0) / Δf_L
  ```
* **Jitter behaviour:** inside the injection bandwidth (≈ Δf_L), the ring
  follows the input phase, so PLL noise passes through. Outside it, the ring's
  own noise dominates, and high-frequency noise picked up on the spine is
  filtered. The ring is small, so its own noise is low. Jitter added ≈ 100 fs rms.
* **Quadrature error correction (QEC):** if f0 ≠ f_inj, stage 1 and stage 2 see
  different phase shifts, and I/Q is no longer at exactly 90°. An XOR-based
  quadrature detector (average of I ⊕ Q = 50 % exactly at 90°, through an RC
  low-pass and comparator) trims the ring's stage current (5 bit). This
  centres f0 on f_inj, and a 3-bit differential load-cap trim fixes the
  residual. Target: I/Q error ≤ 1° (≈ 0.35 ps).

Why not a polyphase filter? An RC polyphase filter is only accurate near one
frequency, and it loses 3–6 dB per stage, which then needs gain to recover. A
÷2 from 16 GHz gives perfect quadrature, but it would need a 16 GHz spine.
The ILRO gives accurate I/Q at about 4 mW with no extra distribution.

---

## 4.5 Phase interpolator (PI)

![Phase interpolator](../schematics/09_phase_interpolator.svg)

**Operating principle**

* Two differential pairs, one driven by I and one by Q, share the same load
  resistors. Their tail currents are I₀·w_I and I₀·w_Q, with w_I + w_Q = 1. The
  output is a weighted sum of the two input clocks:
  `out(t) ≈ w_I·sin(ωt) + w_Q·sin(ωt + 90°)`, whose phase is
  θ = atan(w_Q/w_I). Moving the weights moves the phase continuously from I
  to Q. The total current is constant, so the amplitude and common mode are
  nearly constant.
* **Quadrants:** swapping the I and/or Q polarity (CK_I+ ↔ CK_I−, etc.) covers
  0–360°. Each quadrant has 32 steps, giving 128 codes per 125 ps clock period:
  **0.98 ps/step = 1/64 UI**.
* **Linearity:** the interpolation is linear only if the input edges are slow
  compared with the spacing between them (31 ps). C_L at the PI output and
  limited input swing make the waveforms close to sinusoidal. The DAC has
  128 unit cells per pair, and a pre-distortion table maps each of the 33 codes
  in a quadrant to a unit count (more units per step near the quadrant edges).
  Target: DNL ≤ 0.5 LSB, INL ≤ 1.5 ps. Simulated: 0.33 ps pp INL with
  pre-distortion, versus 4.7 ps with linear weights (see the PDF report).
* **Two PIs per lane:** PI_D makes the data clock (0°/180° pair) and PI_E makes
  the edge clock. Nominally, code_E = code_D + 32 (= +90° = +½ UI).
  Separate codes allow eye-scan and edge-offset calibration.
* The PI outputs go through CML2CMOS + DCC (as in §4.3) and then local
  buffers to the samplers.

| PI item | Value |
|---|---|
| I₀ (total tail) | 1.5 mA per PI |
| R_L / C_L | 250 Ω / ≈ 60 fF |
| DAC | 128 unit cells per pair, thermometer-coded through a pre-distortion table, glitch-free (make-before-break) |
| Code | 7 bits: [6:5] quadrant, [4:0] step |

---

## 4.6 TX vs. RX clock paths, summary

| | TX | RX |
|---|---|---|
| Phases needed | CK8, CK8B (0/180°) | 0/90/180/270° (data + edge) |
| Generated by | spine tap → CML2CMOS → DCC | spine tap → ILRO (I/Q) → 2 PIs → CML2CMOS → DCC |
| Critical error | duty cycle → even/odd UI width | I/Q and PI INL → sampling position |
| Correction | DCC loop (±0.5 ps) | QEC (≤ 1°), DCC, PI INL by design |
| Adjustable phase | no (fixed, optional TX PI) | yes, CDR-controlled, 1/64 UI |

---

## 4.7 CDR loop

**Bang-bang (Alexander) phase detector**, using consecutive data samples D[n],
D[n+1] and the edge sample E[n] between them:

| D[n] | E[n] | D[n+1] | Decision |
|---|---|---|---|
| a | a | a | no transition: no info |
| a | a | ā | edge sample equals the *previous* bit: clock **early** → move later (DN) |
| a | ā | ā | edge sample equals the *next* bit: clock **late** → move earlier (UP) |
| a | ā | a | invalid (glitch): ignored |

**Digital loop filter** (runs on 32 deserialized samples at 500 MHz, updates
the PI at 250 MHz):

```
vote   = Σ(UP) − Σ(DN)   over 32 bits                 → sign → ±1
integ  = integ + Ki·vote                               (frequency offset path)
code   = code + Kp·vote + integ  (mod 128)             (phase path, wraps through 4 quadrants)
```

* **Proportional gain** Kp = 1 step. This sets the jitter-tracking bandwidth at
  ≈ 4–8 MHz (it depends on the input jitter, as for any BB loop). Above that,
  JTOL ≥ 0.3 UIpp.
* **Integral gain** Ki = 1/256 step per update, with an integrator wide enough
  to hold the frequency offset.
* **Frequency tracking:** ±300 ppm at 16 Gb/s = 4.8 M UI/s = 3.1 × 10⁸ PI
  steps/s. The loop can move up to 2 steps per update × 250 MHz = 5 × 10⁸
  steps/s, so it tracks ±300 ppm with 1.6× margin. The PI code wraps
  continuously through 360°.
* **Latency:** ≈ 12 UI-domain cycles (≈ 24 ns). This is small relative to the
  loop time constant, so dither is ≈ ±2 steps (±2 ps).

---

## 4.8 Things to verify in simulation

1. PLL: phase noise and integrated jitter with VCO + CP + reference noise
   models. Check lock time and band-select across PVT for 7.2–8.8 GHz.
2. Spine: full extracted (EM) model of both arms. Check amplitude at every
   tap ≥ 300 mV, arm skew, and jitter with supply noise (50 mVpp, 1–500 MHz).
3. DCC: range covers ±5 % worst-case DCD. Residual ≤ 0.5 ps.
4. ILRO: lock range and I/Q error vs. PVT and QEC code. Phase noise transfer.
5. PI: DNL/INL across all 128 codes and PVT. Check glitches during code steps.
6. CDR: behavioural model (jitter tolerance mask, ±300 ppm, SSC if needed)
   before RTL.

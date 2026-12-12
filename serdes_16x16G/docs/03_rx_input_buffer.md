# 3. Receiver input buffer (AFE)

The RX analog front end (AFE) takes the attenuated, ISI-smeared signal from
the pad and does four things:

1. presents a clean 100 Ω differential termination,
2. undoes most of the channel's high-frequency loss (CTLE),
3. sets the amplitude for the samplers (VGA), and
4. removes DC offsets.

```
RXP/N ─► L1 ─┬─ L2 ─► 2×50 Ω term ─► C_AC ─► CTLE ─► VGA ─► 4 samplers + DFE
             ESD          (VCM AC-gnd)   R_B to VCM_RX   ▲ offset DAC ▲ offset DAC
```

---

## 3.1 Pad, ESD and T-coil

![RX input network](../schematics/04_rx_input_network.svg)

* **ESD:** dual diodes (to VDDA and VSS) plus a rail clamp. With the pad, they
  add ≈ 250 fF, which is the dominant parasitic.
* **Bridged T-coil:** the ESD diodes sit on the centre tap between L1 (pad side)
  and L2 (termination side). When it is designed as a constant-resistance
  network (L1 = L2 = R²C/3 ≈ 0.21 nH, k ≈ 0.5, C_B ≈ C/12 ≈ 21 fF), the pad
  sees a purely resistive 50 Ω. The ESD capacitance gets charged through L1 and
  "hidden" from the line. The result is S11 ≤ −10 dB to well beyond 8 GHz, and
  roughly 2× more bandwidth at the termination node than a plain shunt C.
* **Why it matters:** a reflection at the RX travels back to the TX, reflects
  again, and returns one round-trip later as ISI that an FFE/DFE with few taps
  cannot cancel. Return loss is an eye-opening requirement, not only a spec
  checkbox.

---

## 3.2 Termination

* **2 × 50 Ω unsilicided poly**, each with a 4-bit parallel trim (±12 % range,
  ≈ 1.5 % steps). The code comes from the shared ZCAL block: a replica of the
  termination is compared against RCAL = 249 Ω.
* **Centre tap AC-grounded through C_CM = 2 pF:** differential signals see
  100 Ω. Common-mode noise and crosstalk see 25 Ω to AC ground above
  ≈ 3 GHz (1/(2π·25 Ω·2 pF)), so they are absorbed instead of reflected. This
  helps a lot with mode conversion in the package.
* The centre tap is **not** DC-driven, so the DC common mode can be set by the
  link partner (DC-coupled mode) or by R_B (AC-coupled mode).

---

## 3.3 AC coupling and input common mode

* **On-die C_AC = 1 pF (MOM) per side**, biased through R_B = 20 kΩ to
  VCM_RX = 0.65 V. High-pass corner: f_HP = 1/(2π·20 kΩ·1 pF) ≈ **8 MHz**.
  That is low enough for scrambled or 64b/66b data. Run lengths up to ≈ 70 UI
  cause less than 2 % baseline wander.
* The bottom-plate parasitic of C_AC (≈ 8 %) is placed on the termination side,
  where the 50 Ω swamps it, and not on the CTLE gate side.
* **Bypass switches** short C_AC when an external AC cap is used or the link is
  DC-coupled. In that case, the input CM range is 0.5–0.8 V.
* **Why 0.65 V:** with LVT input devices, V_GS ≈ 0.40 V at 3 mA, so the source
  nodes sit at ≈ 0.25 V. That leaves 0.25 V for the tail current sources and
  ≈ 0.30 V of V_DS for M1/M2 at an output CM of 1.0 V − 3 mA·150 Ω = 0.55 V.

---

## 3.4 CTLE (continuous-time linear equalizer)

![CTLE](../schematics/05_rx_ctle.svg)

### Circuit

A differential pair M1/M2 with **split tail sources** (2 × 3 mA). Between the
two source nodes there is a tunable degeneration network R_S ∥ C_S. The loads
are R_D = 150 Ω in series with a shunt-peaking inductor L_sh = 1.1 nH.

### Operating principle

At low frequency, C_S is open. The pair is resistively degenerated, so its
transconductance is reduced to G_m = gm/(1 + gm·R_S/2), and the DC gain is low.
As frequency rises, C_S progressively shorts out R_S, and the degeneration
disappears. The gain then rises toward the undegenerated value gm·R_D. This
**high-pass "boost"** is the inverse of the channel's low-pass loss. It is what
re-opens the eye at Nyquist.

```
             gm·R_D          1 + s·R_S·C_S                         1
H(s) = ───────────────── · ─────────────────────────── · ─────────────────────────
        1 + gm·R_S/2       1 + s·R_S·C_S/(1+gm·R_S/2)     load: Z_L(s)/R_D (shunt-peaked)

zero:   f_z  = 1 / (2π·R_S·C_S)
pole:   f_p1 = (1 + gm·R_S/2) · f_z            (boost = f_p1/f_z = 1 + gm·R_S/2)
pole:   f_p2 ≈ 1.6 / (2π·R_D·C_L)  ≈ 14 GHz    (shunt peaking, m = R_D²·C_L/L ≈ 2.4)
```

* **Why split tails:** with a single tail current, R_S would have to carry the
  DC current and would drop voltage. With two sources, R_S and C_S carry only
  signal current, so they can be tuned freely without moving bias points.
* **Why the inductor:** the output pole R_D·C_L (C_L ≈ 120 fF: sampler/VGA input
  + wiring) would be at ≈ 8.8 GHz, right at Nyquist. Shunt peaking pushes it
  out by ≈ 1.6×, so the zero/pole pair can be placed where the channel needs it.
* **Tuning:** R_S is 5-bit (0–300 Ω, sets the boost) and C_S is 4-bit
  (0.1–0.8 pF, sets the zero, 0.66–5.3 GHz). Both are adapted during link
  training.

### Computed response

![CTLE response](img/ctle_response.svg)

Small-signal model with gm = 40 mS, R_D = 150 Ω, L_sh = 1.1 nH, C_L = 120 fF,
C_S = 0.4 pF (from [`tools/ctle_response.py`](../tools/ctle_response.py)):

| R_S | DC gain | Gain @ 8 GHz | **Boost @ 8 GHz** | Peak |
|---|---|---|---|---|
| 0 Ω | 15.6 dB | 15.1 dB | −0.5 dB | flat; −3 dB at ≈ 15 GHz |
| 75 Ω | 7.6 dB | 11.0 dB | 3.3 dB | 11.3 dB @ 10.7 GHz |
| 150 Ω | 3.5 dB | 11.2 dB | 7.6 dB | 11.7 dB @ 11.0 GHz |
| 225 Ω | 0.8 dB | 11.4 dB | 10.6 dB | 11.9 dB @ 10.9 GHz |
| 300 Ω | −1.3 dB | 11.5 dB | **12.9 dB** | 12.0 dB @ 10.7 GHz |

### Sizing

| Item | Value |
|---|---|
| M1, M2 | LVT NMOS, 64 µm / 30 nm (32 fingers × 2 µm, common-centroid), gm ≈ 39 mS at 3 mA (velocity-saturated, simulated) |
| Tail sources | 2 × 3 mA, NMOS 60 µm / 0.1 µm (long L for r_o), V_DS ≈ 0.30 V |
| R_D | 150 Ω poly |
| L_sh | 1.1 nH, 3-turn top-metal spiral, 84 × 84 µm, w = 4 µm, s = 2 µm |
| R_S / C_S | 5-bit binary poly switch bank / 4-bit MOM switch bank |
| Supply / power | VDDA 1.0 V, 6 mA → 6 mW |
| Input-referred noise | ≈ 0.6 mV rms (integrated to 12 GHz, max-boost setting) |
| Linear input range | ≈ 600 mVppd at max R_S (degeneration linearizes) |

---

## 3.5 VGA (second stage)

```
          VDDA                                  VDDA
           │                                      │
          R_L (3b)                               R_L (3b)
           ├──── OUTN                    OUTP ────┤
          M3 ◄── CTLE_OUTP      CTLE_OUTN ──► M4
           │                                      │
           ├──────────[ R_deg 4b, 0–400 Ω ]───────┤
           │                                      │
         I_T/2                                  I_T/2      + offset DAC (6b, ±40 mV) at OUTP/OUTN
```

* Gain = gm·R_L/(1 + gm·R_deg/2). It is adjusted from −3 to +6 dB in 1 dB steps
  by R_deg (4 b) and R_L (3 b). Bandwidth ≥ 16 GHz (small C_L, inductor-less).
* The VGA isolates the CTLE from the sampler kickback and sampler load
  capacitance. It also sets the amplitude so the DFE taps and the error sampler
  work in the range they were designed for.
* Its output drives 7 comparators (4 data, 2 edge, 1 error/eye monitor) through
  a short, matched H-shaped route.

---

## 3.6 Offset cancellation

* At start-up, the input is shorted (bypass switches plus differential
  short at the term node). A 6-bit current DAC at the VGA output is trimmed
  until a dedicated sampler reads 50 % ones. Each data/edge comparator also has
  its own offset trim (±30 mV, 1 mV LSB).
* In mission mode, a slow background loop uses the error sampler statistics to
  remove drift.

---

## 3.7 Samplers and 1-tap speculative DFE

* **Comparators:** StrongARM latches with a cross-coupled set/reset latch
  after them. Each is clocked by one 8 GHz phase, so it has 62.5 ps to
  regenerate. Sensitivity is ≤ 5 mV after offset cal, and aperture is ≈ 5 ps.
* **Half-rate:** the data samplers are on CK_D (0°/180°) and the edge samplers
  are on CK_E (90°/270°). The edge samples feed the bang-bang phase detector
  (see [04](04_clock_tree.md#47-cdr-loop)).
* **Speculative (loop-unrolled) DFE tap h1:** feeding back the previous
  decision directly would have to complete in 1 UI = 62.5 ps (clk-to-Q,
  summer settling, setup), which is too tight. Instead, each data phase uses
  **two** comparators with thresholds +h1 and −h1. The previous bit, which
  comes from the *other* phase, selects which result to keep. The remaining
  critical loop is mux → mux (≈ 25 ps), which fits within 1 UI.
* **Adaptation:** sign-sign LMS on h1, CTLE (R_S, C_S) and VGA gain, using an
  error sampler at the target data level.

---

## 3.8 Things to verify in simulation

1. S11 (with package and bump) ≤ −10 dB to 8 GHz across termination codes.
2. CTLE + VGA AC response across PVT for all R_S/C_S codes. Check that the
   boost at 8 GHz covers 0–12 dB at every corner.
3. Transient eye at the sampler input with the 20 dB channel and TX preset P3.
   Eye ≥ 40 mVppd and ≥ 0.35 UI wide (before DFE).
4. Noise (integrated) and offset (Monte Carlo, 3σ) for the trim ranges.
5. Large-signal linearity with a short channel (1 Vppd input): THD and
   compression of the CTLE at R_S = 0.
6. Sampler kickback at the VGA output; metastability rate at 62.5 ps.

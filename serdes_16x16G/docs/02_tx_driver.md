# 2. Transmitter and output driver

The TX turns 32 parallel bits at 500 MHz into a 16 Gb/s NRZ signal, adds 3-tap
feed-forward equalization (FFE), and drives a 50 Ω/side channel. It uses a
**source-series-terminated (SST) voltage-mode driver**. For the same swing, this
takes about 4× less current than a CML current-mode driver. That is because the
driver's own output resistance is the source termination, so the current does
not have to be split between an on-chip load and the channel.

```
32b@500M ─► SER 32:2 ─► FFE tap gen ─► 3 × (2:1 mux) ─► 3 × pre-driver ─► 30 SST slices/side ─► T-coil ─► pad
                          (PRE/MAIN/POST)  @ CK8          (per slice)         (tap-mapped)
```

---

## 2.1 Serializer and TX clocking

The serializer is a tree of 2:1 stages. Each stage doubles the rate and is
clocked by a divided copy of the lane's CK8:

| Stage | Inputs → outputs | Clock | Logic style |
|---|---|---|---|
| 32:16 | 32 × 0.5 Gb/s → 16 × 1 Gb/s | 500 MHz | static CMOS |
| 16:8 | → 8 × 2 Gb/s | 1 GHz | static CMOS |
| 8:4 | → 4 × 4 Gb/s | 2 GHz | static CMOS (TSPC latches) |
| 4:2 | → 2 × 8 Gb/s (D_EVEN, D_ODD) | 4 GHz | CMOS, retimed by CK8 |
| 2:1 (final) | → 16 Gb/s | **8 GHz (CK8)** | clock-gated NAND mux |

The ÷2 dividers are CMOS (TSPC) from 4 GHz downward. The first ÷2 (8 → 4 GHz)
is a CML latch pair followed by CML-to-CMOS conversion. Each stage's data is
launched on the opposite clock edge from the edge that samples it in the next
stage, which gives half a period of setup/hold margin at every step.
A 4-entry FIFO at the 500 MHz boundary absorbs the unknown phase between the
core clock and the divided lane clock.

---

## 2.2 Half-rate final 2:1 mux

![final mux](../schematics/03_tx_final_mux.svg)

**Operating principle**

```
OUT = D_EVEN · CK8  +  D_ODD · CK8B          (NAND–NAND = AND–OR)

CK8      ┌───┐   ┌───┐   ┌───┐
         ┘   └───┘   └───┘   └──
OUT      │ E0│ O0│ E1│ O1│ E2│ ...    each half period = 1 UI = 62.5 ps
```

* While CK8 = 1, the upper NAND passes D_EVEN. While CK8 = 0, the lower NAND
  passes D_ODD.
* For the output to be glitch-free, each input must be **stable for its whole
  select window**. D_EVEN is launched by the 4:2 stage on the falling edge of
  CK8, so it changes only while CK8 = 0, when it is not selected. D_ODD goes
  through a latch that is transparent while CK8 = 1 and holds while CK8 = 0.
  So the mux input for D_ODD also changes only while it is not selected.
* **Timing accuracy depends on the clock, not the data.** The output edges are
  set by CK8 edges, so the UI widths are set by the CK8 duty cycle:
  UI_even = T·D, UI_odd = T·(1−D). A 1 % duty-cycle error (1.25 ps) becomes
  2.5 ps of even/odd UI difference. This is why every lane has a DCC that keeps
  |DCD| ≤ 0.5 ps (see [04_clock_tree.md](04_clock_tree.md)).
* There is one mux per FFE tap (PRE, MAIN, POST) for each of P and N. All six
  share one local CK8/CK8B buffer, so the taps stay aligned to within a few ps.

**FFE tap streams in the half-rate domain**

With MAIN even = d[2k] and MAIN odd = d[2k+1]:

| Tap | Needs | Even input | Odd input |
|---|---|---|---|
| PRE (c₋₁) | d[n+1] | d[2k+1] = MAIN odd | d[2k+2] = next MAIN even |
| MAIN (c₀) | d[n] | d[2k] | d[2k+1] |
| POST (c₊₁) | d[n−1] | d[2k−1] = previous MAIN odd | d[2k] = MAIN even |

So the taps are just the even/odd streams **swapped and shifted by one 8 GHz
period**. In practice, MAIN is delayed by one flip-flop stage relative to the
"PRE" source, so no look-ahead is needed.

---

## 2.3 SST driver slice

![SST slice](../schematics/01_tx_sst_slice.svg)

**Circuit:** each slice is a CMOS inverter-like output stage. MP pulls up to
VDDTX and MN pulls down to ground, and each has a series poly resistor
(R_P, R_N ≈ 1.38 kΩ) going to the common output node.

**Operating principle**

* When the slice's data is 1, MP is on and MN is off (the pre-driver chain is
  non-inverting overall), so the slice is a Thevenin source of VDDTX with
  R_slice = R_on,P + R_P. When the data is 0, it is 0 V with R_on,N + R_N.
* **30 identical slices are connected in parallel to each pad**, so
  R_out = 1.5 kΩ / 30 = **50 Ω**. Every slice is always driving either high or
  low, so R_out does not depend on the data or the FFE setting. This is what
  makes the SST driver a good source termination.
* About 92 % of R_slice is the poly resistor (1.38 kΩ) and only ≈ 8 % is the
  transistor (R_on ≈ 120 Ω at mid code). R_on varies with V_DS (it is
  non-linear) and with PVT. Keeping it a small part of R_slice keeps R_out
  linear across the swing. The 4-bit leg trim (ZCAL) moves R_on enough to cover
  **49–55 Ω**, which is −2/+10 % of R_out (simulated, see the PDF report).
  A real process would also need trim for poly-resistor spread
  (typically ±15 %), for example by segmenting R_P/R_N. This is an open item.
* Open-circuit voltage of one pad: V_oc = VDDTX · (number of slices high)/30.
  Into a 100 Ω differential load:

  ```
  V_diff = (V_oc,P − V_oc,N) · 100 / (50 + 100 + 50) = (V_oc,P − V_oc,N) / 2
  all P high, all N low  →  V_diff = ±0.45 V  →  900 mVppd max
  ```
* Static current at full swing: VDDTX / (50 + 100 + 50 Ω) = 4.5 mA, which is
  **4.05 mW**. A CML driver would need 18 mA for the same 900 mVppd into a
  double-terminated load.

**Pre-driver:** a fan-out-of-3 tapered chain (INV1 1× → INV2 3× → INV3 9×). The
unit inverter is Wn/Wp = 0.4/0.6 µm. INV3 is split into a P-gate driver and an
N-gate driver with slightly skewed sizing. The P-gate driver has a fast rise
(it turns MP off quickly) and the N-gate driver has a fast fall (it turns MN off
quickly), so MP and MN are never both strongly on. This limits crowbar current
and the supply noise it injects. The skew is kept below about 2 ps so that it
does not add DCD. Target edge rate at the pad is 20–80 % in ≤ 18 ps (≈ 0.3 UI).

| Device (per slice) | Size | Note |
|---|---|---|
| MP | 2.4 µm + trim 0.4·{1,2,4,8} µm, L = 30 nm | R_on ≈ 120 Ω at mid code |
| MN | 1.2 µm + trim 0.2·{1,2,4,8} µm, L = 30 nm | R_on ≈ 120 Ω at mid code |
| R_P, R_N | 1.38 kΩ, unsilicided poly, W = 0.4 µm | sized for EM: ≤ 0.3 mA per slice |
| INV3P / INV3N | 9× unit | drives ≈ 15 fF (gate + wire) |
| Total per side | 30 slices | pad + driver C ≈ 250 fF incl. ESD |

---

## 2.4 Segmentation and 3-tap FFE

![driver array](../schematics/02_tx_driver_array.svg)

The FFE is implemented by **assigning slices to taps**. A slice assigned to the
PRE or POST tap is driven by the *inverted* delayed or advanced data, which
gives negative tap weights. Since every slice is always connected, the output
impedance stays at 50 Ω.

```
c₋₁ = −N_pre/30 ,   c₀ = N_main/30 ,   c₊₁ = −N_post/30 ,   N_pre + N_main + N_post = 30
N_pre ∈ 0..6,  N_post ∈ 0..9,  N_main = 30 − N_pre − N_post  (18..30)

Normalized output:  y[n] = c₋₁·d[n+1] + c₀·d[n] + c₊₁·d[n−1]      (d = ±1)
Transition level   = |c₋₁| + c₀ + |c₊₁| = 1            → full 900 mVppd
Steady (DC) level  = c₀ − |c₋₁| − |c₊₁|                 → de-emphasized
De-emphasis [dB]   = 20·log10( 1 / (c₀ − |c₋₁| − |c₊₁|) )
```

| Preset | N_pre / N_main / N_post | c₋₁ / c₀ / c₊₁ | DC level | De-emph. |
|---|---|---|---|---|
| P0 (short channel) | 0 / 30 / 0 | 0 / 1 / 0 | 900 mVppd | 0 dB |
| P1 | 0 / 26 / 4 | 0 / 0.87 / −0.13 | 660 mVppd | 2.7 dB |
| P2 | 2 / 24 / 4 | −0.07 / 0.80 / −0.13 | 540 mVppd | 4.4 dB |
| **P3 (typical, 20 dB ch.)** | 3 / 22 / 5 | −0.10 / 0.73 / −0.17 | 420 mVppd | **6.6 dB** |
| P4 | 3 / 20 / 7 | −0.10 / 0.67 / −0.23 | 300 mVppd | 9.5 dB |

The resolution is 1/30 (3.3 %) per step. A finer version would split each slice
into 2 half-slices (60 segments). Swing reduction without FFE (for short
channels or to save power) uses the same mechanism: a pair of slices is driven
in opposite directions, which shorts their current to the other rail through
3 kΩ while keeping R_out = 50 Ω.

---

## 2.5 Impedance calibration (ZCAL)

```
              VDDTX                                  VDDTX
                │                                      │
              RCAL 249 Ω (external, 1 %)        ┌──[pull-up replica, 6 slices, ZCAL_P]
                │                               │      │
                ├──────► (+) CMP ─► SAR ─► ZCAL_N      ├──────► (+) CMP ─► SAR ─► ZCAL_P
     VDDTX/2 ──────────► (−)          │          VDDTX/2 ─────► (−)
                │                     │                │
  [pull-down replica, 6 slices]◄──────┘    [pull-down replica, 6 slices, ZCAL_N fixed]
                │                                      │
               GND                                    GND
        step 1: N-side                           step 2: P-side
```

* 6 slices in parallel target 1.5 kΩ / 6 = 250 Ω, which is matched against
  RCAL = 249 Ω. Step 1 runs a 4-bit SAR on the pull-down legs until the midpoint
  crosses VDDTX/2. Step 2 uses the now-calibrated pull-down as the reference
  for the pull-up.
* Resolution: 1 LSB of leg trim ≈ 1.3 % of R_out. Accuracy after cal is
  ±5 % (comparator offset ≤ 2 mV, RCAL 1 %, replica mismatch).
* The codes are broadcast to all 16 TX lanes. The same reference trims the RX
  termination (see [03](03_rx_input_buffer.md)). Re-calibration can run in the
  background, with code changes applied only during idle/training.

---

## 2.6 Output network: T-coil and ESD

The pad, ESD diodes and driver drains add ≈ 250 fF per side. On its own, this
capacitance forms a pole at 1/(2π·25 Ω·250 fF) ≈ 25 GHz with the parallel
50 Ω + 50 Ω. The bigger problem is return loss:
|Γ| = ωRC/√(4 + (ωRC)²) reaches −10 dB at about 8.5 GHz. That leaves no margin
for the package and bump. A **bridged T-coil** cancels the capacitance:

```
 driver bus ──L2──┬──L1── pad          Constant-resistance T-coil design (load C at the centre tap):
                  │                    L1 = L2 = R²C/3 = (50 Ω)²·250 fF / 3 ≈ 0.21 nH
                 ESD                   k  = 0.5     (max-flat group delay, ζ = √3/2)
                (≈250 fF)              C_B = C/12 ≈ 21 fF  (bridging cap L1 ↔ L2 ends)
                  │
                 GND
```

With the T-coil, the pad sees ≈ 50 Ω across the band (|S22| ≤ −10 dB to beyond
12 GHz), and the ESD capacitance is "hidden" between the two inductors. ESD
protection: dual diodes to VDDTX/VSS on the centre tap, a rail clamp, and
HBM 1 kV / CDM 250 V targets.

---

## 2.7 Things to verify in simulation

1. R_out vs. output voltage (0.1–0.8 V) at every corner, after ZCAL: 50 Ω ± 5 %.
2. Eye at the pad with a 20 dB channel model, presets P0–P4. Check TJ ≤ 0.15 UI
   (see [01](01_architecture.md#15-jitter-budget-tx-output-ber-1e-12-q--703)).
3. DCD vs. CK8 duty-cycle error. Confirm the DCC range covers ±5 %.
4. Crowbar current and supply bounce, using the package RLC model.
5. S22 with T-coil, ESD and package. Check ≤ −10 dB to 8 GHz.
6. EM on R_P/R_N and the output bus at 125 °C.

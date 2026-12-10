# 1. Architecture

## 1.1 Why half-rate?

At 16 Gb/s one unit interval (UI) is 62.5 ps. A full-rate design would need a
16 GHz clock on every lane, which costs a lot of CML power and makes it hard to
hold the duty cycle. Half-rate clocking uses an **8 GHz** clock and both of its
edges:

* **TX:** two 8 Gb/s streams (even/odd) are combined by a 2:1 mux. The mux
  selects EVEN while CK8 is high and ODD while CK8 is low.
* **RX:** four samplers use the 4 phases of an 8 GHz clock: data at 0° and
  180°, edges at 90° and 270°.

The cost is that the **duty cycle (TX) and the I/Q accuracy (RX) of the 8 GHz
clock show up directly as timing error.** Most of the clock tree design is about
controlling those two errors (see [04_clock_tree.md](04_clock_tree.md)).

## 1.2 One lane, data path and rates

```
TX:  32b @ 500 MHz ─► 32:16 ─► 16:8 ─► 8:4 ─► 4:2 ─► 2:1 ─► pre-driver ─► SST driver ─► T-coil ─► TXP/N
      (core clk)      1 GHz    2 GHz   4 GHz   8 Gb/s×2 16 Gb/s          (3-tap FFE)
                      ◄────── clocks: CK8 ÷2 ÷2 ÷2 ÷2 (8 G / 4 G / 2 G / 1 G / 500 M) ──────►

RX:  RXP/N ─► T-coil/ESD ─► 100 Ω term ─► CTLE ─► VGA ─► 4 samplers (+1-tap DFE) ─► 2:32 DES ─► 32b @ 500 MHz
                                                            ▲  CK_D (0/180°), CK_E (90/270°)
                                       ILRO (I/Q) ─► 2 × PI ┘      ▲ code[6:0]
                                                                 BB-CDR (digital, 500 MHz)
```

| Node | Rate / frequency |
|---|---|
| Core interface | 32 b × 500 MHz |
| Last serializer stage (4:2) | 2 × 8 Gb/s, clocked by 4 GHz |
| Final mux | 16 Gb/s, clocked by CK8 = 8 GHz |
| RX samplers | 8 GHz clocks: 2 data samplers (0°/180°) at 8 Gb/s each, plus 2 edge samplers (90°/270°) |
| Deserializer output | 32 b × 500 MHz (recovered clock domain) |

## 1.3 Macro floorplan

Lanes sit in a row along the die edge, with a lane pitch of ≈ 200 µm (TX and RX
bumps for one lane share a column). The common block (PLL, bias, impedance
calibration) is in the middle, so that each clock arm only has to reach 8 lanes.

```
  ◄────────────── 1.6 mm ──────────────►◄─ 0.45 mm ─►◄────────────── 1.6 mm ──────────────►
 ┌────┬────┬────┬────┬────┬────┬────┬────┬───────────┬────┬────┬────┬────┬────┬────┬────┬────┐
 │ L0 │ L1 │ L2 │ L3 │ L4 │ L5 │ L6 │ L7 │  COMMON   │ L8 │ L9 │L10 │L11 │L12 │L13 │L14 │L15 │
 │TX  │TX  │ .. │    │    │    │    │    │ LC-PLL    │    │    │    │    │    │    │    │    │
 │RX  │RX  │ .. │    │    │    │    │    │ bias, ZCAL│    │    │    │    │    │    │    │    │
 ├────┴────┴────┴────┴────┴────┴────┴────┴─────┬─────┴────┴────┴────┴────┴────┴────┴────┴────┤
 │◄═══════════ clock spine (west arm) ═════════╪═════════ clock spine (east arm) ═══════════►│
 └─────────────────────────────────────────────┴─────────────────────────────────────────────┘
                                         die edge / bumps above
```

## 1.4 Link budget (estimate)

| Item | Value |
|---|---|
| TX launch (peak, transitions) | 900 mVppd |
| TX FFE (typical: c₋₁ = −0.10, c₀ = 0.73, c₊₁ = −0.17) | 6.6 dB de-emphasis, so the steady level is 420 mVppd |
| Channel loss @ 8 GHz | 20 dB (worst case) |
| RX CTLE boost @ 8 GHz | up to 13 dB (computed, see [03](03_rx_input_buffer.md)) |
| RX VGA | −3 … +6 dB flat |
| DFE h1 | cancels up to ≈ 30 % of the cursor |
| Required eye at sampler | ≥ 40 mVppd (sampler offset after cal ≤ 3 mV, noise ≈ 1 mV rms) |

Equalization split (total ≈ 22 dB): TX FFE ≈ 6 dB, CTLE ≈ 13 dB, DFE ≈ 3 dB
equivalent.

## 1.5 Jitter budget (TX output, BER 1e-12, Q = 7.03)

| Source | RJ (rms) | DJ (pk-pk) |
|---|---|---|
| LC-PLL (integrated 10 kHz–100 MHz) | 0.20 ps | — |
| Spine + lane clock buffer | 0.15 ps | 1.0 ps (supply-induced) |
| Final mux + pre-driver + driver | 0.10 ps | 0.5 ps (DCD after DCC) |
| Residual ISI at pad (after FFE) | — | 3.0 ps |
| Crosstalk / supply | — | 1.0 ps |
| **Total** | **0.27 ps → 3.8 ps pp** | **5.5 ps** |
| **TJ ≈ 9.3 ps = 0.15 UI** | | |

RX: the jitter tolerance target is ≥ 0.3 UIpp above the CDR corner (≈ 8 MHz).
The RX budget includes PI INL (≤ 1.5 ps), I/Q error after QEC (≤ 1°, about
0.35 ps), and sampler aperture.

## 1.6 Power estimate (per lane, TX + RX)

| Block | mW |
|---|---|
| TX serializer + divider chain | 4 |
| TX final muxes (3 taps × 2) + pre-drivers | 7 |
| TX SST driver (static current, 4.5 mA from 0.9 V) | 4 |
| TX lane clock buffer + DCC | 3 |
| RX termination + CTLE | 6 |
| RX VGA + offset DACs | 4 |
| RX samplers + DFE | 6 |
| RX deserializer | 3 |
| RX ILRO | 4 |
| RX phase interpolators (2) | 5 |
| CDR digital | 3 |
| Shared PLL + spine (45 mW / 16) | 2.8 |
| Bias, calibration, misc. | 3 |
| **Total** | **≈ 55 mW → 3.4 pJ/bit; macro ≈ 0.9 W** |

## 1.7 Calibration / start-up sequence

1. Bandgap and bias come up. The PLL locks (VCO cap-bank band select, then the analog loop).
2. **Impedance calibration (ZCAL):** the TX pull-up/pull-down codes and the RX
   termination code are found against the external RCAL = 249 Ω (1 %). The codes
   are broadcast to all 16 lanes.
3. Per lane: DCC calibration (TX and RX clocks), ILRO frequency trim (QEC), and
   CTLE/VGA/sampler offset calibration with the inputs shorted.
4. Link training: the TX FFE is set (preset or back-channel), the RX adapts the
   CTLE/VGA/DFE (sign-sign LMS using an error sampler), and the CDR locks.
5. Mission mode: the CDR tracks continuously. Background offset and DCC
   calibration loops run slowly (≈ kHz).

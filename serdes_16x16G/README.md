# 16 × 16 Gb/s Wireline Transceiver (TX + RX)

A complete architecture-level and circuit-level design for a 16-lane SerDes macro
running **16 Gb/s NRZ per lane** (256 Gb/s each direction). Every lane has one
transmitter and one receiver; all 32 of them share one central LC-PLL.

> **Status:** design intent, i.e. architecture, block schematics, sizing and
> budgets for a generic 28 nm-class CMOS process. Device sizes and netlists are a
> starting point. They have **not** been simulated against a foundry PDK.
> Numbers marked "≈" are hand estimates.

![Top level](schematics/00_top_level.svg)

## Key specifications

| Parameter | Target |
|---|---|
| Lanes | 16 TX + 16 RX |
| Data rate | 16 Gb/s NRZ per lane (UI = 62.5 ps, Nyquist = 8 GHz) |
| Architecture | Half-rate: 8 GHz clock, 2 bits per clock period |
| Parallel interface | 32 bits @ 500 MHz per lane per direction |
| Channel | ≤ 20 dB loss at 8 GHz, bump to bump |
| TX swing | up to 900 mVppd into 100 Ω (VDDTX = 0.9 V) |
| TX equalization | 3-tap FFE (1 pre, 1 post), SST segmented |
| TX output impedance | 50 Ω single-ended, ±5 % after calibration |
| RX termination | 100 Ω differential, calibrated, AC-grounded centre tap |
| RX equalization | CTLE (0–13 dB boost at 8 GHz) + VGA + 1-tap speculative DFE |
| RX sensitivity | ≤ 40 mVppd eye at the sampler for BER 1e-12 |
| CDR | Bang-bang (Alexander), PI-based, ±300 ppm tracking |
| Reference clock | 100 MHz |
| PLL | LC-VCO 8 GHz, integer-N (N = 80), ≤ 200 fs rms (10 kHz–100 MHz) |
| Return loss | ≤ −10 dB to 8 GHz (TX and RX, with T-coils) |
| Supplies | VDD 0.9 V (digital, TX), VDDA 1.0 V (RX analog), VDDCK 0.9 V, VDDVCO 0.9 V (LDO) |
| Power (estimate) | ≈ 55 mW per lane (TX + RX), ≈ 3.4 pJ/bit, ≈ 0.9 W for the macro |

## Contents

| Document | What it covers |
|---|---|
| [docs/01_architecture.md](docs/01_architecture.md) | Lane plan, data path rates, floorplan, link, jitter and power budgets |
| [docs/02_tx_driver.md](docs/02_tx_driver.md) | Serializer, half-rate final mux, pre-driver, SST driver, FFE, impedance calibration, T-coil |
| [docs/03_rx_input_buffer.md](docs/03_rx_input_buffer.md) | ESD/T-coil, termination, AC coupling, CTLE, VGA, offset cancellation, samplers/DFE |
| [docs/04_clock_tree.md](docs/04_clock_tree.md) | LC-PLL, CML distribution spine, lane clock buffer & DCC, ILRO I/Q generation, phase interpolator, CDR |

| Schematic | Block |
|---|---|
| [00_top_level](schematics/00_top_level.svg) | Macro and one lane |
| [01_tx_sst_slice](schematics/01_tx_sst_slice.svg) | One SST driver slice with pre-driver |
| [02_tx_driver_array](schematics/02_tx_driver_array.svg) | 30-slice segmented driver, FFE tap mapping, T-coil |
| [03_tx_final_mux](schematics/03_tx_final_mux.svg) | Half-rate 2:1 mux |
| [04_rx_input_network](schematics/04_rx_input_network.svg) | RX pad, ESD, T-coil, termination, AC coupling |
| [05_rx_ctle](schematics/05_rx_ctle.svg) | Source-degenerated CTLE |
| [06_clock_tree_spine](schematics/06_clock_tree_spine.svg) | Center-fed clock spine for 16 lanes |
| [07_cml_clock_buffer](schematics/07_cml_clock_buffer.svg) | Shunt-peaked CML repeater |
| [08_ilro_quadrature](schematics/08_ilro_quadrature.svg) | Injection-locked ring for I/Q |
| [09_phase_interpolator](schematics/09_phase_interpolator.svg) | Current-mode phase interpolator |
| [10_lc_vco](schematics/10_lc_vco.svg) | PLL LC-VCO |

Netlists (SPICE subcircuits with placeholder models) are in [`netlists/`](netlists/).

| Folder | Contents |
|---|---|
| [`report/serdes_16x16G_report.pdf`](report/serdes_16x16G_report.pdf) | **Full design report (PDF)**: architecture, schematics, simulation waveforms, layout, open issues, netlists |
| [`sim/`](sim/) | `spice_sims.py` (ngspice: TX ZCAL/transient/mux, RX S11 + CTLE AC, CML spine, VCO, PI) and `behavioral_sims.py` (link eye, PLL, CDR, ILRO/DCC); plots in `sim/out/` |
| [`layout/`](layout/) | `gen_layout.py` → `serdes_16x16G.gds` plus views in `layout/img/` (floorplans, inductors, key devices; generic layers, not DRC/LVS-clean) |

Simulation status: the transistor-level runs use **placeholder level-3 models**, not a foundry PDK.
Every block meets its target at nominal, with three exceptions:
- PLL jitter is 409 fs against the 200 fs target (open item).
- CDR jitter tolerance is 0.28 UIpp at 10 MHz (marginal).
- ZCAL does not yet cover poly-resistor spread.

See section 7 of the report.

## Regenerating the figures

```bash
pip install schemdraw matplotlib numpy
python3 tools/gen_schematics.py      # -> schematics/*.svg
python3 tools/ctle_response.py       # -> docs/img/ctle_response.svg (+ prints the boost table)
# simulations, layout and report (needs ngspice, gdstk, scipy, markdown, playwright)
python3 sim/spice_sims.py && python3 sim/behavioral_sims.py
python3 layout/gen_layout.py
python3 report/build_report.py && node report/print_pdf.js
```

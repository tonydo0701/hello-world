# Phase A - ideal model sanity check (12FinFET)

All non-idealities disabled. Expected: SNDR = 6.02N + 1.76 dB (ENOB = N) for the core and for the TI-ADC at every input frequency, outputs bit-identical to an ideal quantiser, and no interleaving spurs.

## 1. Architecture selection (seeded random pick from the feasible set)

| Fs | N | feasible splits | N1 x N2 = M | fs_core | L2 sub-sampler | SAR max rate | timing slack |
|---|---|---|---|---|---|---|---|
| 56 GS/s | 6 | 27 | 16 x 4 = 64 | 875.0 MS/s | 3.50 GS/s | 1483 MS/s | 469 ps |
| 56 GS/s | 7 | 27 | 8 x 9 = 72 | 777.8 MS/s | 7.00 GS/s | 1199 MS/s | 451 ps |
| 56 GS/s | 8 | 25 | 8 x 8 = 64 | 875.0 MS/s | 7.00 GS/s | 991 MS/s | 133 ps |
| 72 GS/s | 6 | 15 | 8 x 11 = 88 | 818.2 MS/s | 9.00 GS/s | 1483 MS/s | 548 ps |
| 72 GS/s | 7 | 15 | 16 x 7 = 112 | 642.9 MS/s | 4.50 GS/s | 1199 MS/s | 721 ps |
| 72 GS/s | 8 | 14 | 16 x 9 = 144 | 500.0 MS/s | 4.50 GS/s | 991 MS/s | 990 ps |
| 100 GS/s | 6 | 19 | 8 x 17 = 136 | 735.3 MS/s | 12.50 GS/s | 1483 MS/s | 686 ps |
| 100 GS/s | 7 | 19 | 8 x 19 = 152 | 657.9 MS/s | 12.50 GS/s | 1199 MS/s | 686 ps |
| 100 GS/s | 8 | 19 | 16 x 11 = 176 | 568.2 MS/s | 6.25 GS/s | 991 MS/s | 750 ps |

Constraints: 0.5 <= fs_core <= 1 GS/s, N1 in {2,4,8,16}, L2 sub-sampler <= 16 GS/s, synchronous SAR conversion must fit in 1/fs_core.

## 2. SAR core timing budget (per conversion)

| N | t_track | t_DAC/bit | t_comp/bit | t_logic/bit | t_bit | t_conv | max fs_core |
|---|---|---|---|---|---|---|---|
| 6 | 29 ps | 29 ps | 51 ps | 22 ps | 103 ps | 674 ps | 1483 MS/s |
| 7 | 33 ps | 33 ps | 55 ps | 22 ps | 110 ps | 834 ps | 1199 MS/s |
| 8 | 37 ps | 37 ps | 58 ps | 22 ps | 118 ps | 1010 ps | 991 MS/s |

## 3. Stand-alone SAR core (ideal)

| N | fs_core | f_in | SNDR | ENOB | SFDR | ideal 6.02N+1.76 | bit-exact vs ideal quantiser |
|---|---|---|---|---|---|---|---|
| 6 | 735.3 MS/s | 81.0 MHz | 37.70 dB | 5.971 | 52.0 dB | 37.88 dB | yes |
| 6 | 735.3 MS/s | 360.3 MHz | 37.70 dB | 5.971 | 52.0 dB | 37.88 dB | yes |
| 7 | 657.9 MS/s | 72.4 MHz | 43.77 dB | 6.978 | 60.8 dB | 43.90 dB | yes |
| 7 | 657.9 MS/s | 322.4 MHz | 43.77 dB | 6.978 | 60.8 dB | 43.90 dB | yes |
| 8 | 568.2 MS/s | 62.6 MHz | 49.83 dB | 7.986 | 66.8 dB | 49.92 dB | yes |
| 8 | 568.2 MS/s | 278.4 MHz | 49.83 dB | 7.986 | 66.8 dB | 49.92 dB | yes |

## 4. Full TI-ADC (ideal), f_in near Nyquist

| Fs | N | M | f_in | SNDR | ENOB | SFDR | worst interleave spur | per-core ENOB (min/max) | bit-exact |
|---|---|---|---|---|---|---|---|---|---|
| 56 GS/s | 6 | 64 | 27.436 GHz | 37.70 dB | 5.971 | 51.7 dB | -65.3 dBc | 5.96 / 5.99 | yes |
| 56 GS/s | 7 | 72 | 27.438 GHz | 43.76 dB | 6.977 | 60.5 dB | -63.3 dBc | 6.93 / 7.02 | yes |
| 56 GS/s | 8 | 64 | 27.436 GHz | 49.81 dB | 7.982 | 67.5 dB | -72.6 dBc | 7.90 / 8.10 | yes |
| 72 GS/s | 6 | 88 | 35.281 GHz | 37.70 dB | 5.970 | 51.8 dB | -65.7 dBc | 5.96 / 5.99 | yes |
| 72 GS/s | 7 | 112 | 35.274 GHz | 43.76 dB | 6.976 | 60.6 dB | -63.6 dBc | 6.93 / 7.02 | yes |
| 72 GS/s | 8 | 144 | 35.275 GHz | 49.81 dB | 7.982 | 67.5 dB | -72.8 dBc | 7.90 / 8.10 | yes |
| 100 GS/s | 6 | 136 | 48.998 GHz | 37.70 dB | 5.971 | 51.7 dB | -65.6 dBc | 5.96 / 5.99 | yes |
| 100 GS/s | 7 | 152 | 49.000 GHz | 43.76 dB | 6.976 | 60.6 dB | -63.6 dBc | 6.93 / 7.02 | yes |
| 100 GS/s | 8 | 176 | 48.995 GHz | 49.81 dB | 7.982 | 67.6 dB | -72.5 dBc | 7.90 / 8.10 | yes |

Interleave spurs are bins at k*Fs/M and k*Fs/M +/- f_in; with ideal channels they hold only quantisation noise (no tones).

## 5. ENOB across input frequency (DC to Nyquist)

| Fs | N | ENOB min | ENOB max | SNDR spread |
|---|---|---|---|---|
| 56 GS/s | 6 | 5.971 | 5.971 | 0.00 dB |
| 56 GS/s | 7 | 6.977 | 6.977 | 0.00 dB |
| 56 GS/s | 8 | 7.982 | 7.982 | 0.00 dB |
| 72 GS/s | 6 | 5.970 | 5.970 | 0.00 dB |
| 72 GS/s | 7 | 6.976 | 6.976 | 0.00 dB |
| 72 GS/s | 8 | 7.982 | 7.982 | 0.00 dB |
| 100 GS/s | 6 | 5.971 | 5.971 | 0.00 dB |
| 100 GS/s | 7 | 6.976 | 6.976 | 0.00 dB |
| 100 GS/s | 8 | 7.982 | 7.982 | 0.00 dB |

**All TI-ADC outputs bit-identical to the ideal quantiser: YES** (every sample of every run above).

Largest difference between the sampled analogue input and the ideal sine: 1.5e-11 V (floating-point rounding only; 1 LSB at 8 bit = 3.9e-03 V).

Note: a full-scale sine through an ideal N-bit quantiser measures ~0.1-0.2 dB below 6.02N+1.76 because the formula assumes the quantisation error is uniform; the bit-exact match shows this is the quantiser itself, not a modelling error.

## Figures

- `spectra_ti_ideal.png` - TI-ADC spectra for all 9 targets
- `enob_vs_fin_ideal.png` - ENOB vs input frequency, core and TI-ADC
- `sar_timing_budget.png` - SAR conversion-time breakdown

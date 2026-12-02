# Phase B - one non-ideality at a time (22FDSOI)

Test conditions: sine at -1 dBFS, f_in = 0.49 Fs (coherent), 256 samples per core, ENOB referred to full scale = (SNDR + 1 dB - 1.76)/6.02. Mismatch results are the Monte-Carlo ensemble (noise power averaged over seeds). Default sampling mode = two-level track-and-hold (N1 front-end phases).

## B.0 Reference architectures (fewest cores that meet SAR timing)

| Fs | N | N1 x N2 = M | fs_core | L2 T/H rate | ideal SNDR @ -1 dBFS | ideal ENOB |
|---|---|---|---|---|---|---|
| 56 GS/s | 6 | 4 x 14 = 56 | 1000.0 MS/s | 14.00 GS/s | 37.12 dB | 6.04 |
| 56 GS/s | 7 | 4 x 16 = 64 | 875.0 MS/s | 14.00 GS/s | 42.66 dB | 6.96 |
| 56 GS/s | 8 | 4 x 20 = 80 | 700.0 MS/s | 14.00 GS/s | 48.75 dB | 7.97 |
| 72 GS/s | 6 | 8 x 9 = 72 | 1000.0 MS/s | 9.00 GS/s | 37.12 dB | 6.04 |
| 72 GS/s | 7 | 8 x 11 = 88 | 818.2 MS/s | 9.00 GS/s | 42.66 dB | 6.96 |
| 72 GS/s | 8 | 8 x 13 = 104 | 692.3 MS/s | 9.00 GS/s | 48.75 dB | 7.97 |
| 100 GS/s | 6 | 8 x 13 = 104 | 961.5 MS/s | 12.50 GS/s | 37.12 dB | 6.04 |
| 100 GS/s | 7 | 8 x 15 = 120 | 833.3 MS/s | 12.50 GS/s | 42.66 dB | 6.96 |
| 100 GS/s | 8 | 8 x 18 = 144 | 694.4 MS/s | 12.50 GS/s | 48.75 dB | 7.97 |

## B.1 Tolerance per non-ideality (alone) for 0.5-bit ENOB loss

Each cell: **simulated** value that costs 0.5 bit (SNDR -3 dB) / closed-form prediction / value that costs 1 dB SNDR (a realistic per-item budget). '-' = not reached in the sweep range (i.e. harmless over the whole range).

### 6-bit

| Non-ideality | unit | 56 GS/s | 72 GS/s | 100 GS/s |
|---|---|---|---|---|
| Sampling kT/C noise | fF (Cs per side) | **-** / - / 1.62 | **-** / - / 1.61 | **-** / - / 1.62 |
| CDAC unit-cap mismatch | % (sigma dC/C, 1 unit) | **9.97** / 7.28 / 5.03 | **9.91** / 7.28 / 4.97 | **9.46** / 7.28 / 4.83 |
| Comparator noise | LSB rms | **0.281** / 0.289 / 0.145 | **0.28** / 0.289 / 0.144 | **0.279** / 0.289 / 0.145 |
| Comparator offset (= core offset mismatch) | LSB (sigma) | **0.29** / 0.291 / 0.149 | **0.283** / 0.291 / 0.146 | **0.291** / 0.29 / 0.15 |
| CDAC settling, binary | time constants per bit | **2.59** / - / 3.28 | **2.6** / - / 3.28 | **2.59** / - / 3.27 |
| CDAC settling, 1 redundant cycle | time constants per bit | **-** / - / 2.31 | **-** / - / 2.31 | **-** / - / 2.31 |
| Core gain mismatch | % (sigma) | **1.36** / 1.45 / 0.697 | **1.36** / 1.44 / 0.7 | **1.31** / 1.44 / 0.672 |
| Timing skew between L1 phases (T/H mode) | fs (sigma) | **73.3** / 95.9 / 36.5 | **60.6** / 69.1 / 31.1 | **43.2** / 49.7 / 21.4 |
| Timing skew between cores, DIRECT sampling | fs (sigma) | **81.3** / 83.8 / 40.2 | **62.7** / 65.1 / 32 | **45.9** / 46.7 / 22.7 |
| Timing skew between cores, T/H mode | fs (sigma) | **-** / - / - | **-** / - / - | **-** / - / - |
| L2 T/H bandwidth mismatch (BW = Fs) | % (sigma) | **3.4** / 3.76 / 1.77 | **5.44** / 3.48 / 2.84 | **4.17** / 3.48 / 2.07 |
| Core sampling BW mismatch, DIRECT (BW = Fs) | % (sigma) | **3** / 3.28 / 1.49 | **3.19** / 3.28 / 1.64 | **3.19** / 3.27 / 1.64 |
| Core acquisition BW mismatch, T/H mode | % (sigma) | **18** / - / 10 | **19.1** / - / 11.4 | **19.3** / - / 11.7 |
| Random jitter (source + L1) | fs rms | **78.9** / 83.1 / 39.7 | **62.2** / 64.6 / 31.5 | **44.3** / 46.5 / 22.9 |
| L2/core clock jitter, DIRECT sampling | fs rms | **78.9** / 83.1 / 39.7 | **62.2** / 64.6 / 31.5 | **44.3** / 46.5 / 22.9 |
| L2/core clock jitter, T/H mode | fs rms | **-** / - / - | **-** / - / - | **-** / - / - |
| L1 input-buffer bandwidth | x Fs | **0.494** / 0.49 / 1.51 | **0.494** / 0.49 / 1.51 | **0.493** / 0.49 / 1.51 |
| Buffer HD3 (at -1 dBFS) | dBc | **-37.7** / -36.9 / -47.2 | **-37.7** / -36.9 / -47.2 | **-37.7** / -36.9 / -47.2 |
| Buffer HD2 (at -1 dBFS) | dBc | **-38.3** / -36.9 / -44.1 | **-38.3** / -36.9 / -44.1 | **-38.3** / -36.9 / -44.1 |

### 7-bit

| Non-ideality | unit | 56 GS/s | 72 GS/s | 100 GS/s |
|---|---|---|---|---|
| Sampling kT/C noise | fF (Cs per side) | **1.5** / 1.63 / 6.13 | **1.52** / 1.63 / 5.98 | **1.52** / 1.63 / 5.81 |
| CDAC unit-cap mismatch | % (sigma dC/C, 1 unit) | **6.8** / 5.13 / 3.36 | **6.72** / 5.13 / 3.32 | **6.84** / 5.13 / 3.33 |
| Comparator noise | LSB rms | **0.302** / 0.289 / 0.147 | **0.3** / 0.289 / 0.147 | **0.303** / 0.289 / 0.147 |
| Comparator offset (= core offset mismatch) | LSB (sigma) | **0.305** / 0.291 / 0.155 | **0.304** / 0.29 / 0.153 | **0.306** / 0.29 / 0.154 |
| CDAC settling, binary | time constants per bit | **2.98** / - / 3.66 | **2.98** / - / 3.66 | **2.98** / - / 3.66 |
| CDAC settling, 1 redundant cycle | time constants per bit | **2.09** / - / 2.39 | **2.1** / - / 2.39 | **2.1** / - / 2.39 |
| Core gain mismatch | % (sigma) | **0.763** / 0.722 / 0.379 | **0.713** / 0.72 / 0.356 | **0.734** / 0.719 / 0.368 |
| Timing skew between L1 phases (T/H mode) | fs (sigma) | **38.8** / 48 / 19.5 | **32.4** / 34.5 / 16.6 | **22.7** / 24.9 / 11.4 |
| Timing skew between cores, DIRECT sampling | fs (sigma) | **42.9** / 41.9 / 21.2 | **33.6** / 32.5 / 17.4 | **23.8** / 23.4 / 11.9 |
| Timing skew between cores, T/H mode | fs (sigma) | **-** / - / - | **-** / - / - | **-** / - / - |
| L2 T/H bandwidth mismatch (BW = Fs) | % (sigma) | **1.94** / 1.88 / 0.999 | **1.8** / 1.74 / 0.892 | **1.81** / 1.74 / 0.893 |
| Core sampling BW mismatch, DIRECT (BW = Fs) | % (sigma) | **1.79** / 1.64 / 0.874 | **1.7** / 1.64 / 0.82 | **1.76** / 1.63 / 0.851 |
| Core acquisition BW mismatch, T/H mode | % (sigma) | **19.3** / - / 13.7 | **16.7** / - / 12.5 | **19.2** / - / 13.6 |
| Random jitter (source + L1) | fs rms | **42.3** / 41.5 / 21.9 | **33.1** / 32.3 / 16.2 | **23.7** / 23.3 / 11.8 |
| L2/core clock jitter, DIRECT sampling | fs rms | **42.3** / 41.5 / 21.9 | **33.1** / 32.3 / 16.2 | **23.7** / 23.3 / 11.8 |
| L2/core clock jitter, T/H mode | fs rms | **-** / - / - | **-** / - / - | **-** / - / - |
| L1 input-buffer bandwidth | x Fs | **0.481** / 0.49 / 0.92 | **0.482** / 0.49 / 0.921 | **0.482** / 0.49 / 0.921 |
| Buffer HD3 (at -1 dBFS) | dBc | **-43.2** / -42.9 / -48.2 | **-43.2** / -42.9 / -48.3 | **-43.2** / -42.9 / -48.2 |
| Buffer HD2 (at -1 dBFS) | dBc | **-42.8** / -42.9 / -47.8 | **-42.8** / -42.9 / -47.8 | **-42.8** / -42.9 / -47.8 |

### 8-bit

| Non-ideality | unit | 56 GS/s | 72 GS/s | 100 GS/s |
|---|---|---|---|---|
| Sampling kT/C noise | fF (Cs per side) | **6.22** / 6.51 / 25.1 | **6.17** / 6.51 / 25 | **6.25** / 6.51 / 25.2 |
| CDAC unit-cap mismatch | % (sigma dC/C, 1 unit) | **4.77** / 3.62 / 2.33 | **4.8** / 3.62 / 2.33 | **4.76** / 3.62 / 2.35 |
| Comparator noise | LSB rms | **0.301** / 0.289 / 0.147 | **0.297** / 0.289 / 0.146 | **0.3** / 0.289 / 0.146 |
| Comparator offset (= core offset mismatch) | LSB (sigma) | **0.298** / 0.291 / 0.148 | **0.307** / 0.29 / 0.154 | **0.3** / 0.29 / 0.15 |
| CDAC settling, binary | time constants per bit | **3.39** / - / 3.98 | **3.39** / - / 3.98 | **3.39** / - / 3.99 |
| CDAC settling, 1 redundant cycle | time constants per bit | **2.35** / - / 2.6 | **2.35** / - / 2.6 | **2.35** / - / 2.61 |
| Core gain mismatch | % (sigma) | **0.379** / 0.36 / 0.191 | **0.357** / 0.36 / 0.183 | **0.357** / 0.359 / 0.183 |
| Timing skew between L1 phases (T/H mode) | fs (sigma) | **19.4** / 24 / 9.96 | **16.2** / 17.3 / 7.87 | **11.4** / 12.4 / 5.77 |
| Timing skew between cores, DIRECT sampling | fs (sigma) | **21.1** / 20.9 / 10.6 | **17.2** / 16.2 / 8.42 | **11.9** / 11.7 / 5.99 |
| Timing skew between cores, T/H mode | fs (sigma) | **-** / - / - | **-** / - / - | **-** / - / - |
| L2 T/H bandwidth mismatch (BW = Fs) | % (sigma) | **0.988** / 0.94 / 0.49 | **1.08** / 0.87 / 0.523 | **0.883** / 0.87 / 0.448 |
| Core sampling BW mismatch, DIRECT (BW = Fs) | % (sigma) | **0.823** / 0.819 / 0.422 | **0.83** / 0.818 / 0.426 | **0.813** / 0.817 / 0.421 |
| Core acquisition BW mismatch, T/H mode | % (sigma) | **15.2** / - / 11.9 | **15.6** / - / 11.9 | **13.6** / - / 10.8 |
| Random jitter (source + L1) | fs rms | **21.3** / 20.8 / 10.3 | **16.2** / 16.2 / 8.3 | **11.6** / 11.6 / 5.89 |
| L2/core clock jitter, DIRECT sampling | fs rms | **21.3** / 20.8 / 10.3 | **16.2** / 16.2 / 8.3 | **11.6** / 11.6 / 5.89 |
| L2/core clock jitter, T/H mode | fs rms | **-** / - / - | **-** / - / - | **-** / - / - |
| L1 input-buffer bandwidth | x Fs | **0.461** / 0.49 / 0.857 | **0.461** / 0.49 / 0.857 | **0.461** / 0.49 / 0.857 |
| Buffer HD3 (at -1 dBFS) | dBc | **-48.8** / -48.9 / -54.2 | **-48.8** / -48.9 / -54.2 | **-48.8** / -48.9 / -54.2 |
| Buffer HD2 (at -1 dBFS) | dBc | **-48.6** / -48.9 / -54.1 | **-48.6** / -48.9 / -54.1 | **-48.6** / -48.9 / -54.1 |

For 'larger is better' items (Cs, settling time constants, L1 bandwidth) the value is the minimum required.

## B.2 Simulation vs closed form

Over 974 sweep points with a visible effect (>0.5 dB loss), simulated minus predicted SNDR: mean +0.10 dB, std 0.83 dB, 95% within +/-2.15 dB. The residual spread is the finite number of random draws (N1 = 4-16 phases for L1 skew/BW).

| Non-ideality | points | mean (sim - closed form) | mean abs |
|---|---|---|---|
| Sampling kT/C noise | 45 | -0.02 dB | 0.12 dB |
| CDAC unit-cap mismatch | 54 | +1.58 dB | 1.58 dB |
| Comparator noise | 81 | +0.92 dB | 0.98 dB |
| Comparator offset (= core offset mismatch) | 87 | +0.21 dB | 0.25 dB |
| Core gain mismatch | 63 | +0.12 dB | 0.21 dB |
| Timing skew between L1 phases (T/H mode) | 69 | -0.78 dB | 0.78 dB |
| Timing skew between cores, DIRECT sampling | 69 | +0.19 dB | 0.22 dB |
| L2 T/H bandwidth mismatch (BW = Fs) | 75 | +0.26 dB | 0.88 dB |
| Core sampling BW mismatch, DIRECT (BW = Fs) | 78 | -0.23 dB | 0.39 dB |
| Random jitter (source + L1) | 79 | +0.02 dB | 0.07 dB |
| L2/core clock jitter, DIRECT sampling | 79 | +0.02 dB | 0.07 dB |
| L1 input-buffer bandwidth | 69 | +0.06 dB | 0.21 dB |
| Buffer HD3 (at -1 dBFS) | 63 | -0.92 dB | 0.93 dB |
| Buffer HD2 (at -1 dBFS) | 63 | +0.09 dB | 0.22 dB |

## B.3 Comparator metastability: error rate vs speed

Synchronous SAR: each decision gets a fixed regeneration window t_regen; a decision is metastable if |V_cmp| < V_min = V_out exp(-t_regen / tau). Closed form P(metastable conversion) = 2 (V_min/LSB)(1 - 2^-N). Simulated on a stand-alone core with 400k uniformly distributed samples. 'random' mode: unresolved bit takes a random value (benign, <= ~1 LSB); 'stall' mode: that bit and all later bits are lost (sparkle code).

| V_min / LSB | t_comp per bit | P_meta sim | P_meta closed form | P(err > 2.5 LSB) random | P(err > 2.5 LSB) stall | max err stall |
|---|---|---|---|---|---|---|
| 2^-0 | 60 ps | 1.00e+00 | 1.00e+00 | 0.0e+00 | 4.9e-01 | 128 LSB |
| 2^-1 | 65 ps | 9.96e-01 | 9.96e-01 | 0.0e+00 | 2.5e-01 | 128 LSB |
| 2^-2 | 70 ps | 4.97e-01 | 4.98e-01 | 0.0e+00 | 1.2e-01 | 128 LSB |
| 2^-3 | 75 ps | 2.48e-01 | 2.49e-01 | 0.0e+00 | 6.1e-02 | 128 LSB |
| 2^-4 | 80 ps | 1.24e-01 | 1.25e-01 | 0.0e+00 | 3.0e-02 | 128 LSB |
| 2^-5 | 85 ps | 6.22e-02 | 6.23e-02 | 0.0e+00 | 1.5e-02 | 128 LSB |
| 2^-6 | 90 ps | 3.11e-02 | 3.11e-02 | 0.0e+00 | 7.7e-03 | 128 LSB |
| 2^-7 | 94 ps | 1.57e-02 | 1.56e-02 | 0.0e+00 | 3.9e-03 | 128 LSB |
| 2^-8 | 99 ps | 7.88e-03 | 7.78e-03 | 0.0e+00 | 2.0e-03 | 128 LSB |
| 2^-9 | 104 ps | 3.94e-03 | 3.89e-03 | 0.0e+00 | 1.0e-03 | 128 LSB |
| 2^-10 | 109 ps | 2.04e-03 | 1.95e-03 | 0.0e+00 | 5.5e-04 | 128 LSB |
| 2^-11 | 114 ps | 1.06e-03 | 9.73e-04 | 0.0e+00 | 2.8e-04 | 128 LSB |

### Required comparator time for a target metastability rate

Extrapolated with the (validated) closed form. fs_core,max = synchronous SAR with that comparator window on every bit; an asynchronous SAR only needs it on the rare slow decision, which is the standard mitigation.

| Process | N | P_meta / conversion | t_regen / bit | t_comp / bit | SAR fs_core,max | metastable events per second at 100 GS/s |
|---|---|---|---|---|---|---|
| 22FDSOI | 6 | 1e-02 | 60 ps | 88 ps | 983 MS/s | 1.0e+09 |
| 22FDSOI | 6 | 1e-06 | 124 ps | 152 ps | 712 MS/s | 1.0e+05 |
| 22FDSOI | 6 | 1e-09 | 173 ps | 201 ps | 590 MS/s | 1.0e+02 |
| 22FDSOI | 6 | 1e-12 | 221 ps | 249 ps | 504 MS/s | 1.0e-01 |
| 22FDSOI | 7 | 1e-02 | 65 ps | 93 ps | 798 MS/s | 1.0e+09 |
| 22FDSOI | 7 | 1e-06 | 129 ps | 157 ps | 587 MS/s | 1.0e+05 |
| 22FDSOI | 7 | 1e-09 | 177 ps | 205 ps | 490 MS/s | 1.0e+02 |
| 22FDSOI | 7 | 1e-12 | 226 ps | 254 ps | 420 MS/s | 1.0e-01 |
| 22FDSOI | 8 | 1e-02 | 69 ps | 97 ps | 663 MS/s | 1.0e+09 |
| 22FDSOI | 8 | 1e-06 | 134 ps | 162 ps | 494 MS/s | 1.0e+05 |
| 22FDSOI | 8 | 1e-09 | 182 ps | 210 ps | 415 MS/s | 1.0e+02 |
| 22FDSOI | 8 | 1e-12 | 231 ps | 259 ps | 357 MS/s | 1.0e-01 |
| 12FinFET | 6 | 1e-02 | 42 ps | 64 ps | 1334 MS/s | 1.0e+09 |
| 12FinFET | 6 | 1e-06 | 88 ps | 110 ps | 975 MS/s | 1.0e+05 |
| 12FinFET | 6 | 1e-09 | 123 ps | 145 ps | 811 MS/s | 1.0e+02 |
| 12FinFET | 6 | 1e-12 | 157 ps | 179 ps | 694 MS/s | 1.0e-01 |
| 12FinFET | 7 | 1e-02 | 45 ps | 67 ps | 1084 MS/s | 1.0e+09 |
| 12FinFET | 7 | 1e-06 | 92 ps | 114 ps | 803 MS/s | 1.0e+05 |
| 12FinFET | 7 | 1e-09 | 126 ps | 148 ps | 673 MS/s | 1.0e+02 |
| 12FinFET | 7 | 1e-12 | 161 ps | 183 ps | 579 MS/s | 1.0e-01 |
| 12FinFET | 8 | 1e-02 | 49 ps | 71 ps | 901 MS/s | 1.0e+09 |
| 12FinFET | 8 | 1e-06 | 95 ps | 117 ps | 676 MS/s | 1.0e+05 |
| 12FinFET | 8 | 1e-09 | 130 ps | 152 ps | 570 MS/s | 1.0e+02 |
| 12FinFET | 8 | 1e-12 | 164 ps | 186 ps | 492 MS/s | 1.0e-01 |

## B.4 SAR speed sensitivity (8-bit core)

Nominal 22FDSOI 8-bit SAR fs_core,max = 731 MS/s. Change of max rate when one process number moves by -30% / +30%:

| Parameter | -30% | +30% |
|---|---|---|
| t_logic | +5.6% | -5.0% |
| t_comp0 | +5.2% | -4.7% |
| tau_comp | +10.0% | -8.3% |
| tau_dac | +9.6% | -8.1% |
| tau_track | +1.1% | -1.1% |
| t_reset | +0.9% | -0.9% |

## B.5 Realistic combined scenario (does the budget add up?)

Assumed values (representative of a calibrated state-of-the-art design; all are parameters):

| Item | Value |
|---|---|
| jitter (source 40 fs + L1 30 fs) | 50 fs rms total |
| L1 phase skew after calibration | 50 fs sigma |
| core-level skew (no effect in T/H mode) | 1 ps sigma |
| core gain mismatch after calibration | 0.2 % sigma |
| comparator / core offset after calibration | 0.25 LSB sigma |
| L2 T/H bandwidth = Fs, mismatch | 1 % sigma |
| L1 buffer bandwidth | 1.5 x Fs (attenuation NOT equalised) |
| buffer HD3 / HD2 at -1 dBFS | -45 dBc / -55 dBc |
| sampling cap | CDAC total (2^N x 1 fF) -> kT/C on |
| unit-cap mismatch | 1 % |
| comparator noise | 0.3 LSB rms |
| DAC settling / metastability | on, at the design timing budget |

| Fs | N | f_in | simulated SNDR | ENOB | closed-form budget | top-3 contributors (SNR each) |
|---|---|---|---|---|---|---|
| 56 GS/s | 6 | 0.10 Fs | 31.9 dB | 5.17 | 32.0 dB | comparator noise 36 dB, quantisation 37 dB, offset mismatch 38 dB |
| 56 GS/s | 6 | 0.49 Fs | 30.1 dB | 4.87 | 30.1 dB | comparator noise 35 dB, quantisation 36 dB, offset mismatch 37 dB |
| 56 GS/s | 7 | 0.10 Fs | 37.1 dB | 6.04 | 37.1 dB | comparator noise 43 dB, quantisation 43 dB, offset mismatch 44 dB |
| 56 GS/s | 7 | 0.49 Fs | 34.0 dB | 5.52 | 34.3 dB | comparator noise 41 dB, jitter 41 dB, quantisation 42 dB |
| 56 GS/s | 8 | 0.10 Fs | 40.7 dB | 6.63 | 40.9 dB | HD3 45 dB, comparator noise 49 dB, quantisation 49 dB |
| 56 GS/s | 8 | 0.49 Fs | 36.6 dB | 5.95 | 36.6 dB | jitter 41 dB, L1 skew 43 dB, comparator noise 47 dB |
| 72 GS/s | 6 | 0.10 Fs | 31.9 dB | 5.17 | 31.9 dB | comparator noise 36 dB, quantisation 37 dB, offset mismatch 38 dB |
| 72 GS/s | 6 | 0.49 Fs | 29.7 dB | 4.81 | 29.7 dB | comparator noise 35 dB, quantisation 36 dB, offset mismatch 37 dB |
| 72 GS/s | 7 | 0.10 Fs | 37.0 dB | 6.02 | 37.0 dB | comparator noise 43 dB, quantisation 43 dB, offset mismatch 44 dB |
| 72 GS/s | 7 | 0.49 Fs | 33.2 dB | 5.39 | 33.3 dB | jitter 39 dB, L1 skew 40 dB, comparator noise 41 dB |
| 72 GS/s | 8 | 0.10 Fs | 40.6 dB | 6.61 | 40.6 dB | HD3 45 dB, comparator noise 49 dB, quantisation 49 dB |
| 72 GS/s | 8 | 0.49 Fs | 35.3 dB | 5.74 | 34.9 dB | jitter 39 dB, L1 skew 40 dB, comparator noise 47 dB |
| 100 GS/s | 6 | 0.10 Fs | 31.8 dB | 5.15 | 31.9 dB | comparator noise 36 dB, quantisation 37 dB, offset mismatch 38 dB |
| 100 GS/s | 6 | 0.49 Fs | 28.8 dB | 4.66 | 28.9 dB | comparator noise 35 dB, quantisation 36 dB, jitter 36 dB |
| 100 GS/s | 7 | 0.10 Fs | 36.8 dB | 5.99 | 36.8 dB | comparator noise 43 dB, quantisation 43 dB, offset mismatch 44 dB |
| 100 GS/s | 7 | 0.49 Fs | 32.1 dB | 5.20 | 31.6 dB | jitter 36 dB, L1 skew 37 dB, comparator noise 41 dB |
| 100 GS/s | 8 | 0.10 Fs | 40.1 dB | 6.53 | 40.2 dB | HD3 45 dB, comparator noise 49 dB, quantisation 49 dB |
| 100 GS/s | 8 | 0.49 Fs | 32.4 dB | 5.25 | 32.7 dB | jitter 36 dB, L1 skew 37 dB, comparator noise 47 dB |

Simulated minus closed-form budget over all 18 cases: mean -0.05 dB, max |gap| 0.42 dB. DAC settling and metastability (random mode) are in the simulation only; the rest of the gap is the finite random draw of N1 L1 phases.

## Figures

- `error_budget_realistic.png`
- `jitter_enob_ceiling.png`
- `metastability.png`
- `sar_speed_sensitivity.png`
- `sweep_buffers.png`
- `sweep_clock.png`
- `sweep_interleaving.png`
- `sweep_sar_core.png`
- `timing_tolerance_vs_fs.png`

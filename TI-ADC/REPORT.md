# Ultra-high-speed TI-SAR ADC — Architecture Evaluation (Phases A + B)

Targets: Fs = 56 / 72 / 100 GS/s, N = 6 / 7 / 8 bit, SAR cores at ~0.5–1 GS/s in
22 nm FD-SOI and 12 nm FinFET, two-level front end (L1 input buffer → N1
track-and-holds → N2 SAR cores each). All results come from the parameterised
model in `src/ti_adc/` and are reproducible with `scripts/phase_a_ideal.py` and
`scripts/phase_b_nonideal.py`.

> **Process numbers are illustrative placeholders** (see `src/ti_adc/process.py`).
> Conclusions about *timing* (core speed, core count, metastability) scale with
> them; conclusions about *accuracy* (jitter, skew, mismatch, linearity
> tolerances) do not depend on them.

---

## 1. Executive summary

1. **The modelling framework is validated.**
   - With everything ideal, the core and the full TI-ADC hit ENOB = N at every input
     frequency up to Nyquist. Their outputs are bit-identical to a textbook quantiser
     for all 9 targets (Phase A).
   - With one non-ideality at a time, the simulation agrees with closed-form theory to
     **+0.1 ± 0.8 dB** over 974 sweep points (Phase B).
   - With all non-idealities together (realistic scenario), simulation and the
     closed-form budget agree within **0.42 dB** in all 18 cases. The budget can
     therefore be used directly for optimisation (Phase C).

2. **At these rates the ADC is limited by timing accuracy, not by the SAR core.**
   - The tolerances below are for a 1 dB SNDR loss (a realistic share of the error
     budget per item) at f_in ≈ Fs/2.
   - At 100 GS/s an 8-bit converter needs **≤ 6 fs rms jitter**, **≤ 6 fs residual
     phase skew** and **≤ 0.45 % bandwidth mismatch**.
   - Even 6 bits at 100 GS/s needs ≤ 23 fs jitter.
   - By comparison, the core-level items (kT/C, capacitor mismatch, DAC settling,
     comparator noise) are comfortable or are fixed by standard calibration.

3. **Realistic expectation** (50 fs jitter, 50 fs residual skew after calibration, 1 %
   bandwidth mismatch, −45 dBc HD3, calibrated offset/gain):

   | f_in = 0.49 Fs | 6 bit | 7 bit | 8 bit |
   |---|---|---|---|
   | 56 GS/s | 4.9 ENOB | 5.5 | **6.0** |
   | 72 GS/s | 4.8 | 5.4 | **5.7** |
   | 100 GS/s | 4.7 | **5.2** | 5.3 |

   At low input frequency (0.1 Fs), 8 bit gives ≈ 6.5–6.6 ENOB. Going from 7 to 8 bits
   is worth +0.4 ENOB at 56 GS/s but only +0.05 (simulated) to +0.18 (budget) ENOB at
   100 GS/s, where jitter and skew dominate. It is worth ≈ +0.5 ENOB only if jitter
   **and** skew are both ≤ ~20 fs.

4. **The two-level track-and-hold front end is the right choice, and the model shows why.**
   - Core-level skew (swept up to 3 ps), core clock jitter (up to 1 ps) and core
     bandwidth mismatch have **no measurable effect**: the cores digitise a held value.
   - Only **N1 = 4–8 sampling phases** need fs-level skew and bandwidth matching or
     calibration, instead of M = 56–144 with direct sampling.

5. **Metastability sets the real core speed.**
   - A synchronous SAR budgeted only for "most decisions" (the Phase A design) is
     metastable in **12 % of conversions**. If unresolved bits are lost, that produces
     sparkle errors up to **128 LSB** in 3 % of conversions.
   - Limiting this to 10⁻⁹ per conversion cuts the 8-bit core from 731 to
     **415 MS/s** (22FDSOI) or from 991 to **570 MS/s** (12FinFET). An 8-bit 100 GS/s
     ADC then needs about 240 or 176 cores respectively.
   - Remedy: asynchronous SAR with metastability detection.

## 2. Recommendation

| Decision | Recommendation | Why (evidence) |
|---|---|---|
| Front-end topology | **2-level hierarchical T/H**, N1 = 8 phases (Fs/8 = 7–12.5 GS/s), N2 = 9–18 cores per phase | Core-level skew, jitter and BW mismatch become irrelevant (§4.2). Only 8 phases to calibrate. |
| Resolution vs rate | **100 GS/s → 7-bit cores** (≈5.2 ENOB at Nyquist). **56 GS/s → 8-bit** (≈6.0). **72 GS/s → 7 or 8 bit**, decided by the achievable jitter | At 100 GS/s, 8 bit buys only +0.05–0.18 ENOB at 50 fs jitter/skew. It needs both ≤ ~20 fs to be worth ~+0.5 ENOB (§5) |
| Process | **12 nm FinFET** for 72–100 GS/s. 22FDSOI is adequate for 56 GS/s | 12FinFET: 104 instead of 144 cores for 100G/8b; 37 % more core speed at equal metastability rate |
| SAR core | **Asynchronous SAR, 1 redundant cycle, metastability detector**. DAC settle budget ≈ 4 τ (not 6.2 τ). Comparator noise ≤ 0.15 LSB | Settling needs only 3.4–4 τ for ≤ 1 dB loss (§4.1). Redundancy cuts that to 2.6 τ. Metastability trade-off in §4.4 |
| Sampling capacitor | Size by kT/C + mismatch, not by a 1 fF unit: **Cs ≈ 50 fF (8b), ≈ 12 fF (7b), a few fF (6b, parasitic-limited)** | kT/C needs ≥ 25 / 6 / 1.6 fF. Unit-cap σ may be 2.3 / 3.3 / 5 %, so the unit can shrink to ~0.2 fF at 8 b (§4.1). This is a ~5× smaller load on the L2 buffers |
| Calibration | Background **offset** (to 0.15 LSB), **gain** (to 0.18 %), **N1-phase skew** (to < 10 fs at 8b/100G) | Tolerance table §3 |
| Bandwidth | L1 buffer **≥ 0.9 Fs**. L2 T/H **BW ≥ 1.5–2 Fs** to relax mismatch | At BW = 2 Fs the mismatch tolerance relaxes ≈ 1.85× (closed form) |
| Clock | Budget **≤ 25 fs (6–7b) / ≤ 10 fs (8b) total jitter**, including the L1 distribution | Single most limiting item (§5) |

## 3. Key design difficulties (ranked)

| # | Difficulty | Requirement (1 dB SNDR loss, f_in ≈ Fs/2) | Why it is hard |
|---|---|---|---|
| 1 | **Sampling-clock jitter** | 8b: 10 / 8 / 6 fs at 56 / 72 / 100 GS/s. 7b: 22 / 16 / 12 fs. 6b: 40 / 32 / 23 fs | Cannot be calibrated. A clean source plus L1 distribution of several tens of fs puts ENOB at Nyquist at ~5.7 at 100 GS/s **regardless of N** (`jitter_enob_ceiling.png`) |
| 2 | **Residual L1 phase skew** | 8b: 10 / 8 / 6 fs. 7b: 20 / 17 / 11 fs. 6b: 37 / 31 / 21 fs | Raw skew is ps-level, so a background skew calibration with sub-10 fs resolution and stability is needed. The T/H hierarchy limits it to N1 phases |
| 3 | **Front-end bandwidth and linearity** | L1 BW ≈ 0.9–1 Fs (closed form 0.96 Fs for any N) unless equalised. HD3 ≤ −54 dBc (8b) / −48 (7b) / −47 (6b) | ≈ 90–100 GHz bandwidth together with −54 dBc HD3 at −1 dBFS in one buffer, at 100 GS/s |
| 4 | **L2 T/H bandwidth mismatch** | 8b: 0.45–0.52 %. 7b: 0.9–1.0 %. 6b: 1.8–2.8 % (BW = Fs) | Frequency dependent, so gain/skew calibration cannot fully remove it. Needs layout matching or BW ≫ Fs (costs power) |
| 5 | **Metastability vs core speed** | P ≤ 10⁻⁹ → 8b core ≤ 415 MS/s (22FDSOI) / 570 MS/s (12FinFET) | Sparkle errors up to 128 LSB. Pushes core count to 176–240 for 100G/8b. Needs async SAR + detection |
| 6 | **Number of cores** | 56–144 (reference designs), up to ~240 with strict metastability | Load on the L2 buffers, clock fan-out, area, calibration engine size, inter-core routing |
| 7 | Gain / offset mismatch | gain 0.18 % (8b) / 0.37 % (7b) / 0.7 % (6b). Offset 0.15 LSB | Standard background calibration, but must hold over temperature/voltage |

## 4. Detailed results

Full tables: `results/phase_b/RESULTS.md` (22FDSOI) and `results/phase_b_12FinFET/RESULTS.md`.
Figures: `results/phase_b/*.png`.

### 4.0 Method

- One non-ideality at a time, swept over 2–3 decades, all others ideal.
- Test signal: −1 dBFS coherent sine at 0.49 Fs.
- ENOB referred to full scale = (SNDR + 1 − 1.76)/6.02.
- Mismatch items: Monte-Carlo ensemble over 2–5 seeds.
- Reference architecture per target: the fewest cores whose SAR still meets timing.

| Target | 22FDSOI N1×N2 = M (fs_core) | 12FinFET N1×N2 = M (fs_core) |
|---|---|---|
| 56G 6/7/8b | 4×14=56 (1000) / 4×16=64 (875) / 4×20=80 (700 MS/s) | 56 / 56 / 4×15=60 (933) |
| 72G 6/7/8b | 8×9=72 (1000) / 8×11=88 (818) / 8×13=104 (692) | 72 / 72 / 8×10=80 (900) |
| 100G 6/7/8b | 8×13=104 (962) / 8×15=120 (833) / 8×18=144 (694) | 104 / 104 / 104 (962) |

### 4.1 SAR core (`sweep_sar_core.png`)

| Item | 6b | 7b | 8b | Comment |
|---|---|---|---|---|
| kT/C: min Cs per side (1 dB) | 1.6 fF | 6 fF | 25 fF | Matches 2kT/C closed form to 0.1 dB |
| Unit-cap mismatch σ (1 dB) | 4.9 % | 3.3 % | 2.3 % | Closed form ~1.6 dB conservative (part of the error is a gain error) |
| Comparator noise (1 dB) | 0.145 LSB | 0.147 LSB | 0.147 LSB | Scales with LSB. Sim ~1 dB better than "white input noise" at large noise |
| Comparator offset σ (1 dB) | 0.15 LSB | 0.15 LSB | 0.15 LSB | = core offset mismatch, spurs at k·Fs/M |
| DAC settling, binary (1 dB) | 3.3 τ | 3.7 τ | 4.0 τ | The Phase A budget of 6.2 τ is over-designed |
| DAC settling, +1 redundant cycle | 2.3 τ | 2.4 τ | 2.6 τ | Saves ~35 % DAC time per cycle but adds a cycle. Net benefit only when DAC settling dominates t_bit or with async SAR |

**Speed sensitivity (8-bit core, ±30 % per parameter, `sar_speed_sensitivity.png`):**
latch τ (+10/−8 %) ≈ DAC τ (+10/−8 %) > logic delay ≈ comparator fixed delay (±5 %) ≫ track, reset (±1 %).

### 4.2 Interleaving (`sweep_interleaving.png`)

| Item (1 dB / 0.5 bit) | 6b @100G | 7b @100G | 8b @100G | 8b @56G |
|---|---|---|---|---|
| Gain mismatch σ | 0.67 / 1.3 % | 0.37 / 0.73 % | 0.18 / 0.36 % | 0.19 / 0.38 % |
| L1 phase skew σ (T/H) | 21 / 43 fs | 11 / 23 fs | 5.8 / 11 fs | 10 / 19 fs |
| Core skew σ, DIRECT sampling | 23 / 46 fs | 12 / 24 fs | 6.0 / 12 fs | 11 / 21 fs |
| Core skew σ, **T/H mode** | **no effect up to 3 ps** | same | same | same |
| L2 T/H BW mismatch σ (BW = Fs) | 2.1 / 4.2 % | 0.89 / 1.8 % | 0.45 / 0.88 % | 0.49 / 0.99 % |
| Core BW mismatch, DIRECT (BW = Fs) | 1.6 / 3.2 % | 0.85 / 1.8 % | 0.42 / 0.81 % | 0.42 / 0.82 % |
| Core acquisition BW mismatch, **T/H mode** | ~12 / 19 % | ~14 / 19 % | ~11 / 14 % | ~12 / 15 % |

### 4.3 Clock and buffers (`sweep_clock.png`, `sweep_buffers.png`, `timing_tolerance_vs_fs.png`)

- **Jitter (1 dB / 0.5 bit), 8b:**
  - 10 / 21 fs at 56 GS/s.
  - 8.3 / 16 fs at 72 GS/s.
  - 5.9 / 12 fs at 100 GS/s.
  - Simulation matches −20·log(2π·f·σ) to 0.07 dB.
- **Core clock jitter:** in T/H mode it has **no effect** up to 1 ps. In direct mode it is
  as harmful as source jitter.
- **L1 buffer bandwidth:** this is common-mode, so it is pure attenuation (the closed form
  matches to 0.2 dB). A 1 dB loss at 0.49 Fs needs BW ≥ 0.96 Fs (closed form, any N).
  Simulated values range 0.86–1.5 Fs because the quantisation noise of a 6-bit
  quantiser varies with signal level. Equalisation removes the requirement.
- **Buffer harmonics at −1 dBFS (1 dB loss):**
  - HD3 ≤ −47 / −48 / −54 dBc for 6 / 7 / 8 b.
  - HD2 is similar (≤ −44 / −48 / −54 dBc).
  - SFDR, not SNDR, will usually set the final linearity spec.

### 4.4 Metastability (`metastability.png`, §B.3 of RESULTS.md)

- The closed form P_meta = 2·(V_min/LSB)·(1 − 2⁻ᴺ) matches simulation from 1 down to 10⁻³.
- What an unresolved decision costs depends on the logic:
  - **Random resolution:** ≤ ~1 LSB, so no large errors.
  - **Lost remaining bits ("stall"):** errors up to 128 LSB, at a rate of ≈ P_meta/4.

| Per-conversion P_meta | 22FDSOI 8b core max | 12FinFET 8b core max | Metastable events/s at 100 GS/s |
|---|---|---|---|
| 1e-2 | 663 MS/s | 901 MS/s | 1e9 |
| 1e-6 | 494 MS/s | 676 MS/s | 1e5 |
| 1e-9 | 415 MS/s | 570 MS/s | 100 |
| 1e-12 | 357 MS/s | 492 MS/s | 0.1 |

## 5. Realistic combined scenario (`error_budget_realistic.png`)

The assumed values are listed in RESULTS.md §B.5. All are parameters.

| Fs | N | ENOB @ 0.1 Fs | ENOB @ 0.49 Fs | Dominant terms at Nyquist |
|---|---|---|---|---|
| 56 | 6 / 7 / 8 | 5.17 / 6.04 / 6.63 | 4.87 / 5.52 / 5.95 | 6b: comparator noise, quantisation. 7–8b: jitter, skew |
| 72 | 6 / 7 / 8 | 5.17 / 6.02 / 6.61 | 4.81 / 5.39 / 5.74 | jitter, L1 skew |
| 100 | 6 / 7 / 8 | 5.15 / 5.99 / 6.53 | 4.66 / 5.20 / 5.25 | jitter (36 dB), L1 skew (37 dB) |

- At 6 b, the assumed comparator noise (0.3 LSB) and offset (0.25 LSB) cost ~0.8 ENOB
  even at low frequency. Keep both ≤ 0.15 LSB.
- At low frequency, 8 b is limited by HD3 at −45 dBc. A −54 dBc buffer would recover
  ≈ 0.24 ENOB (6.55 → 6.79, closed form).

## 6. Model scope and limitations

- **Process numbers** are placeholders. Insert PDK and silicon data in `process.py`.
- **Buffer nonlinearity** uses a Wiener model (linear poles first, then a memoryless
  polynomial). It is exact for wideband buffers.
- **Not yet modelled:**
  - Reference / supply ripple, T/H droop, charge injection, kick-back.
  - Inter-symbol memory in the buffers.
  - Mismatch of nonlinearity between L2 phases.
  - Coloured / deterministic jitter.
- **Metastability** is modelled with a per-bit synchronous window. An async SAR shares
  one window across bits; it is not yet modelled explicitly.
- **Power and area** are not modelled yet (Phase C).

## 7. Next step — Phase C (optimisation)

- Use the validated closed-form budget as the objective. It agrees with simulation
  within 0.4 dB in the realistic case.
- Search over N1, N2, fs_core, Cs, unit cap, DAC/comparator time allocation and
  redundancy for each (Fs, N).
- Add simple power/area models: buffer drive ∝ Fs·Cs, comparator/logic energy per
  conversion, clock-tree power.
- Rank by Walden/Schreier figure of merit, with jitter/skew/BW-mismatch as explicit
  spec outputs.

---

## 8. Device- and block-level characterisation (flow demo on SKY130)

Full results: `results/circuits/sky130/REPORT.md`. Code: `src/ti_adc/circuits/`.

### What this flow does

- **Scripted netlists.** It generates netlists for the building blocks: sampling switch
  (NMOS / CMOS / ideal bootstrap), FO4 logic, CDAC driver, source-follower buffer and
  StrongARM comparator. It does **not** assemble the SAR core or the full ADC.
- **Simulation.** It runs them in ngspice across 11 PVT cases, plus Monte-Carlo
  mismatch, and extracts the parameters the system model uses.
- **PDK adapter.** All process-specific details live in one adapter (`pdk.py`):
  device names, fin/width quantisation, back gate, corner and mismatch library
  sections.

### Why SKY130 and not your 22FDSOI / 12FinFET PDK

Those PDKs are under NDA and are not available in this environment. SKY130 is an
open PDK with real foundry corner and mismatch models, so it shows the flow on
genuine statistics.

- For your PDKs, `gf22fdx_template` and `finfet12_template` are ready.
- Netlists already emitted with placeholders are in `results/circuits/netlists_*`.
- Fill in the device and library names, then run
  `scripts/circuit_characterization.py` where the PDK lives.

### Validation of the flow

| Check | Expected | Extracted |
|---|---|---|
| MIM cap mismatch coefficient | 2.8 %·µm (written in the model file) | 2.88 %·µm |
| MOM unit-cell σ | 0.41 % (model file) | 0.36 % (100 samples) |
| Comparator offset vs device A_VT | √2·A_VT/√(WL) = 11.4 mV | 10.2 mV (block MC) |

### Key SKY130 numbers and what they imply for the model

| Quantity | Value (TT) | PVT spread / note |
|---|---|---|
| A_VT nmos / pmos | 6.3 / 9.4 mV·µm | — |
| γ (nmos, Lmin) | 1.6 | 1/f corner 250 MHz |
| MOM unit cap | 4.64 fF, σ 0.36 % | process ±30 %. **6× better matched than the 8-bit need (2.3 %)**, so CDAC size is set by the cell size, not by matching |
| Bootstrap switch, W = 10 µm, 100 fF | τ = 6.7 ps, HD3 −81 dBc at 1 GHz | 3.8–13 ps. Plain NMOS: HD3 −44 dBc |
| Charge injection, 10 µm, 100 fF | −30 … −100 mV, signal dependent | needs bottom-plate sampling or a dummy switch |
| FO4 | 56 ps | 34–97 ps |
| CDAC driver, 4 µm into 100 fF | τ = 39 ps, 369 fJ | 26–57 ps |
| StrongARM | τ = 29 ps, 48 fJ/decision, offset σ 10.2 mV | τ 15–47 ps; worst at SS / cold / low VDD |
| SF buffer, 1.1 mA | BW 6.9 GHz, HD3 −66 dBc | headroom-limited: more current lowers V(out) and HD rises |

- **SAR speed with these numbers:** 160 / 194 / 239 MS/s for 8 / 7 / 6 bit. That is a
  ~5–6× slower core than the placeholder 22FDSOI preset, as expected for 130 nm.
- **Comparator offset before calibration:** 2.6 LSB at 8 bit, so calibration must cut
  it ~17× to meet the 0.15 LSB budget.

### Not covered by ngspice

- **Comparator noise** needs transient-noise or periodic-noise analysis (Spectre
  trnoise / pnoise).
- **A real bootstrap circuit, reference buffer and clock-distribution blocks** are the
  next blocks to script.

---

## 9. Comparator block at 1 GHz: schematic → layout → post-layout (SKY130)

Full results: `results/comparator_1ghz/REPORT.md` (GDS, layout images, waveforms, MC, PVT).

**Flow:**
1. Scripted StrongARM + output inverters.
2. 1 GHz testbenches: power, delay versus input, regeneration τ, systematic and Monte-Carlo
   offset, kickback, reset completeness, 12 PVT cases.
3. Python-generated SKY130 GDS.
4. DRC on a 28-rule subset.
5. KLayout extraction and LVS.
6. PEX: layout-exact junction areas plus estimated wire C.
7. Post-layout re-simulation of the same testbenches.

### Final design at TT, 27 °C, 1.8 V, 1 GHz

Final design: tail/input 8 µm, latch 4 µm, reset 4 µm, layout v3, 33 × 11 µm.

| | schematic | post-layout |
|---|---|---|
| power / energy | 243 µW / 243 fJ | 383 µW / 383 fJ |
| delay @ 10 mV / 1 mV / 0.1 mV | 129 / 162 / 200 ps | 248 / 307 / 369 ps |
| regeneration τ | 16.6 ps | 26.4 ps |
| offset σ (60 MC) / systematic | 6.1 mV / 0.0 mV | 6.6 mV / −0.12 mV |
| kickback (200 Ω source) | 79 mV | 62 mV |
| PVT pass (12 cases, ≥1 mV within 500 ps) | 11/12 | 10/12 (fails SS / 1.62 V at −40 °C and 125 °C) |

### What layout and post-layout simulation found

1. **Asymmetric routing → 3.4 mV systematic offset.** The single-row layout (v1) produced it;
   the mirror-symmetric layout with split differential tracks and a centre crossover (v2)
   cut it to ≈0.1–0.2 mV.
2. **Parasitics roughly double delay and power.** At the base sizing, delay goes from 176 to
   about 380–400 ps at 1 mV. About ¼ of this is junction capacitance, which the schematic
   leaves at zero by default; the rest is wiring.
   - Putting switching nets on the tracks nearest the devices (v3) cut outp's wire C from
     5.4 to 3.8 fF.
   - A stronger sizing then restored enough margin for 1 GHz.
3. **Post-layout hysteresis at SF.** There was 1–2 mV of decision memory: x and y were still
   0.49 mV apart at the next evaluation edge, because the reset devices were undersized for
   the extracted capacitance. Doubling them to 4 µm (+19 % power) removed it (0.06 mV).
4. **1 GHz is marginal in SKY130.** At SS and 1.62 V the decision takes more than the 500 ps
   evaluation phase. Closing that needs a faster process (the 22FDSOI/12FinFET target) or a
   compact layout with shared diffusions.
5. **Kickback is large: 60–80 mV on a 200 Ω source.** The sampling network in front of the
   comparator must absorb it, or a pre-amplifier is needed.

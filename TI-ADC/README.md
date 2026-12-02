# TI-ADC

Analytical + behavioural model for evaluating and optimising **ultra-high-speed
time-interleaved (TI) SAR ADCs** (e.g. Fs = 56 / 72 / 100 GS/s, 6-8 bit) built from
SAR cores running at ~0.5-1 GS/s in 22 nm FD-SOI / 12 nm FinFET.

```
Vin ─► L1 input buffer ─┬─► L2 sub-sampler #1 (Fs/N1) ─► N2 SAR cores
                        ├─► L2 sub-sampler #2         ─► N2 SAR cores
                        └─► … ×N1                       M = N1·N2 cores @ Fs/M
```

Everything is a parameter (`src/ti_adc/config.py`): Fs, bits, N1, N2, CDAC
weights (redundancy), process timing numbers, buffers, clock tree, and every
non-ideality.  All non-idealities default to **off**, so a fresh config is an ideal ADC.

**Main report (executive summary, recommendation, key difficulties): [`REPORT.md`](REPORT.md)**

## Status

| Phase | Content | Status |
|---|---|---|
| A | Ideal core + ideal TI-ADC sanity check | **done** - `results/phase_a/REPORT.md` |
| B | Inject one non-ideality at a time, sweep, compare with closed form | **done** - `results/phase_b/RESULTS.md` |
| C | Error budget + design-space optimisation (N1, N2, fs_core, Cs, ...) | later |

## Layout

| File | Purpose |
|---|---|
| `config.py` | dataclasses for every parameter; YAML load (`configs/*.yaml`) |
| `process.py` | 22FDSOI / 12FinFET presets (**illustrative placeholders** - replace with PDK data) |
| `sar.py` | bit-by-bit SAR core (CDAC, comparator, settling, metastability hooks) + timing budget |
| `ti.py` | two-level TI-ADC: channel mapping, skew/jitter, buffer BW/gain/offset/nonlinearity |
| `architecture.py` | enumerate feasible (N1, N2, fs_core) splits and pick one |
| `metrics.py` | coherent FFT: SNDR, ENOB, SNR, SFDR, THD, interleaving spurs |
| `analytic.py` | closed-form SNR for quantisation, jitter, skew, offset/gain/BW mismatch, kT/C |
| `reference.py` | textbook ideal quantiser (golden reference) |
| `experiments.py` | reusable core / TI sine tests |
| `sweeps.py` | Phase B experiment definitions (inject one non-ideality, closed-form prediction) |

## Run

```bash
cd TI-ADC
pip install -e .[test]
python scripts/phase_a_ideal.py                       # 22FDSOI -> results/phase_a/
python scripts/phase_a_ideal.py --process 12FinFET --out results/phase_a_12FinFET
python scripts/phase_b_nonideal.py                    # ~25 s on 4 cores -> results/phase_b/
python scripts/phase_b_nonideal.py --process 12FinFET --out results/phase_b_12FinFET
python -m pytest -q
```

Sampling mode: `TiAdcParams.sampling_mode = "track_and_hold"` (default, N1 front-end phases)
or `"direct"` (every core samples the input).

## Quick use

```python
from ti_adc import process, architecture
from ti_adc.experiments import ti_sine

proc = process.get("22FDSOI")
arch = architecture.pick(architecture.candidates(72e9, 7, proc), "random", seed=1)
p = architecture.build_params(arch, proc)
p.clock.skew_l2_sigma = 200e-15           # inject a non-ideality
print(ti_sine(p, 0.45 * p.fs).metrics)
```

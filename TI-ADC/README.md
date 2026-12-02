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
| D | Device + block characterisation (netlist generation, ngspice, PVT, Monte Carlo) -> model inputs | **done (sky130 demo)** - `results/circuits/sky130/REPORT.md` |
| C | Error budget + design-space optimisation (N1, N2, fs_core, Cs, ...) | next, fed by D |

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

## Circuit-level characterisation (`src/ti_adc/circuits/`)

Scripted topologies + testbenches for the building blocks (the ADC core / full
TI-ADC is intentionally **not** assembled):

| Level | What is generated and simulated | Feeds |
|---|---|---|
| Device | gm/Id charts (ft, Id/W, gm/gds), noise (gamma, 1/f corner), local mismatch MC (A_VT, A_beta), unit-cap MC for MIM and MOM (A_C), cap R/C corners, device PVT | sizing, `a_cap`, offsets |
| Sampling switch | NMOS / CMOS / ideal-bootstrap: Ron(Vin), BW, track-mode HD2/HD3, charge-injection hold error, PVT | `tau_track`, front-end linearity |
| Logic | FO4 inverter delay, PVT | `t_logic`, `t_reset` |
| CDAC driver | inverter size sweep: delay, settling to 6/7/8 b, tau, energy, PVT | `tau_dac` |
| Buffer | source follower: gain, BW, HD2/HD3, noise, power, PVT | L1/L2 buffer specs |
| Comparator | StrongARM: delay vs dV -> regeneration tau, energy, offset MC, PVT | `tau_comp`, `t_comp0`, offset |

`pdk.py` is the only process-specific file. `sky130` (SkyWater 130 nm, open,
real corner + mismatch models) is wired up and validated; `gf22fdx_template` and
`finfet12_template` are skeletons with `<PLACEHOLDER>` device names: fill them
from your PDK and run where the PDK lives.

```bash
apt-get install ngspice
pip download sky130==1.0.0 --no-deps -d /tmp/whl
python scripts/fetch_sky130_models.py /tmp/whl/sky130-1.0.0-py3-none-any.whl ~/pdk/sky130
export SKY130_LIB=~/pdk/sky130/sky130_fd_pr/models/sky130.lib.spice
python scripts/circuit_characterization.py            # ~15 min on 4 cores, all PVT
python scripts/circuit_characterization.py --emit-only --pdk 22FDSOI-template \
       --out results/circuits/netlists_22FDSOI-template   # netlists only
```

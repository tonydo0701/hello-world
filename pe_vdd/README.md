# One systolic PE: INT4 vs INT8, and supply scaling (ASAP7)

A single weight-stationary PE (`rtl/pe.v`). It has the same datapath as one cell of `systolic3/rtl/sa_ws.v`:
- `p_out <= p_in + a * w`, signed;
- the operands and the incoming partial sum are registered, so the timed path is the real array path.

The bit widths are:

| Variant | Operands | Partial sum |
|---|---|---|
| INT4 | 4 bit | 12 bit |
| INT8 | 8 bit | 20 bit |

Each variant is built once with ORFS at 1 GHz (TT corner, 0.70 V, 16 × 16 µm die).

## Measured (TT, 0.70 V, 1 GHz)

Power uses gate-level activity on random data. The gate-level run checked 1,875 MACs with 0 errors for each width.

| | INT4 | INT8 | INT8 / INT4 |
|---|---|---|---|
| Std-cell area | 31.1 µm² | 74.9 µm² | 2.4× |
| Flip-flops | 38 | 66 | 1.7× |
| Setup slack @ 1 GHz / Fmax | +470.7 ps / 1.89 GHz | +259.4 ps / 1.35 GHz | — |
| Combinational (multiply-add) power | 52.2 µW | 148.9 µW | **2.85×** |
| Sequential power | 82.9 µW | 147.4 µW | 1.8× |
| Clock power | 40.1 µW | 49.5 µW | 1.2× |
| Leakage | 0.034 µW | 0.070 µW | 2.0× |
| **Energy per MAC** | **0.175 pJ** | **0.346 pJ** | **1.98×** |
| TOPS/W (2 ops per MAC) | 11.4 | 5.8 | |

"INT4 is 3–4× cheaper" is true for the multiply-add logic (2.85×), but not for a whole PE (about 2×). Registers and clock make up 70% of the INT4 PE's power, and they shrink less than the arithmetic does.

## Supply scaling (model, not simulation)

Only TT/SS/FF libraries exist, at 0.70/0.63/0.77 V, and each also changes the process corner and temperature. So the supply sweep is a first-order projection from the TT point (`scripts/vdd_model.py`):

- P_dyn ∝ V² · f
- P_leak ∝ V
- f ∝ V

Clock is scaled from 1 GHz at 0.70 V. Scaling from each PE's own Fmax gives the same energy per MAC.

| VDD | f | INT4 E/MAC | INT4 TOPS/W | INT8 E/MAC | INT8 TOPS/W | E / E(0.70 V) |
|---|---|---|---|---|---|---|
| 0.80 V | 1.14 GHz | 0.229 pJ | 8.7 | 0.452 pJ | 4.4 | 1.31 |
| 0.70 V | 1.00 GHz | 0.175 pJ | 11.4 | 0.346 pJ | 5.8 | 1.00 |
| 0.60 V | 0.86 GHz | 0.129 pJ | 15.5 | 0.254 pJ | 7.9 | 0.73 |
| 0.50 V | 0.71 GHz | 0.089 pJ | 22.4 | 0.176 pJ | 11.3 | 0.51 |
| 0.40 V | 0.57 GHz | 0.057 pJ | 35.0 | 0.113 pJ | 17.7 | 0.33 |

Why energy per MAC tracks V² so exactly in this model:
- With f ∝ V, the leakage energy per operation, P_leak / f, is constant.
- Leakage is only 0.02% of power at 0.70 V, so it hardly moves the result.
- The INT8/INT4 ratio stays at 1.97× at every supply.

Caveats: the model is optimistic below about 0.5 V.
- ASAP7 RVT approaches its threshold voltage there, so frequency falls faster than linearly.
- Subthreshold leakage depends exponentially on V, not linearly.

The next check against these numbers would be a transistor-level (SPICE) sweep.

## Reproduce

```bash
source ~/eda/env.sh
make -C $FLOW_HOME DESIGN_CONFIG=$PWD/orfs/pe8.mk     # and pe4.mk
python3 scripts/vdd_model.py
```

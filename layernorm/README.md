# Integer LayerNorm unit (ASAP7, 1 GHz)

A streaming LayerNorm unit for the GateFormer-T encoder. It is **bit-exact** with the integer
golden model in `gateformer/int_ops.py` (`i_layernorm` followed by `requant`), and was taken
through synthesis, place-and-route and sign-off on the **ASAP7 7 nm predictive PDK** with
OpenROAD-flow-scripts at a **1 GHz** clock.

| File | What it is |
|---|---|
| `rtl/layernorm.v` | The unit (Verilog-2005, parameterised `D`, `LANES`, `B_W`) |
| `tb/tb_layernorm.sv` | Self-checking testbench: random input gaps and output back-pressure, RTL or gate-level (`-DGLS`), optional VCD for power |
| `scripts/gen_vectors.py` | Golden vectors from `gateformer/int_ops.py`, including edge cases and forced saturation |
| `orfs/config.mk`, `orfs/constraint.sdc` | OpenROAD-flow-scripts design config: ASAP7, typical corner, 1000 ps clock |
| `orfs/signoff.tcl` | Multi-corner timing and power on the routed layout |
| `scripts/gls_cells.sh` | Makes the ASAP7 flip-flop models usable in Icarus (see below) |
| `Makefile` | `make lint`, `make sim`, `make stress`; after the flow: `make gls`, `make signoff` |
| `layout.png` | Routed layout |

## What it computes

For each row of `D = 192` signed 8-bit values `x`, with per-element `gamma` (int8) and `beta` (int24),
and requantisation constants `M` (15 bit) and `SH`:

```text
S   = Σ x,   Q = Σ x²                       one pass while the row is loaded
var = D·Q − S²                              = Σ(D·x − S)² / D, exactly (no division needed)
den = max(isqrt(var), 1)                    bit-serial square root, 15 cycles
r   = ⌊2³⁰ / den⌋                            bit-serial reciprocal, 31 cycles
y   = (D·x − S) · r >>> 23                  normalised value, scale 2⁻⁷
t   = y · gamma + beta
out = clip₈((t · M + 2^(SH−1)) >>> SH)
```

The identity `Σc²/D = D·Q − S²` (with `c = D·x − S`) means the unit never re-reads the row to
compute the variance: the sums are accumulated while the row streams in, and the row is read
only once more, to produce the outputs.

## Micro-architecture

```text
            ┌──────────── row buffer 0 ────────────┐
in (4×int8) ┤                                       ├─► P1: c = 192·x − S ─► P2: y = c·r >>> 23
  + Σx, Σx² └──────────── row buffer 1 ────────────┘      ─► P3: t = y·γ + β ─► P4: t·M
                 │                                          ─► P5: + round ─► P6: >>> SH, clip ─► out (4×int8)
                 └─► var = D·Q − S² (2 cyc) ─► isqrt (15 cyc) ─► 2³⁰/den (31 cyc) ─► r
```

| Feature | Choice |
|---|---|
| Data path | 4 lanes (4 int8 values per cycle), 48 beats per 192-element row |
| Row buffers | 2 (ping-pong): the next row loads while the current row is processed |
| Square root, reciprocal | Bit-serial (one bit per cycle): tiny, and off the critical path |
| Output pipeline | 6 stages, at most one multiply per stage, so each stage fits in 1 ns |
| Interfaces | valid/ready streams; `out_last` marks the end of each row; gamma/beta written through a config port |
| Storage | Flip-flops (row buffers 2 × 1536 bits, gamma 1536 bits, beta 4608 bits). A production version would put gamma/beta in SRAM |

**Throughput:** 97 cycles per row at full rate (load and output overlap; the statistics step of
49 cycles plus 48 output beats sets the rate), i.e. **~2 values per cycle**. GateFormer-T needs about
18,000 LayerNorm rows × 192 values per frame. At 1 GHz the unit processes ~10,300 rows/ms, so one frame
takes ~1.75 ms, enough for ~570 frames/s. One unit is sufficient.

## Verification

| Test | Result |
|---|---|
| RTL vs golden model, full rate, 120 rows incl. edge cases (constant rows, ±full scale, single spike, tiny variance) | 0 mismatches in 5,760 beats |
| Same with random input gaps and output back-pressure | 0 mismatches |
| 4 more random vector sets (200 rows each) with back-pressure | 0 mismatches in 38,400 beats |
| Forced saturation (41 clipped outputs) | 0 mismatches |
| Two simulators: Verilator 5.020 and Icarus Verilog 12 | Both pass |
| **Routed netlist** (`6_final.v`, ASAP7 cell models, Icarus): full rate, back-pressure, saturation | 0 mismatches in each |

Bugs found and fixed during bring-up, all caught by the tests:
1. The divider latched `den` one cycle late (found in review).
2. `c·r` evaluated at 32 bits by Verilog width rules; widened to 49 bits (found in review).
3. `x²` evaluated as unsigned, turning −1 into 255 (found in review).
4. Testbench: the driver started streaming during configuration and repeated a beat.
5. `always @*` lane-sum block never ran at time 0 under Icarus (X on the first row); Verilator
   hid it by initialising to zero. Rewritten as continuous assignments.
6. First layout missed 1 GHz by 135 ps (see below); three paths re-pipelined.
7. Gate-level sim produced no output: the ASAP7 flip-flop models clock through `delayed_CLK` /
   `delayed_D`, which only a simulator that runs `$setuphold` drives. Icarus does not, so the
   flops never changed. `scripts/gls_cells.sh` makes a copy with `delayed_X` tied to `X`.

## ASAP7 results at 1 GHz

Flow: Yosys 0.71 + OpenROAD 26Q3 (OpenROAD-flow-scripts tag 26Q3), ASAP7 RVT cells,
implemented at the typical corner (TT, 0.70 V, 25 °C), 1000 ps clock, 200 ps input/output delay.
Sign-off with OpenSTA on the routed design with extracted parasitics (SPEF) and propagated clocks.

![layout](layout.png)

| Physical | |
|---|---|
| Core | 22,245 µm² (~149 × 149 µm), 46% utilisation |
| Standard-cell area | 10,276 µm² |
| Cells (excl. fill/tap) | 78,049: 10,520 flip-flops, 49,097 logic, 13,911 inverters, 3,404 repair buffers, 1,117 clock buffers/inverters |
| Flip-flops | 38% of cell area: row buffers 3,072 bits, gamma 1,536, beta 4,608, pipeline/control ~1,300 |
| Routing | 0 DRC violations; IR drop 3.2% |

| Timing, post-route | Setup WNS | Setup TNS | Hold WNS | Fmax |
|---|---|---|---|---|
| **TT** 0.70 V, 25 °C | **+22.6 ps** | 0 | +64.9 ps | **1023 MHz** |
| FF 0.77 V, 0 °C | +268 ps | 0 | +45.5 ps | 1400 MHz |
| SS 0.63 V, 100 °C | −479 ps | −114 ns | +40.3 ps | 676 MHz |

Clock tree: ~205–230 ps insertion delay, 25 ps setup skew at TT.
Critical path at TT: `c1 → y2`, the 17 × 31-bit `c·r` multiply.

**1 GHz is met at the typical corner and hold is met at all corners. It is not met at SS:** every
multiply stage needs ~1.4 ns there. Options to close SS at 1 GHz: split each multiply over two
stages (+4 cycles latency, ~+1,000 flops), use LVT cells on the multiply stages, or run at 0.70 V
with 100 °C / SS sign-off at ~700 MHz.

| Power at 1 GHz | TT | SS | FF |
|---|---|---|---|
| **From gate-level simulation** (2,000 cycles at full rate) | **30.8 mW** | 24.3 mW | 40.1 mW |
| — flip-flops / clock tree / logic | 12.9 / 12.3 / 5.7 mW | | |
| — leakage | 0.012 mW | 0.16 mW | 0.008 mW |
| Vectorless (input activity 0.2) | 94 mW | 72 mW | 127 mW |

The vectorless number over-estimates by ~3× (it assumes high toggle rates in the multipliers);
the simulation-based number is the one to use. **Energy: ~3.0 nJ per 192-element row (15.6 pJ per value).**
One GateFormer-T frame (~18,000 rows) costs ~54 µJ, i.e. ~6.5 mW average at 120 frames/s if the
unit's clock is gated when idle.

Where the power goes, and how to reduce it: 82% is flip-flops plus clock, because the 10,520 flops
are clocked every cycle and none are clock-gated. Easy savings:
- Integrated clock gating on the row buffers and gamma/beta registers (they change rarely): expect ~50% less.
- gamma/beta (6,144 bits) in SRAM instead of flops: −40% of the flops.
- Replace the 4-wide `c·r` multiply with a shared one if 1 value/cycle is enough.

## Reproducing the layout

```bash
source /path/to/env.sh                     # OpenROAD, Yosys, FLOW_HOME = ORFS/flow
make -C $FLOW_HOME DESIGN_CONFIG=$PWD/orfs/config.mk     # ~65 min
make gls                                   # routed netlist vs golden vectors
make signoff                               # TT/SS/FF timing + power -> build/signoff_*.rpt
```

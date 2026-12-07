# Three systolic-array dataflows in ASAP7: WS, IS, OS

Signed INT8 × INT8 arrays, R × C processing elements (PEs), one multiply-accumulate (MAC) per PE per cycle, 1 GHz target.

| | Weight stationary (`rtl/sa_ws.v`) | Input stationary (`rtl/sa_is.v`) | Output stationary (`rtl/sa_os.v`) |
|---|---|---|---|
| Held in the PE | weight B[k][n] (2 banks × 8 bit) | input A[m][k] (2 banks × 8 bit) | output C[m][n] (32-bit accumulator + 32-bit drain register) |
| Moves right | rows of A | columns of B | A (with valid/last flags) |
| Moves down | partial sums (16 + log2 R bit) | partial sums | B; finished outputs drain down a shift chain |
| Tile | B tile R × C, any number of A rows | A tile, any number of B columns | any K ≥ 2R − 1 |
| Back-to-back tiles | next tile preloaded into the other bank | same | next tile accumulates while the last one drains |

WS and IS are generated from one template (`scripts/mk_stationary.py`), so their hardware is identical. They differ only in which matrix is held in the array, which changes the tile shapes and the buffer traffic (see "System view" below). Every path inside the arrays is register to register: inputs are registered, operands are skewed and outputs de-skewed inside the block. Latency is R + C cycles.

## Verification

Each testbench is self-checking against a golden model:
- `tb/tb_stat.sv` checks WS, and IS with `+define+IS`.
- `tb/tb_os.sv` checks OS.

Each run covers six back-to-back tiles, with tile 0 set to the −128/127 extremes. Plusargs:
- `+stress`: random input gaps and random tile lengths.
- `+kmin`: every OS tile at K = 2R − 1.
- `+seed=N`, `+vcd=file`.

| Test | WS | IS | OS |
|---|---|---|---|
| RTL 16×16, Verilator: full rate + 3 stress seeds (OS 30 seeds + `+kmin`) | PASS | PASS | PASS |
| Gate-level 16×16 (global-route netlist, Icarus) | PASS, 92.3% util | PASS, 92.3% | PASS, 89.1% |
| Gate-level 8×8 (routed netlist): full rate + stress | PASS, 96.0% / 70.5% | PASS, 96.0% / 70.5% | PASS, 94.3% / 71.6% |

Utilisation is measured from the first input to the last output over six tiles. It includes the one pipeline fill and drain, which is why 8×8 scores higher than 16×16.

## Physical design (ORFS 26Q3, ASAP7 RVT, TT corner)

Flow settings:
- Clock: 1000 ps, with 20% I/O delay on each side.
- Placement: 45% core utilisation, placement density 0.60.
- Timing and power: OpenSTA. Power uses the switching activity from the gate-level simulation (`read_vcd`).

**16×16 does not complete detailed routing in this 15 GB container.** Each array has about 180k nets, and the detailed router peaked above 14 GB. It was killed four times, including one run with 16 GB of swap added.

Results are therefore reported two ways:
- **8×8, fully routed:** 0 DRC and 0 antenna violations, SPEF extracted, real signoff.
- **16×16 after global routing:** placed and clock tree built, with parasitics estimated from the global routes using `orfs/grt_signoff.tcl`.

### 8×8: routed layout, signoff

| | WS | IS | OS |
|---|---|---|---|
| Std-cell area (synth / placed) | 4,348 / 4,519 µm² | same as WS | 8,317 / 8,657 µm² |
| Cells / flip-flops | 35.5k / 3,565 | same | 67.7k / 6,512 |
| Setup slack TT / SS / FF @ 1 GHz | +26.7 / −406.6 / +265.0 ps | same | +45.4 / −439.1 / +312.0 ps |
| Fmax TT / SS / FF | 1.03 / 0.71 / 1.36 GHz | same | 1.05 / 0.70 / 1.45 GHz |
| Hold slack (worst corner) | +19.9 ps (SS) | same | +22.6 ps (FF) |
| Power, TT, simulated activity | **17.3 mW** | 17.3 mW | **30.0 mW** |
| Power, TT, vectorless (20% input activity) | 81.6 mW | 81.6 mW | 31.4 mW |
| Energy per MAC (simulated activity) | **0.28 pJ** | 0.28 pJ | **0.50 pJ** |

### 16×16: global-route parasitics

| | WS | IS | OS |
|---|---|---|---|
| Std-cell area (synth) | 18,291 µm² | same | 33,170 µm² |
| Cells / flip-flops | 150k / 14,705 | same | 268k / 26,337 |
| Setup slack TT / SS / FF @ 1 GHz | −4.3 / −514 / +258.5 ps | same | −11.2 / −528 / +275.7 ps |
| Fmax TT / SS / FF | 0.996 / 0.66 / 1.35 GHz | same | 0.989 / 0.65 / 1.38 GHz |
| Power, TT, simulated activity | **75.2 mW** | 75.2 mW | **126.1 mW** |
| Energy per MAC | **0.32 pJ** | 0.32 pJ | **0.55 pJ** |

The two TT setup misses (WS −4.3 ps, OS −11.2 ps) are a few failing paths after global routing, of the kind that post-route repair usually fixes. At 8×8, after routing, both designs meet 1 GHz.

The slow corner runs at about 660–710 MHz. At 1 GHz, a design that has to meet SS timing would need a retimed multiplier, such as a booth/Wallace PE pipelined over two stages.

Energy per MAC = power / (R·C · 1 GHz · utilisation). The averaging window includes reset and the pipeline fill, so these figures are slightly pessimistic.

![8×8 layouts](layout.png)

## Reading the results

1. **The array cost of OS is about 1.9× in area and 1.75× in energy per MAC.**
   - A WS/IS PE holds 2 × 8-bit stationary registers plus a 20-bit partial sum.
   - An OS PE holds a 32-bit accumulator plus a 32-bit drain register, and its adder is 32 bits wide.
   - The flip-flop counts follow this: 14.7k vs 26.3k at 16×16.
2. **WS and IS are the same silicon.** The choice between them belongs to the scheduler, not the RTL. Area, timing and power are identical.
3. **Vectorless power is misleading for the stationary arrays.**
   - In WS/IS, 20% toggle on every input overstates switching by 4.7×, because the stationary banks barely toggle in practice.
   - In OS, almost every flip-flop toggles every cycle, so the vectorless guess happens to be close.
   - Always use simulated activity for these comparisons.
4. **System view:** `scripts/dataflow_model.py` runs the GateFormer-T GEMMs (4.02 GMAC per frame) on a 16×16 array.
   - All three dataflows reach about 99–100% utilisation (about 15.8 ms per frame).
   - On-chip buffer traffic is WS 2,087 MB, IS 2,124 MB, OS 560 MB per frame. In WS/IS, partial sums make a read-modify-write trip through the accumulator SRAM whenever K > R; in OS they never leave the array.
   - Array energy per frame is WS 1.28 mJ vs OS 2.22 mJ. OS saves 1.53 GB of buffer traffic.
   - So **OS wins overall whenever an SRAM access costs more than about 0.6 pJ/byte** (0.94 mJ / 1.53 GB). Typical 7 nm SRAM macros of tens of KB are near or above that, so for this workload the advantage of WS/IS inside the array is roughly cancelled or reversed by the buffer traffic.

## Reproduce

```bash
source ~/eda/env.sh                     # OpenROAD, Yosys, FLOW_HOME
make lint rtl                           # RTL regressions
make -C $FLOW_HOME DESIGN_CONFIG=$PWD/orfs/ws8.mk NUM_CORES=2   # likewise is8, os8 (ws/is/os for 16x16)
SIZE=8 make gls signoff                 # routed 8x8: GLS + TT/SS/FF signoff -> build/signoff8_*.rpt
make sta16                              # 16x16 on global-routed layouts -> build/sta16_*.rpt
python3 scripts/dataflow_model.py       # cycles and traffic on GateFormer-T
```

Run the ORFS flows one at a time. Two detailed routers in parallel exceed 15 GB even at 8×8 + 16×16.

# StrongARM comparator @ 1 GHz - schematic, layout, post-layout (SKY130)

Cell: StrongARM latch + 2 output inverters (`src/ti_adc/circuits/comparator1g.py`), 1.8 V, L = 0.15 um. Base sizing: tail/input 4 um, latch 2 um, reset 1 um, inverters 0.5/1 um. Final sizing: tail/input 8 um, latch 4 um, reset 4 um. Test: 1 GHz clock (50 %, 20 ps edges), Vcm = 1.0 V, 200 ohm source resistance per input, 5 fF on each output. ngspice + SKY130.

Note: the schematic netlist has zero source/drain junction area (SKY130 default AS/AD = 0), so schematic results are optimistic; post-layout adds layout-exact junctions + wiring C.

## 1. Results

| Metric (TT, 27 C, 1.8 V, 1 GHz) | schematic (base) | post-layout v1 (base) | post-layout v2 (base) | schematic (final) | post-layout v3 (final) |
|---|---|---|---|---|---|
| decisions correct in time (12-cycle pattern +-100..+-0.1 mV) | 12/12 | 8/12 | 9/12 | 12/12 | 11/12 |
| reset complete every cycle (q low, x/y > 95 % VDD) | yes | yes | yes | yes | yes |
| power @ 1 GHz | 110.5 uW | 212.3 uW | 207.2 uW | 243.1 uW | 383.2 uW |
| energy / decision | 111 fJ | 212 fJ | 207 fJ | 243 fJ | 383 fJ |
| delay clk->Q @ 10 mV (pattern) | 136 ps | 330 ps | 296 ps | 129 ps | 248 ps |
| delay clk->Q @ 1 mV effective | 176 ps | 398 ps | 379 ps | 162 ps | 307 ps |
| delay clk->Q @ 0.1 mV effective | 219 ps | 448 ps | 433 ps | 200 ps | 369 ps |
| regeneration tau | 18.4 ps | 21.3 ps | 23.0 ps | 16.6 ps | 26.4 ps |
| systematic offset (no mismatch) | 0.01 mV | 3.40 mV | -0.20 mV | -0.00 mV | -0.12 mV |
| offset MC sigma (60 inst.) | 11.92 mV | 10.06 mV | 10.59 mV | 6.07 mV | 6.58 mV |
| offset MC mean | 1.47 mV | 4.60 mV | -0.10 mV | -2.53 mV | 1.22 mV |
| kickback (peak at input, 200 ohm source) | 38.3 mV | 33.5 mV | 33.4 mV | 79.1 mV | 61.8 mV |

Systematic offset: coarse 0.2 mV staircase, then a 10 uV staircase around it. Delays are measured from the clock 50 % point to the first output (qp or qn) crossing VDD/2. 'effective' = input minus the systematic offset of that netlist.

## 2. Layout iterations

| | v1: single row, not symmetric, base sizing | v2: mirror-symmetric, base sizing | v3: symmetric + fast nets on low tracks, final sizing |
|---|---|---|---|
| size | 26.8 x 11.1 um = 298 um^2 | 29.1 x 9.6 um = 280 um^2 | 33.2 x 11.2 um = 370 um^2 |
| DRC (28-rule subset) | 0 violations | 0 violations | 0 violations |
| LVS (KLayout extraction vs schematic) | match | match | match |
| C to ground: outp | 5.48 fF | 5.38 fF | 5.07 fF |
| C to ground: outn | 5.85 fF | 5.29 fF | 4.98 fF |
| C to ground: x | 2.76 fF | 1.96 fF | 2.86 fF |
| C to ground: y | 2.95 fF | 1.96 fF | 2.86 fF |
| C to ground: qp | 2.48 fF | 1.88 fF | 1.92 fF |
| C to ground: qn | 2.62 fF | 1.88 fF | 1.92 fF |
| C to ground: clk | 2.73 fF | 2.99 fF | 5.51 fF |
| C to ground: tail | 2.44 fF | 2.44 fF | 5.57 fF |
| coupling outp-y / outn-x | 0.60 / 0.07 fF | 0.33 / 0.33 fF | 0.21 / 0.21 fF |
| coupling outn-qp / outp-qn | 0.86 / 0.39 fF | 0.39 / 0.39 fF | 0.27 / 0.27 fF |
| coupling outp-x / outn-y | 0.31 / 0.35 fF | 0.17 / 0.17 fF | 0.48 / 0.48 fF |
| coupling outp-outn | 1.38 fF | 1.31 fF | 1.57 fF |

Layer stack used: nwell, diff, tap, n/psdm, poly, npc, licon, li1, mcon, met1 (+ via, met2 for the v2 crossover). GDS: `cmp_v1.gds`, `cmp_v2.gds`, `cmp_v3.gds` (SKY130 GDS layer numbers).

## 3. PVT at 1 GHz, final sizing (12 cases)

| corner | T | VDD | sch: delay@1mV | sch: power | sch: ok | post v3: delay@1mV | post v3: power | post v3: ok |
|---|---|---|---|---|---|---|---|---|
| tt | 27 | 1.80 | 165 ps | 231 uW | yes | 312 ps | 362 uW | yes |
| ff | 27 | 1.80 | 117 ps | 218 uW | yes | 218 ps | 351 uW | yes |
| ss | 27 | 1.80 | 246 ps | 244 uW | yes | 480 ps | 365 uW | yes |
| fs | 27 | 1.80 | 173 ps | 224 uW | yes | 378 ps | 352 uW | yes |
| sf | 27 | 1.80 | 176 ps | 239 uW | yes | 307 ps | 372 uW | yes |
| tt | -40 | 1.80 | 179 ps | 218 uW | yes | 335 ps | 343 uW | yes |
| tt | 125 | 1.80 | 157 ps | 251 uW | yes | 303 ps | 391 uW | yes |
| tt | 27 | 1.62 | 213 ps | 183 uW | yes | 387 ps | 288 uW | yes |
| tt | 27 | 1.98 | 143 ps | 285 uW | yes | 279 ps | 445 uW | yes |
| ss | 125 | 1.62 | 263 ps | 209 uW | yes | - | 308 uW | **FAIL** |
| ss | -40 | 1.62 | - | 179 uW | **FAIL** | - | 247 uW | **FAIL** |
| ff | -40 | 1.98 | 101 ps | 254 uW | yes | 190 ps | 409 uW | yes |

'ok' = every decision of the +-1 / +-3 / +-10 mV pattern made correctly within the 500 ps evaluation phase (sub-mV inputs are far below the ~10 mV random offset and are covered by the systematic-offset measurement instead).

## 4. Method limits

- DRC is a subset of the SKY130 rules (widths, spacings, enclosures; no density, antenna, latch-up or off-grid rules); the official Magic/KLayout decks were not available here.
- PEX: device junction areas/perimeters (AS/AD/PS/PD) are exact from the layout; wire capacitance uses area/fringe/overlap/lateral coefficients (poly from the SKY130 model files, li1/met1/met2 approximate public values, `PEX_COEFF`); wire resistance is not extracted (C-only).
- Comparator noise is not simulated (needs transient/periodic noise; ngspice lacks device transient noise).

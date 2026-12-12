# Netlists

SPICE subcircuits for the main analog blocks. They are written in plain SPICE
(ngspice/HSPICE-compatible syntax).

* `models_placeholder.inc` holds **crude level-1 stand-in models** so that the files
  parse. Replace them with your foundry PDK models (e.g. `.lib <pdk> tt`) and
  map `nch_lvt`/`pch_lvt` to the PDK device names.
* Sizes follow the docs. These netlists have **not** been simulated against a
  real PDK. Treat them as the starting point for schematic entry.

| File | Contents |
|---|---|
| `tx_driver.sp` | SST slice (with ZCAL legs), pre-driver, 2:1 final mux |
| `rx_afe.sp` | Termination + AC coupling, CTLE, VGA (testbenches in `../sim/`) |
| `clocking.sp` | CML buffer, LC-VCO core, PI core |

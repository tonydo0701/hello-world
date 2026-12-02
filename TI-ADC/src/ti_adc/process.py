"""Technology presets.

The numbers are ILLUSTRATIVE PLACEHOLDERS chosen so that an 8-bit SAR core
lands around 0.8-1.2 GS/s, matching the 500 MS/s - 1 GS/s per-core figure
typical of 22 nm FD-SOI and 12 nm FinFET.  Replace with PDK / silicon data.
"""

from __future__ import annotations

from dataclasses import replace

from .config import ProcessParams

FDSOI_22 = ProcessParams(
    name="22FDSOI",
    t_logic=30e-12,
    t_comp0=28e-12,
    tau_comp=7e-12,
    v_comp_out=0.4,
    tau_dac=8e-12,
    tau_track=8e-12,
    t_reset=40e-12,
    cap_unit=1.0e-15,
    a_cap=0.01,
)

FINFET_12 = ProcessParams(
    name="12FinFET",
    t_logic=22e-12,
    t_comp0=22e-12,
    tau_comp=5e-12,
    v_comp_out=0.35,
    tau_dac=6e-12,
    tau_track=6e-12,
    t_reset=30e-12,
    cap_unit=0.5e-15,
    a_cap=0.012,
)

PRESETS = {p.name: p for p in (FDSOI_22, FINFET_12)}


def get(name: str) -> ProcessParams:
    """Return a *copy* of a named preset so callers can modify it freely."""
    return replace(PRESETS[name])

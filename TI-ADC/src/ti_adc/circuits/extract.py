"""Map device/block simulation results onto system-model parameters.

The system model (``ti_adc.config.ProcessParams`` + non-ideality sigmas) was
built on placeholder numbers; this module replaces them with simulated ones and
checks every block against the Phase B tolerance it has to meet.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..config import ProcessParams, SarCoreParams
from ..sar import sar_timing


@dataclass
class ExtractAssumptions:
    """Mapping choices that are design decisions, not simulation outputs."""

    logic_fo4_per_bit: float = 3.0     # SAR logic (DFF + gating) per bit cycle, in FO4
    v_comp_out_frac: float = 0.5       # latch output swing counted as 'decided' (x VDD)
    t_reset_fo4: float = 4.0           # end-of-conversion reset, in FO4


@dataclass
class Extracted:
    process: ProcessParams
    comp_offset_sigma: float
    buffer_hd2_dbc: float
    buffer_hd3_dbc: float
    switch_hd3_dbc: float
    notes: list = field(default_factory=list)


def to_process(name: str, vdd: float, fo4: float, comp_tau: float, comp_t0: float,
               driver_tau: float, driver_delay: float, ron_cs_tau: float, cap_unit: float,
               cap_sigma_unit: float, temp: float = 300.0,
               a: ExtractAssumptions = ExtractAssumptions()) -> ProcessParams:
    v_out = a.v_comp_out_frac * vdd
    # simulated delay t_d = t0 + tau*ln(1/dV)  ==  t_comp0 + tau*ln(v_out/dV)
    t_comp0 = comp_t0 - comp_tau * math.log(v_out)
    return ProcessParams(
        name=name,
        t_logic=a.logic_fo4_per_bit * fo4 + driver_delay,
        t_comp0=max(t_comp0, 0.0),
        tau_comp=comp_tau,
        v_comp_out=v_out,
        tau_dac=driver_tau,
        tau_track=ron_cs_tau,
        t_reset=a.t_reset_fo4 * fo4,
        cap_unit=cap_unit,
        a_cap=cap_sigma_unit,
        temperature=temp,
    )


def sar_speed(proc: ProcessParams, bits=(6, 7, 8)) -> dict:
    out = {}
    for nb in bits:
        t = sar_timing(SarCoreParams(n_bits=nb, fs_core=1e9), proc)
        out[nb] = {"fs_max": t.fs_max, "t_bit": t.t_bit, "t_conv": t.t_conv,
                   "t_dac": t.t_dac, "t_comp": t.t_comp, "t_track": t.t_track}
    return out


# Phase B 1-dB tolerances (f_in ~ Fs/2, any Fs unless noted) used for the pass/fail check
PHASE_B_1DB = {
    6: {"cap_sigma_unit": 0.049, "comp_offset_lsb": 0.15, "buffer_hd3_dbc": -47.2, "ktc_cs_min": 1.6e-15},
    7: {"cap_sigma_unit": 0.033, "comp_offset_lsb": 0.15, "buffer_hd3_dbc": -48.2, "ktc_cs_min": 6.0e-15},
    8: {"cap_sigma_unit": 0.023, "comp_offset_lsb": 0.15, "buffer_hd3_dbc": -54.2, "ktc_cs_min": 25e-15},
}


def check_against_budget(ex: Extracted, v_ref: float = 0.5, bits=(6, 7, 8)) -> list[dict]:
    rows = []
    for nb in bits:
        tol = PHASE_B_1DB[nb]
        lsb = 2 * v_ref / 2 ** nb
        cs = (2 ** nb) * ex.process.cap_unit
        os_lsb = ex.comp_offset_sigma / lsb
        rows += [
            {"bits": nb, "item": "unit-cap mismatch sigma", "value": ex.process.a_cap,
             "limit": tol["cap_sigma_unit"], "unit": "-", "ok": ex.process.a_cap <= tol["cap_sigma_unit"],
             "action": "unit cap can shrink" if ex.process.a_cap < tol["cap_sigma_unit"] / 3 else ""},
            {"bits": nb, "item": "Cs (2^N units) vs kT/C min", "value": cs, "limit": tol["ktc_cs_min"],
             "unit": "F", "ok": cs >= tol["ktc_cs_min"],
             "action": "oversized for kT/C" if cs > 4 * tol["ktc_cs_min"] else ""},
            {"bits": nb, "item": "comparator offset (pre-cal)", "value": os_lsb,
             "limit": tol["comp_offset_lsb"], "unit": "LSB", "ok": os_lsb <= tol["comp_offset_lsb"],
             "action": f"calibrate by {os_lsb / tol['comp_offset_lsb']:.0f}x" if
             os_lsb > tol["comp_offset_lsb"] else ""},
            {"bits": nb, "item": "buffer HD3", "value": ex.buffer_hd3_dbc, "limit": tol["buffer_hd3_dbc"],
             "unit": "dBc", "ok": ex.buffer_hd3_dbc <= tol["buffer_hd3_dbc"], "action": ""},
            {"bits": nb, "item": "sampling switch HD3", "value": ex.switch_hd3_dbc,
             "limit": tol["buffer_hd3_dbc"], "unit": "dBc", "ok": ex.switch_hd3_dbc <= tol["buffer_hd3_dbc"],
             "action": ""},
        ]
    return rows

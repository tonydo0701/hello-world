"""Behavioural, bit-by-bit SAR ADC core.

The conversion follows a charge-redistribution SAR:

* the input is sampled (optionally with kT/C noise),
* in cycle *i* the comparator sees ``v_s - v_dac + offset + noise``,
* the decision switches capacitor *i* by ``+/- w_i * Vref / C_tot``,
* the output is reconstructed with the *nominal* weights.

Using actual (mismatched) weights for the DAC and nominal weights for the
reconstruction is what produces DNL/INL from cap mismatch; non-binary weights
give redundancy.  All non-idealities are switched off by default.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .config import ProcessParams, SarCoreParams

K_BOLTZMANN = 1.380649e-23


@dataclass
class SarTiming:
    t_track: float
    t_dac: float
    t_comp: float
    t_logic: float
    t_bit: float
    n_cycles: int
    t_reset: float
    t_conv: float          # track + all bit cycles + reset
    t_period: float        # 1 / fs_core
    slack: float           # t_period - t_conv (>= 0 means feasible)
    fs_max: float          # 1 / t_conv

    @property
    def feasible(self) -> bool:
        return self.slack >= 0.0


def sar_timing(core: SarCoreParams, process: ProcessParams) -> SarTiming:
    """Synchronous SAR timing budget for one conversion."""
    n = core.n_bits
    settle_ln = math.log(2.0 ** n / core.dac_settle_lsb_frac)   # settle FS step to frac*LSB
    t_track = process.tau_track * settle_ln
    t_dac = process.tau_dac * settle_ln
    v_min = core.comp_budget_lsb_frac * core.lsb
    t_comp = process.t_comp0 + process.tau_comp * math.log(max(process.v_comp_out / v_min, 1.0))
    t_bit = t_dac + t_comp + process.t_logic
    n_cyc = len(core.cap_weights())
    t_conv = t_track + n_cyc * t_bit + process.t_reset
    t_period = 1.0 / core.fs_core
    return SarTiming(t_track, t_dac, t_comp, process.t_logic, t_bit, n_cyc,
                     process.t_reset, t_conv, t_period, t_period - t_conv, 1.0 / t_conv)


class SarCore:
    """One SAR core instance (mismatch is drawn at construction)."""

    def __init__(self, params: SarCoreParams, process: ProcessParams,
                 rng: np.random.Generator | None = None):
        self.p = params
        self.proc = process
        rng = rng if rng is not None else np.random.default_rng(0)
        ni = params.nonideal

        self.w_nom = np.asarray(params.cap_weights(), dtype=float)
        self.c_tot_nom = self.w_nom.sum() + params.term_cap

        sig = ni.cap_mismatch_sigma if ni.cap_mismatch_sigma is not None else 0.0
        if sig > 0:
            # each weight is w unit caps -> sigma of its value = sig*sqrt(w) units
            self.w_act = self.w_nom + sig * np.sqrt(self.w_nom) * rng.standard_normal(self.w_nom.size)
            term_act = params.term_cap + sig * math.sqrt(params.term_cap) * rng.standard_normal()
        else:
            self.w_act = self.w_nom.copy()
            term_act = params.term_cap
        self.c_tot_act = self.w_act.sum() + term_act

        self.comp_offset = ni.comp_offset_sigma * rng.standard_normal() if ni.comp_offset_sigma else 0.0
        self.timing = sar_timing(params, process)

    # ------------------------------------------------------------------
    @property
    def lsb(self) -> float:
        return self.p.lsb

    def ktc_rms(self) -> float:
        """Differential sampled kT/C noise (2kT/C) [V rms]."""
        cs = self.p.sampling_cap(self.proc)
        return math.sqrt(2.0 * K_BOLTZMANN * self.proc.temperature / cs)

    def convert(self, v_in: np.ndarray, rng: np.random.Generator | None = None) -> np.ndarray:
        """Convert sampled differential voltages; returns reconstructed volts."""
        return self.convert_codes(v_in, rng)[1]

    def convert_codes(self, v_in: np.ndarray, rng: np.random.Generator | None = None):
        """Return ``(d_units, v_out)`` where ``d_units`` = sum(+/-w_nom)."""
        rng = rng if rng is not None else np.random.default_rng(12345)
        p, ni, vref = self.p, self.p.nonideal, self.p.v_ref
        v_s = np.asarray(v_in, dtype=float).copy()

        if ni.enable_ktc:
            v_s += self.ktc_rms() * rng.standard_normal(v_s.shape)

        v_dac_tgt = np.zeros_like(v_s)        # ideal DAC voltage after settling
        v_dac = np.zeros_like(v_s)            # actual DAC voltage seen by comparator
        d_units = np.zeros_like(v_s)
        eps = math.exp(-self.timing.t_dac / self.proc.tau_dac) if ni.dac_settling_error else 0.0
        t_regen_avail = self.timing.t_comp - self.proc.t_comp0
        stalled = np.zeros(v_s.shape, dtype=bool)
        self.last_meta = np.zeros(v_s.shape, dtype=bool)   # metastable conversions (diagnostic)

        for w_n, w_a in zip(self.w_nom, self.w_act):
            v_cmp = v_s - v_dac + self.comp_offset
            if ni.comp_noise_rms:
                v_cmp = v_cmp + ni.comp_noise_rms * rng.standard_normal(v_s.shape)
            d = v_cmp >= 0          # tie -> 1 (matches floor-based reference)
            if ni.metastability:
                # regeneration time needed to reach v_comp_out
                with np.errstate(divide="ignore"):
                    t_need = self.proc.tau_comp * np.log(self.proc.v_comp_out / np.abs(v_cmp))
                meta = t_need > t_regen_avail
                if ni.metastability_mode == "stall":
                    stalled |= meta
                    d = np.where(stalled, False, d)
                elif meta.any():
                    d = np.where(meta, rng.random(v_s.shape) < 0.5, d)
                self.last_meta |= meta
            s = np.where(d, 1.0, -1.0)
            d_units += s * w_n
            v_dac_tgt = v_dac_tgt + s * w_a * vref / self.c_tot_act
            v_dac = v_dac_tgt - (v_dac_tgt - v_dac) * eps

        v_out = d_units * vref / self.c_tot_nom
        return d_units, v_out

    def output_codes(self, d_units: np.ndarray) -> np.ndarray:
        """Map signed unit sums to unsigned codes 0 .. sum(w) (binary: 0..2^N-1)."""
        return (d_units + self.w_nom.sum()) / 2.0

"""Phase B: one-non-ideality-at-a-time experiment definitions.

Each :class:`Experiment` knows how to inject its non-ideality of size ``x`` into
a :class:`TiAdcParams`, and (where one exists) the closed-form SNDR prediction.
All tests use a -1 dBFS sine near Nyquist; ENOB is referred to full scale:
``ENOB = (SNDR + 1 dB - 1.76) / 6.02``.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass
from typing import Callable, Optional, Sequence

import numpy as np

from . import analytic as an
from .config import TiAdcParams
from .experiments import ti_sine

BACKOFF_DB = 1.0               # test-tone level below full scale
F_IN_FRAC = 0.49               # f_in / Fs  (worst case for timing errors)
SAMPLES_PER_CORE = 256
L2_BW_REL = 1.0                # nominal L2 sub-sampler bandwidth / Fs


def amp(p: TiAdcParams) -> float:
    return p.core.v_ref * 10 ** (-BACKOFF_DB / 20)


def sqnr(p: TiAdcParams) -> float:
    return an.sqnr_ideal(p.core.n_bits) - BACKOFF_DB


def enob_fs(sndr_db: float) -> float:
    return (sndr_db + BACKOFF_DB - 1.76) / 6.02


def redundant_weights(n_bits: int) -> list[float]:
    """Binary CDAC plus one repeated weight 2^k (k = max(N-5, 1)): N+1 cycles."""
    w = [2.0 ** (n_bits - 1 - i) for i in range(n_bits)]
    k = max(n_bits - 5, 1)
    w.insert(n_bits - 1 - k, 2.0 ** k)
    return w


@dataclass
class Experiment:
    key: str
    group: str
    title: str
    unit: str                                   # display unit
    scale: float                                # x_display = x / scale
    values: Sequence[float]                     # physical units
    apply: Callable[[TiAdcParams, float], None]
    analytic: Optional[Callable[[TiAdcParams, float, float], float]] = None
    seeds: int = 1
    worse_when_larger: bool = True
    note: str = ""


def _lsb(p):
    return p.core.lsb


# ---------------------------------------------------------------- apply fns
def _ktc(p, x):
    p.core.nonideal.enable_ktc = True
    p.core.cs_total = x


def _ktc_an(p, x, f):
    return an.combine_db(sqnr(p), an.snr_white_noise(an.ktc_noise_rms(x, p.process.temperature), amp(p)))


def _capmm(p, x):
    p.core.nonideal.cap_mismatch_sigma = x


def _capmm_an(p, x, f):
    v = an.cap_mismatch_noise_rms(x, p.core.n_bits, _lsb(p))
    return an.combine_db(sqnr(p), an.snr_white_noise(v, amp(p)))


def _compn(p, x):
    p.core.nonideal.comp_noise_rms = x * _lsb(p)


def _compn_an(p, x, f):
    return an.combine_db(sqnr(p), an.snr_white_noise(x * _lsb(p), amp(p)))


def _compos(p, x):
    p.core.nonideal.comp_offset_sigma = x * _lsb(p)


def _compos_an(p, x, f):
    return an.combine_db(sqnr(p), an.snr_offset_mismatch(x * _lsb(p), amp(p), p.m))


def _settle(p, x):
    p.core.nonideal.dac_settling_error = True
    p.core.dac_settle_lsb_frac = 2 ** p.core.n_bits * math.exp(-x)


def _settle_red(p, x):
    p.core.weights = redundant_weights(p.core.n_bits)
    _settle(p, x)


def _gain(p, x):
    p.core_gain_sigma = x


def _gain_an(p, x, f):
    return an.combine_db(sqnr(p), an.snr_gain_mismatch(x, p.m))


def _skew_l1(p, x):
    p.clock.skew_l1_sigma = x


def _skew_l1_an(p, x, f):
    return an.combine_db(sqnr(p), an.snr_skew(f, x, p.n1))


def _skew_core_direct(p, x):
    p.sampling_mode = "direct"
    p.clock.skew_l2_sigma = x


def _skew_core_direct_an(p, x, f):
    return an.combine_db(sqnr(p), an.snr_skew(f, x, p.m))


def _skew_core_th(p, x):
    p.clock.skew_l2_sigma = x


def _ideal_an(p, x, f):
    return sqnr(p)


def _compensate(p, bw):
    """Undo the COMMON attenuation of a nominal pole at f_in (an equaliser would)."""
    p.buffer_l1.gain = math.sqrt(1 + (F_IN_FRAC * p.fs / bw) ** 2)


def _bw_l2(p, x):
    p.buffer_l2.bandwidth = L2_BW_REL * p.fs
    p.buffer_l2.bandwidth_mismatch_sigma = x
    _compensate(p, L2_BW_REL * p.fs)


def _bw_l2_an(p, x, f):
    return an.combine_db(sqnr(p), an.snr_bandwidth_mismatch(f, L2_BW_REL * p.fs, x, p.n1))


def _bw_core_direct(p, x):
    p.sampling_mode = "direct"
    p.core_bandwidth = p.fs
    p.core_bandwidth_sigma = x
    _compensate(p, p.fs)


def _bw_core_direct_an(p, x, f):
    return an.combine_db(sqnr(p), an.snr_bandwidth_mismatch(f, p.fs, x, p.m))


def _bw_core_th(p, x):
    p.core_bandwidth = 1 / (2 * math.pi * p.process.tau_track)
    p.core_bandwidth_sigma = x


def _jitter(p, x):
    p.clock.jitter_source_rms = x


def _jitter_an(p, x, f):
    return an.combine_db(sqnr(p), an.snr_jitter(f, x))


def _jit_l2_direct(p, x):
    p.sampling_mode = "direct"
    p.clock.jitter_l2_rms = x


def _jit_l2_th(p, x):
    p.clock.jitter_l2_rms = x


def _bw_l1(p, x):
    p.buffer_l1.bandwidth = x * p.fs


def _bw_l1_an(p, x, f):
    return sqnr(p) + an.buffer_attenuation_db(f, x * p.fs)


def _hd3(p, x):
    p.buffer_l1.hd3_coeff = -4 * 10 ** (x / 20) / amp(p) ** 2


def _hd2(p, x):
    p.buffer_l1.hd2_coeff = 2 * 10 ** (x / 20) / amp(p)


def _hd_an(p, x, f):
    return an.combine_db(sqnr(p), an.snr_harmonic(x))


def _geom(a, b, n):
    return list(np.geomspace(a, b, n))


EXPERIMENTS: list[Experiment] = [
    # ---------------- SAR core
    Experiment("ktc", "SAR core", "Sampling kT/C noise", "fF (Cs per side)", 1e-15,
               _geom(1e-15, 1e-12, 13), _ktc, _ktc_an, seeds=2, worse_when_larger=False),
    Experiment("capmm", "SAR core", "CDAC unit-cap mismatch", "% (sigma dC/C, 1 unit)", 1e-2,
               _geom(1e-3, 0.3, 13), _capmm, _capmm_an, seeds=4),
    Experiment("compn", "SAR core", "Comparator noise", "LSB rms", 1.0,
               _geom(0.03, 3, 13), _compn, _compn_an, seeds=2),
    Experiment("compos", "SAR core", "Comparator offset (= core offset mismatch)", "LSB (sigma)", 1.0,
               _geom(0.03, 5, 13), _compos, _compos_an, seeds=5),
    Experiment("settle", "SAR core", "CDAC settling, binary", "time constants per bit", 1.0,
               list(np.linspace(2, 9, 15)), _settle, None, worse_when_larger=False,
               note="no closed form; time budget scales with n_tau"),
    Experiment("settle_red", "SAR core", "CDAC settling, 1 redundant cycle", "time constants per bit", 1.0,
               list(np.linspace(2, 9, 15)), _settle_red, None, worse_when_larger=False),
    # ---------------- interleaving
    Experiment("gain", "Interleaving", "Core gain mismatch", "% (sigma)", 1e-2,
               _geom(1e-4, 0.1, 13), _gain, _gain_an, seeds=5),
    Experiment("skew_l1", "Interleaving", "Timing skew between L1 phases (T/H mode)", "fs (sigma)", 1e-15,
               _geom(3e-15, 3e-12, 13), _skew_l1, _skew_l1_an, seeds=5),
    Experiment("skew_core_direct", "Interleaving", "Timing skew between cores, DIRECT sampling", "fs (sigma)",
               1e-15, _geom(3e-15, 3e-12, 13), _skew_core_direct, _skew_core_direct_an, seeds=5),
    Experiment("skew_core_th", "Interleaving", "Timing skew between cores, T/H mode", "fs (sigma)", 1e-15,
               _geom(3e-15, 3e-12, 13), _skew_core_th, _ideal_an, seeds=2,
               note="cores sample a held value: no effect expected"),
    Experiment("bw_l2", "Interleaving", "L2 T/H bandwidth mismatch (BW = Fs)", "% (sigma)", 1e-2,
               _geom(1e-3, 0.3, 13), _bw_l2, _bw_l2_an, seeds=5),
    Experiment("bw_core_direct", "Interleaving", "Core sampling BW mismatch, DIRECT (BW = Fs)", "% (sigma)",
               1e-2, _geom(1e-3, 0.3, 13), _bw_core_direct, _bw_core_direct_an, seeds=5),
    Experiment("bw_core_th", "Interleaving", "Core acquisition BW mismatch, T/H mode", "% (sigma)", 1e-2,
               _geom(1e-3, 0.3, 13), _bw_core_th, None, seeds=3,
               note="acts as a tiny gain mismatch (settling residue)"),
    # ---------------- clock
    Experiment("jitter", "Clock", "Random jitter (source + L1)", "fs rms", 1e-15,
               _geom(2e-15, 1e-12, 14), _jitter, _jitter_an, seeds=2),
    Experiment("jit_l2_direct", "Clock", "L2/core clock jitter, DIRECT sampling", "fs rms", 1e-15,
               _geom(2e-15, 1e-12, 14), _jit_l2_direct, _jitter_an, seeds=2),
    Experiment("jit_l2_th", "Clock", "L2/core clock jitter, T/H mode", "fs rms", 1e-15,
               _geom(2e-15, 1e-12, 14), _jit_l2_th, _ideal_an, seeds=1,
               note="core clock does not set the sampling instant"),
    # ---------------- buffers
    Experiment("bw_l1", "Buffers", "L1 input-buffer bandwidth", "x Fs", 1.0,
               _geom(0.1, 10, 13), _bw_l1, _bw_l1_an, worse_when_larger=False,
               note="common to all channels: attenuation only"),
    Experiment("hd3", "Buffers", "Buffer HD3 (at -1 dBFS)", "dBc", 1.0,
               list(np.linspace(-80, -20, 13)), _hd3, _hd_an),
    Experiment("hd2", "Buffers", "Buffer HD2 (at -1 dBFS)", "dBc", 1.0,
               list(np.linspace(-80, -20, 13)), _hd2, _hd_an),
]

BY_KEY = {e.key: e for e in EXPERIMENTS}


def run_point(base: TiAdcParams, key: str, x: Optional[float], seed: int) -> float:
    """SNDR [dB] of one TI-ADC run with experiment ``key`` at size ``x`` (None = ideal)."""
    p = copy.deepcopy(base)
    p.seed = seed
    if x is not None:
        BY_KEY[key].apply(p, x)
    r = ti_sine(p.synced(), F_IN_FRAC * p.fs, SAMPLES_PER_CORE, -BACKOFF_DB, seed=seed + 1000)
    return r.metrics.sndr_db


def mean_sndr(sndrs: Sequence[float]) -> float:
    """Average noise power over Monte-Carlo seeds (ensemble SNDR)."""
    return -10 * math.log10(np.mean([10 ** (-s / 10) for s in sndrs]))


def crossing(xs: Sequence[float], loss: Sequence[float], thr: float, worse_when_larger: bool,
             log_x: bool = True) -> Optional[float]:
    """First x (scanning from the benign end) where ``loss`` reaches ``thr``."""
    pts = list(zip(xs, loss))
    pts.sort(key=lambda t: t[0], reverse=not worse_when_larger)
    for (x0, l0), (x1, l1) in zip(pts, pts[1:]):
        if l0 < thr <= l1:
            a = (thr - l0) / (l1 - l0)
            if log_x and x0 > 0 and x1 > 0:
                return float(math.exp(math.log(x0) + a * (math.log(x1) - math.log(x0))))
            return float(x0 + a * (x1 - x0))
    if pts and pts[0][1] >= thr:
        return pts[0][0]
    return None

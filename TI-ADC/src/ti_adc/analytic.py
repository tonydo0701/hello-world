"""Closed-form expressions used to cross-check the behavioural simulation.

All SNR values are in dB relative to a sine of amplitude ``a`` (default:
full scale).  Noise contributions combine as powers via :func:`combine_db`.
"""

from __future__ import annotations

import math

K_BOLTZMANN = 1.380649e-23


def _db(signal_power: float, noise_power: float) -> float:
    return math.inf if noise_power <= 0 else 10 * math.log10(signal_power / noise_power)


def sqnr_ideal(n_bits: int) -> float:
    """Ideal N-bit quantiser, full-scale sine: 6.02 N + 1.76 dB."""
    return 6.02 * n_bits + 1.76


def quantization_noise_power(lsb: float) -> float:
    return lsb ** 2 / 12


def snr_white_noise(v_rms: float, a: float) -> float:
    return _db(a ** 2 / 2, v_rms ** 2)


def ktc_noise_rms(c: float, temperature: float = 300.0, differential: bool = True) -> float:
    return math.sqrt((2 if differential else 1) * K_BOLTZMANN * temperature / c)


def snr_jitter(f_in: float, sigma_t: float) -> float:
    """Random aperture jitter: SNR = -20 log10(2 pi f sigma)."""
    return math.inf if sigma_t <= 0 else -20 * math.log10(2 * math.pi * f_in * sigma_t)


def _mismatch_factor(m: int) -> float:
    # sample variance of M i.i.d. draws around their own mean -> (M-1)/M
    return (m - 1) / m if m > 1 else 0.0


def snr_offset_mismatch(sigma_os: float, a: float, m: int) -> float:
    return _db(a ** 2 / 2, sigma_os ** 2 * _mismatch_factor(m))


def snr_gain_mismatch(sigma_g: float, m: int) -> float:
    return _db(1.0, sigma_g ** 2 * _mismatch_factor(m))


def snr_skew(f_in: float, sigma_skew: float, m: int) -> float:
    return _db(1.0, (2 * math.pi * f_in * sigma_skew) ** 2 * _mismatch_factor(m))


def snr_bandwidth_mismatch(f_in: float, bw: float, sigma_rel: float, m: int) -> float:
    """Single-pole bandwidth mismatch -> gain and phase mismatch (small-signal)."""
    r = f_in / bw
    d_mag = r ** 2 / (1 + r ** 2) * sigma_rel        # d|H|/|H| per unit dBW/BW
    d_phase = r / (1 + r ** 2) * sigma_rel           # d(angle H) per unit dBW/BW
    return _db(1.0, (d_mag ** 2 + d_phase ** 2) * _mismatch_factor(m))


def combine_db(*snrs_db: float) -> float:
    """Power-sum several SNR terms (all w.r.t. the same signal)."""
    tot = sum(10 ** (-s / 10) for s in snrs_db if math.isfinite(s))
    return math.inf if tot == 0 else -10 * math.log10(tot)


def enob(sndr_db: float) -> float:
    return (sndr_db - 1.76) / 6.02


# --------------------------------------------------------------------------
# Phase B additions
# --------------------------------------------------------------------------
def snr_required(sqnr_db: float, loss_db: float) -> float:
    """SNR an extra (independent) error may have for a total SNDR loss of ``loss_db``."""
    return sqnr_db - 10 * math.log10(10 ** (loss_db / 10) - 1)


def cap_mismatch_noise_rms(sigma_unit: float, n_bits: int, lsb: float) -> float:
    """Binary CDAC: code-averaged DAC error from unit-cap mismatch.

    Bit i has w_i = 2^(N-1-i) units with sigma sqrt(w_i)*sigma_u; one unit is
    Vref/C_tot = LSB/2, so var = sigma_u^2 (2^N - 1) (LSB/2)^2.
    """
    return sigma_unit * math.sqrt(2 ** n_bits - 1) * lsb / 2


def snr_harmonic(hd_dbc: float) -> float:
    return -hd_dbc


def buffer_attenuation_db(f_in: float, bw: float) -> float:
    return -10 * math.log10(1 + (f_in / bw) ** 2)


def metastability_probability(v_min: float, lsb: float, n_bits: int) -> float:
    """P(any comparator decision in a conversion has |Vin| < v_min).

    Residue at bit i is ~uniform over +/- Vref/2^i, so P_i = v_min 2^i / Vref;
    summing over N bits: P = 2 (v_min/LSB)(1 - 2^-N).
    """
    return min(1.0, 2 * (v_min / lsb) * (1 - 2.0 ** -n_bits))


def regen_time_for_probability(p_target: float, lsb: float, n_bits: int,
                               tau: float, v_out: float) -> float:
    """Regeneration time per decision so that P(metastable conversion) = p_target."""
    v_min = p_target * lsb / (2 * (1 - 2.0 ** -n_bits))
    return tau * math.log(v_out / v_min)


def jitter_limit_rms(f_in: float, snr_db: float) -> float:
    return 10 ** (-snr_db / 20) / (2 * math.pi * f_in)

"""Coherent-sampling FFT metrics: SNDR, ENOB, SNR, SFDR, THD, interleaving spurs."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


def coherent_bin(n_fft: int, target_bin: float) -> int:
    """Nearest bin J to ``target_bin`` with gcd(J, n_fft) == 1 (1 <= J < n_fft/2).

    gcd == 1 makes every sample hit a distinct phase of the sine, so quantisation
    error is spread over the spectrum, and it also keeps each sub-sequence
    (every M-th sample, M | n_fft) coherent.
    """
    half = n_fft // 2
    j0 = int(round(min(max(target_bin, 1), half - 1)))
    for d in range(half):
        for j in (j0 - d, j0 + d):
            if 1 <= j < half and math.gcd(j, n_fft) == 1:
                return j
    raise ValueError("no coherent bin found")


def coherent_frequency(fs: float, n_fft: int, f_target: float) -> tuple[float, int]:
    j = coherent_bin(n_fft, f_target / fs * n_fft)
    return j * fs / n_fft, j


def fold_bin(k: int, n_fft: int) -> int:
    k %= n_fft
    return n_fft - k if k > n_fft // 2 else k


@dataclass
class SpectrumMetrics:
    sndr_db: float
    snr_db: float
    sfdr_db: float
    thd_db: float
    enob: float
    signal_dbfs: float
    worst_spur_bin: int
    worst_spur_dbc: float
    interleave_spur_dbc: float      # largest spur on an interleaving location
    n_fft: int
    signal_bin: int


def power_spectrum(x: np.ndarray) -> np.ndarray:
    """One-sided power per bin, normalised so a sine of amplitude A gives A^2/2."""
    n = x.size
    X = np.fft.rfft(x) / n
    p = np.abs(X) ** 2
    p[1:] *= 2.0
    if n % 2 == 0:
        p[-1] /= 2.0
    return p


def analyze(x: np.ndarray, signal_bin: int, full_scale: float, m_interleave: int = 1,
            n_harmonics: int = 5) -> SpectrumMetrics:
    """Analyse a coherently sampled record.

    ``full_scale`` is the peak of a full-scale sine (v_ref).  DC (bin 0) is
    excluded from noise; everything else that is not the signal bin counts.
    """
    n = x.size
    p = power_spectrum(x)
    J = signal_bin
    ps = p[J]
    mask = np.ones_like(p, dtype=bool)
    mask[0] = False
    mask[J] = False
    p_nd = p[mask].sum()

    harm = {fold_bin(k * J, n) for k in range(2, n_harmonics + 1)} - {0, J}
    p_harm = sum(p[h] for h in harm)

    il = set()
    if m_interleave > 1:
        for k in range(1, m_interleave):
            b = k * n // m_interleave
            il |= {fold_bin(b, n), fold_bin(b + J, n), fold_bin(b - J, n)}
        il -= {0, J}
    p_il = sum(p[b] for b in il)

    p_noise = max(p_nd - p_harm - p_il, 1e-300)
    others = np.where(mask, p, 0.0)
    worst = int(np.argmax(others))

    sndr = 10 * math.log10(ps / max(p_nd, 1e-300))
    return SpectrumMetrics(
        sndr_db=sndr,
        snr_db=10 * math.log10(ps / p_noise),
        sfdr_db=10 * math.log10(ps / max(others[worst], 1e-300)),
        thd_db=10 * math.log10(max(p_harm, 1e-300) / ps),
        enob=(sndr - 1.76) / 6.02,
        signal_dbfs=10 * math.log10(ps / (full_scale ** 2 / 2)),
        worst_spur_bin=worst,
        worst_spur_dbc=10 * math.log10(max(others[worst], 1e-300) / ps),
        interleave_spur_dbc=(10 * math.log10(max(max(p[b] for b in il), 1e-300) / ps)
                             if il else -math.inf),
        n_fft=n,
        signal_bin=J,
    )


def spectrum_dbfs(x: np.ndarray, full_scale: float) -> np.ndarray:
    return 10 * np.log10(np.maximum(power_spectrum(x), 1e-30) / (full_scale ** 2 / 2))

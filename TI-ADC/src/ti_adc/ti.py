"""Two-level time-interleaved ADC built from SAR cores.

Two sampling modes (``TiAdcParams.sampling_mode``):

* ``track_and_hold`` (default): the N1 L2 sub-samplers are track-and-holds
  clocked at Fs/N1; cores digitise a held value.  Only N1 sampling phases
  exist, so core-level skew / L2 jitter do not affect the sampling instant and
  core bandwidth acts as a settling (gain) error.
* ``direct``: L2 stages are plain buffers and every core samples the input.

Topology (M = N1 * N2)::

    Vin -> L1 buffer -> L2 sub-sampler g (g = 0..N1-1, rate Fs/N1)
                         -> SAR cores m = g + N1*k  (k = 0..N2-1, rate Fs/M)

Global sample n is taken by core ``m = n mod M``, which belongs to level-1
group ``g = m mod N1``.  So consecutive samples rotate through the groups first
(each sub-sampler runs at Fs/N1), then through the cores within a group.

Signal path for a sine input (evaluated analytically at the sampling instants)::

    t_n   = n/Fs + skew_L1[g] + skew_L2[m] + jitter_n
    x_lin = A |H(f)| sin(2 pi f t_n + phi + angle H(f))   H = H_L1 * H_L2[g] * H_core[m]
    y     = poly_L2(poly_L1(x_lin)) + offsets
    out   = SAR_core[m](y)

Applying the buffer polynomials after the (linear) filters is a memoryless
Wiener-model approximation; it is exact when the buffers are wideband.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .config import TiAdcParams
from .sar import SarCore


def _single_pole(f: float, bw: np.ndarray | float) -> np.ndarray:
    bw = np.asarray(bw, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        h = 1.0 / (1.0 + 1j * f / bw)
    return np.where(np.isinf(bw), 1.0 + 0j, h)


@dataclass
class ChannelState:
    """Per-instance random draws (exposed for inspection and calibration studies)."""

    skew_l1: np.ndarray
    skew_l2: np.ndarray
    gain_l2: np.ndarray
    offset_l2: np.ndarray
    bw_l2: np.ndarray
    gain_core: np.ndarray
    offset_core: np.ndarray
    bw_core: np.ndarray
    extra: dict = field(default_factory=dict)


class TiAdc:
    def __init__(self, params: TiAdcParams):
        self.p = params.synced()
        p = self.p
        rng = np.random.default_rng(p.seed)
        n1, m = p.n1, p.m

        self.cores = [SarCore(p.core, p.process, rng) for _ in range(m)]

        b2 = p.buffer_l2
        self.state = ChannelState(
            skew_l1=p.clock.skew_l1_sigma * rng.standard_normal(n1),
            skew_l2=p.clock.skew_l2_sigma * rng.standard_normal(m),
            gain_l2=b2.gain * (1 + b2.gain_mismatch_sigma * rng.standard_normal(n1)),
            offset_l2=b2.offset_sigma * rng.standard_normal(n1),
            bw_l2=b2.bandwidth * (1 + b2.bandwidth_mismatch_sigma * rng.standard_normal(n1)),
            gain_core=1 + p.core_gain_sigma * rng.standard_normal(m),
            offset_core=p.core_offset_sigma * rng.standard_normal(m),
            bw_core=p.core_bandwidth * (1 + p.core_bandwidth_sigma * rng.standard_normal(m)),
        )

    # ------------------------------------------------------------------
    @property
    def group_of_core(self) -> np.ndarray:
        return np.arange(self.p.m) % self.p.n1

    def channel_response(self, f: float) -> np.ndarray:
        """Complex small-signal gain of every channel (length M) at frequency f."""
        p, s = self.p, self.state
        g = self.group_of_core
        h = (p.buffer_l1.gain * _single_pole(f, p.buffer_l1.bandwidth)
             * s.gain_l2[g] * _single_pole(f, s.bw_l2)[g] * s.gain_core)
        if p.sampling_mode == "track_and_hold":
            # core acquires a HELD value through its own RC for t_track: settling gain
            t_tr = self.cores[0].timing.t_track
            with np.errstate(over="ignore"):
                settle = np.where(np.isinf(s.bw_core), 1.0,
                                  1.0 - np.exp(-2 * np.pi * s.bw_core * t_tr))
            return h * settle
        return h * _single_pole(f, s.bw_core)

    def sampling_times(self, n_samples: int, rng: np.random.Generator) -> np.ndarray:
        p, s = self.p, self.state
        n = np.arange(n_samples)
        m = n % p.m
        g = m % p.n1
        c = p.clock
        if p.sampling_mode == "track_and_hold":
            # the sampling edge belongs to the L2 sub-sampler of group g
            t = n / p.fs + s.skew_l1[g]
            jit = np.hypot(c.jitter_source_rms, c.jitter_l1_rms)
        else:
            t = n / p.fs + s.skew_l1[g] + s.skew_l2[m]
            jit = np.sqrt(c.jitter_source_rms ** 2 + c.jitter_l1_rms ** 2 + c.jitter_l2_rms ** 2)
        if jit > 0:
            t = t + jit * rng.standard_normal(n_samples)
        return t

    def analog_samples(self, n_samples: int, f_in: float, amplitude: float,
                       phase: float = 0.0, rng: np.random.Generator | None = None) -> np.ndarray:
        """Voltage presented to each SAR core's sampler, in global sample order."""
        rng = rng if rng is not None else np.random.default_rng(self.p.seed + 1)
        p, s = self.p, self.state
        t = self.sampling_times(n_samples, rng)
        m = np.arange(n_samples) % p.m
        g = m % p.n1
        h = self.channel_response(f_in)[m]
        x = amplitude * np.abs(h) * np.sin(2 * np.pi * f_in * t + phase + np.angle(h))
        b1, b2 = p.buffer_l1, p.buffer_l2
        if b1.hd2_coeff or b1.hd3_coeff:
            x = x + b1.hd2_coeff * x ** 2 + b1.hd3_coeff * x ** 3
        if b2.hd2_coeff or b2.hd3_coeff:
            x = x + b2.hd2_coeff * x ** 2 + b2.hd3_coeff * x ** 3
        return x + s.offset_l2[g] + s.offset_core[m]

    def convert(self, v: np.ndarray, rng: np.random.Generator | None = None) -> np.ndarray:
        """Route global-order samples to their cores and convert."""
        rng = rng if rng is not None else np.random.default_rng(self.p.seed + 2)
        out = np.empty_like(v, dtype=float)
        for mi, core in enumerate(self.cores):
            out[mi::self.p.m] = core.convert(v[mi::self.p.m], rng)
        return out

    def run_sine(self, n_samples: int, f_in: float, amplitude: float,
                 phase: float = 0.0, seed: int | None = None) -> np.ndarray:
        rng = np.random.default_rng(self.p.seed + 7 if seed is None else seed)
        v = self.analog_samples(n_samples, f_in, amplitude, phase, rng)
        return self.convert(v, rng)

"""Reusable measurement routines (single core and full TI-ADC)."""

from __future__ import annotations

import copy
from dataclasses import dataclass

import numpy as np

from . import metrics
from .config import ProcessParams, SarCoreParams, TiAdcParams
from .reference import ideal_quantize
from .sar import SarCore
from .ti import TiAdc


@dataclass
class SineResult:
    f_in: float
    metrics: metrics.SpectrumMetrics
    output: np.ndarray
    reference: np.ndarray        # ideal quantiser applied to the sampled analogue input
    bit_exact: bool              # SAR output == ideal quantiser output, sample by sample
    analog_err: float = 0.0      # max |sampled input - ideal sine| [V] (0 for an ideal front end)


def core_sine(core_p: SarCoreParams, process: ProcessParams, f_target: float,
              n_fft: int = 4096, amplitude_dbfs: float = 0.0, seed: int = 3) -> SineResult:
    """Stand-alone SAR core test at core_p.fs_core."""
    rng = np.random.default_rng(seed)
    core = SarCore(core_p, process, rng)
    f, J = metrics.coherent_frequency(core_p.fs_core, n_fft, f_target)
    a = core_p.v_ref * 10 ** (amplitude_dbfs / 20)
    v = a * np.sin(2 * np.pi * f * np.arange(n_fft) / core_p.fs_core)
    y = core.convert(v, rng)
    ref = ideal_quantize(v, core_p.n_bits, core_p.v_ref)
    return SineResult(f, metrics.analyze(y, J, core_p.v_ref), y, ref, bool(np.array_equal(y, ref)))


def ti_sine(p: TiAdcParams, f_target: float, samples_per_core: int = 256,
            amplitude_dbfs: float = 0.0, adc: TiAdc | None = None, seed: int | None = None) -> SineResult:
    """Full TI-ADC test; n_fft = M * samples_per_core so every core is coherent."""
    adc = adc or TiAdc(copy.deepcopy(p))
    n = p.m * samples_per_core
    f, J = metrics.coherent_frequency(p.fs, n, f_target)
    a = p.core.v_ref * 10 ** (amplitude_dbfs / 20)
    rng = np.random.default_rng(p.seed + 7 if seed is None else seed)
    v = adc.analog_samples(n, f, a, rng=rng)
    y = adc.convert(v, rng)
    ideal_in = a * np.sin(2 * np.pi * f * np.arange(n) / p.fs)
    ref = ideal_quantize(v, p.core.n_bits, p.core.v_ref)
    return SineResult(f, metrics.analyze(y, J, p.core.v_ref, p.m), y, ref,
                      bool(np.array_equal(y, ref)), float(np.max(np.abs(v - ideal_in))))


def per_core_metrics(res: SineResult, p: TiAdcParams) -> list[metrics.SpectrumMetrics]:
    """Analyse each core's own sub-sequence (rate fs_core) inside a TI record."""
    n = res.output.size
    k = n // p.m
    jc = metrics.fold_bin(res.metrics.signal_bin, k)
    return [metrics.analyze(res.output[mi::p.m], jc, p.core.v_ref) for mi in range(p.m)]

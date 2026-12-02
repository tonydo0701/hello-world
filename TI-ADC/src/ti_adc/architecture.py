"""Enumerate and pick TI-ADC architectures (N1, N2, fs_core) for a target Fs.

The number of cores and core rate are design variables: :func:`candidates`
lists every split that meets the constraints and :func:`pick` chooses one
(random-but-seeded for now; the optimiser will replace the strategy).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Iterable, Sequence

import numpy as np

from .config import ProcessParams, SarCoreParams, TiAdcParams
from .sar import SarTiming, sar_timing  # noqa: F401  (re-exported)


@dataclass
class ArchConstraints:
    fs_core_min: float = 0.5e9
    fs_core_max: float = 1.0e9
    n1_options: Sequence[int] = (2, 4, 8, 16)
    n2_options: Sequence[int] = tuple(range(2, 33))
    max_subsampler_rate: float = 16e9      # L2 sub-sampler runs at Fs/N1
    require_timing: bool = True            # SAR conversion must fit in 1/fs_core
    min_slack_frac: float = 0.0            # required timing slack as fraction of period


@dataclass
class Architecture:
    fs: float
    n_bits: int
    n1: int
    n2: int
    timing: SarTiming
    extra: dict = field(default_factory=dict)

    @property
    def m(self) -> int:
        return self.n1 * self.n2

    @property
    def fs_core(self) -> float:
        return self.fs / self.m

    @property
    def subsampler_rate(self) -> float:
        return self.fs / self.n1

    def describe(self) -> str:
        return (f"Fs={self.fs/1e9:g} GS/s, {self.n_bits}b: N1={self.n1} x N2={self.n2} "
                f"= {self.m} cores @ {self.fs_core/1e6:.1f} MS/s "
                f"(SAR max {self.timing.fs_max/1e6:.0f} MS/s, slack {self.timing.slack*1e12:.0f} ps)")


def candidates(fs: float, n_bits: int, process: ProcessParams,
               core_template: SarCoreParams | None = None,
               cons: ArchConstraints | None = None) -> list[Architecture]:
    cons = cons or ArchConstraints()
    out = []
    for n1 in cons.n1_options:
        if fs / n1 > cons.max_subsampler_rate:
            continue
        for n2 in cons.n2_options:
            fs_core = fs / (n1 * n2)
            if not (cons.fs_core_min <= fs_core <= cons.fs_core_max):
                continue
            core = copy.deepcopy(core_template) if core_template else SarCoreParams()
            core.n_bits, core.fs_core = n_bits, fs_core
            t = sar_timing(core, process)
            if cons.require_timing and t.slack < cons.min_slack_frac * t.t_period:
                continue
            out.append(Architecture(fs, n_bits, n1, n2, t))
    return out


def pick(cands: Sequence[Architecture], strategy: str = "random", seed: int = 0) -> Architecture:
    if not cands:
        raise ValueError("no feasible architecture for these constraints")
    if strategy == "random":
        return cands[int(np.random.default_rng(seed).integers(len(cands)))]
    if strategy == "min_cores":
        return min(cands, key=lambda a: (a.m, -a.timing.slack))
    if strategy == "max_slack":
        return max(cands, key=lambda a: a.timing.slack / a.timing.t_period)
    raise ValueError(f"unknown strategy {strategy!r}")


def build_params(arch: Architecture, process: ProcessParams,
                 core_template: SarCoreParams | None = None, seed: int = 1,
                 **overrides) -> TiAdcParams:
    core = copy.deepcopy(core_template) if core_template else SarCoreParams()
    core.n_bits = arch.n_bits
    p = TiAdcParams(fs=arch.fs, n1=arch.n1, n2=arch.n2, core=core,
                    process=copy.deepcopy(process), seed=seed, **overrides)
    return p.synced()


def sweep_targets(fs_list: Iterable[float], bits_list: Iterable[int], process: ProcessParams,
                  cons: ArchConstraints | None = None, strategy: str = "random",
                  seed: int = 0) -> list[Architecture]:
    archs = []
    for i, fs in enumerate(fs_list):
        for j, nb in enumerate(bits_list):
            archs.append(pick(candidates(fs, nb, process, cons=cons), strategy, seed + 100 * i + j))
    return archs

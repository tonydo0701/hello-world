"""Parameter containers for the TI-ADC model.

Everything that describes the converter lives here as a dataclass, so that a
whole design point can be built in code, loaded from YAML, swept, or handed to
the optimiser.  Every non-ideality defaults to zero / disabled, so a freshly
constructed config is an *ideal* converter.

Units: volts, seconds, hertz, farads, kelvin.  Mismatch parameters are standard
deviations (sigma) of a zero-mean Gaussian drawn once per instance (per core,
per buffer, ...), using ``seed`` for reproducibility.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields, is_dataclass
from typing import Any, Optional, Sequence


# --------------------------------------------------------------------------
# Process / technology
# --------------------------------------------------------------------------
@dataclass
class ProcessParams:
    """Technology numbers used by the SAR timing (and later power/area) model.

    Defaults are *illustrative placeholders*; replace with your PDK data.
    """

    name: str = "generic"
    t_logic: float = 30e-12          # SAR logic + DAC switch driver delay per bit cycle [s]
    t_comp0: float = 25e-12          # comparator fixed delay (pre-amp + latch reset) [s]
    tau_comp: float = 6e-12          # latch regeneration time constant [s]
    v_comp_out: float = 0.4          # latch output swing needed for a valid decision [V]
    tau_dac: float = 8e-12           # CDAC settling time constant [s]
    tau_track: float = 8e-12         # sampling-switch Ron*Cs time constant [s]
    t_reset: float = 40e-12          # end-of-conversion reset / DAC reset [s]
    cap_unit: float = 1e-15          # unit capacitor of the CDAC [F]
    a_cap: float = 0.01              # unit-cap matching: sigma(dC/C) for one unit cap [-]
    temperature: float = 300.0       # [K]


# --------------------------------------------------------------------------
# SAR core
# --------------------------------------------------------------------------
@dataclass
class SarNonIdeal:
    """Non-idealities local to one SAR core (all zero = ideal)."""

    enable_ktc: bool = False         # add sampling (kT/C) noise using cs_total
    cap_mismatch_sigma: Optional[float] = None  # sigma(dC/C) of one unit cap; None = 0
    comp_noise_rms: float = 0.0      # comparator input-referred noise [V rms]
    comp_offset_sigma: float = 0.0   # comparator offset, drawn per core [V]
    dac_settling_error: bool = False  # model finite DAC settling using process.tau_dac
    metastability: bool = False      # model comparator metastability using process numbers
    metastability_mode: str = "random"  # "random": unresolved bit takes a random value
                                        # "stall": unresolved bit and all later bits are lost (0)


@dataclass
class SarCoreParams:
    """One SAR ADC core."""

    n_bits: int = 8
    fs_core: float = 1e9             # sampling rate of this core [S/s]
    v_ref: float = 0.5               # differential full scale is +/- v_ref [V]
    weights: Optional[Sequence[float]] = None  # CDAC weights in unit caps, MSB first;
                                               # None = binary (2^(N-1) ... 1)
    term_cap: float = 1.0            # termination (dummy) cap in unit caps
    cs_total: Optional[float] = None  # sampling cap per side [F]; None = CDAC total
    comp_budget_lsb_frac: float = 1 / 16  # comparator time budget resolves |Vin| >= frac*LSB
    dac_settle_lsb_frac: float = 0.5      # DAC/track settle budget: error <= frac*LSB at FS step
    nonideal: SarNonIdeal = field(default_factory=SarNonIdeal)

    def cap_weights(self) -> list[float]:
        if self.weights is not None:
            return [float(w) for w in self.weights]
        return [float(2 ** (self.n_bits - 1 - i)) for i in range(self.n_bits)]

    def cap_total_units(self) -> float:
        return sum(self.cap_weights()) + self.term_cap

    def sampling_cap(self, process: "ProcessParams") -> float:
        if self.cs_total is not None:
            return self.cs_total
        return self.cap_total_units() * process.cap_unit

    @property
    def lsb(self) -> float:
        return 2.0 * self.v_ref / 2 ** self.n_bits


# --------------------------------------------------------------------------
# Time-interleaving: buffers, clocks, channel mismatch
# --------------------------------------------------------------------------
@dataclass
class BufferParams:
    """An analogue buffer / sub-sampler stage (level 1 or level 2)."""

    bandwidth: float = float("inf")      # -3 dB bandwidth, single pole [Hz]
    bandwidth_mismatch_sigma: float = 0.0  # relative sigma of bandwidth between instances
    gain: float = 1.0
    gain_mismatch_sigma: float = 0.0     # relative gain sigma between instances
    offset_sigma: float = 0.0            # offset sigma between instances [V]
    hd2_coeff: float = 0.0               # y = x + a2*x^2 + a3*x^3 (x in volts)
    hd3_coeff: float = 0.0


@dataclass
class ClockParams:
    """Clock generation and two-level distribution."""

    jitter_source_rms: float = 0.0       # random jitter of the master clock [s rms]
    jitter_l1_rms: float = 0.0           # added by level-1 distribution / sub-sampler clock
    jitter_l2_rms: float = 0.0           # added by level-2 distribution / core clock
    skew_l1_sigma: float = 0.0           # static skew between level-1 phases [s]
    skew_l2_sigma: float = 0.0           # static skew between cores within a group [s]


@dataclass
class TiAdcParams:
    """A complete time-interleaved ADC design point.

    Topology::

        Vin -> L1 buffer -> N1 L2 sub-samplers (each at Fs/N1) -> N2 SAR cores each

    so M = N1 * N2 cores, each at Fs / M.
    """

    fs: float = 64e9
    n1: int = 8
    n2: int = 8
    core: SarCoreParams = field(default_factory=SarCoreParams)
    process: ProcessParams = field(default_factory=ProcessParams)
    buffer_l1: BufferParams = field(default_factory=BufferParams)
    buffer_l2: BufferParams = field(default_factory=BufferParams)
    clock: ClockParams = field(default_factory=ClockParams)
    sampling_mode: str = "track_and_hold"  # "track_and_hold": the N1 L2 sub-samplers sample
                                           #   (cores digitise the held value; core-level skew,
                                           #   L2 jitter and core BW act only via settling)
                                           # "direct": every core samples the input itself
    core_offset_sigma: float = 0.0       # extra per-core offset (beyond comparator) [V]
    core_gain_sigma: float = 0.0         # per-core gain sigma (e.g. CDAC/reference) [-]
    core_bandwidth: float = float("inf")  # core sampling network bandwidth [Hz]
    core_bandwidth_sigma: float = 0.0    # relative sigma of core sampling bandwidth
    seed: int = 1

    @property
    def m(self) -> int:
        return self.n1 * self.n2

    @property
    def fs_core(self) -> float:
        return self.fs / self.m

    def synced(self) -> "TiAdcParams":
        """Make ``core.fs_core`` consistent with fs / M."""
        self.core.fs_core = self.fs_core
        return self


# --------------------------------------------------------------------------
# helpers: dict / YAML round-trip
# --------------------------------------------------------------------------
def to_dict(obj: Any) -> dict:
    return asdict(obj)


def _from_dict(cls, data: dict):
    kwargs = {}
    for f in fields(cls):
        if f.name not in data:
            continue
        val = data[f.name]
        ftype = f.type if not isinstance(f.type, str) else eval(f.type, globals())  # noqa: S307
        if is_dataclass(ftype) and isinstance(val, dict):
            val = _from_dict(ftype, val)
        elif ftype in (float, int) and isinstance(val, str):
            val = ftype(float(val))      # PyYAML reads "72.0e9" (no sign) as a string
        elif ftype is float and isinstance(val, int):
            val = float(val)
        kwargs[f.name] = val
    return cls(**kwargs)


def from_dict(data: dict) -> TiAdcParams:
    return _from_dict(TiAdcParams, data).synced()


def load_yaml(path: str) -> TiAdcParams:
    import yaml

    with open(path) as fh:
        return from_dict(yaml.safe_load(fh) or {})

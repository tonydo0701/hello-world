"""Analytical + behavioural model of a two-level time-interleaved SAR ADC."""

from . import analytic, architecture, metrics, process
from .config import (BufferParams, ClockParams, ProcessParams, SarCoreParams, SarNonIdeal,
                     TiAdcParams, from_dict, load_yaml)
from .sar import SarCore, sar_timing
from .ti import TiAdc

__version__ = "0.2.0"

__all__ = [
    "analytic", "architecture", "metrics", "process",
    "BufferParams", "ClockParams", "ProcessParams", "SarCoreParams", "SarNonIdeal",
    "TiAdcParams", "from_dict", "load_yaml", "SarCore", "sar_timing", "TiAdc",
]

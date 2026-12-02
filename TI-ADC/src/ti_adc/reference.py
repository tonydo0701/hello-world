"""Textbook ideal quantiser used as a golden reference for validation."""

from __future__ import annotations

import numpy as np


def ideal_quantize(v: np.ndarray, n_bits: int, v_ref: float) -> np.ndarray:
    """Mid-rise N-bit quantiser over [-v_ref, v_ref]; outputs +/-(k+1/2) LSB."""
    lsb = 2 * v_ref / 2 ** n_bits
    code = np.clip(np.floor(np.asarray(v) / lsb + 2 ** (n_bits - 1)), 0, 2 ** n_bits - 1)
    return (code - 2 ** (n_bits - 1) + 0.5) * lsb

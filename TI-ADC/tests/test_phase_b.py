"""Phase B regression tests: each non-ideality agrees with its closed form."""
import copy

import numpy as np
import pytest

from ti_adc import analytic as an
from ti_adc import sweeps as S
from ti_adc.config import SarCoreParams, TiAdcParams
from ti_adc.process import FDSOI_22
from ti_adc.reference import ideal_quantize
from ti_adc.sar import SarCore


def _base(nb=8):
    p = TiAdcParams(fs=64e9, n1=8, n2=8, process=copy.deepcopy(FDSOI_22)).synced()
    p.core.n_bits = nb
    return p


@pytest.mark.parametrize("key,x,seeds,tol", [
    ("ktc", 20e-15, 2, 0.5),
    ("compos", 0.5, 5, 1.0),
    ("gain", 0.005, 5, 1.0),
    ("skew_core_direct", 100e-15, 5, 1.5),
    ("bw_core_direct", 0.03, 5, 1.5),
    ("jitter", 20e-15, 2, 0.5),
    ("bw_l1", 0.7, 1, 0.5),
    ("hd2", -50, 1, 0.7),
])
def test_sweep_point_matches_closed_form(key, x, seeds, tol):
    base = _base()
    e = S.BY_KEY[key]
    sim = S.mean_sndr([S.run_point(base, key, x, sd) for sd in range(1, seeds + 1)])
    p = copy.deepcopy(base)
    e.apply(p, x)
    pred = e.analytic(p.synced(), x, S.F_IN_FRAC * p.fs)
    assert sim == pytest.approx(pred, abs=tol)


@pytest.mark.parametrize("key,x", [("skew_core_th", 2e-12), ("jit_l2_th", 1e-12)])
def test_track_and_hold_is_immune_to_core_timing(key, x):
    base = _base()
    assert S.run_point(base, key, x, 1) == pytest.approx(S.run_point(base, key, None, 1), abs=0.05)


def test_metastability_rate_matches_closed_form():
    cp = SarCoreParams(n_bits=8, fs_core=700e6, comp_budget_lsb_frac=2 ** -6)
    cp.nonideal.metastability = True
    core = SarCore(cp, FDSOI_22, np.random.default_rng(1))
    v = np.random.default_rng(2).uniform(-0.5, 0.5, 200_000)
    y = core.convert(v, np.random.default_rng(3))
    pred = an.metastability_probability(cp.comp_budget_lsb_frac * cp.lsb, cp.lsb, 8)
    assert core.last_meta.mean() == pytest.approx(pred, rel=0.1)
    # random resolution never produces large errors
    assert np.max(np.abs(y - ideal_quantize(v, 8, cp.v_ref))) <= 1.5 * cp.lsb


def test_redundant_weights_resolve_ideally():
    w = S.redundant_weights(8)
    assert len(w) == 9
    for i in range(len(w) - 1):
        assert w[i] <= sum(w[i + 1:]) + 1      # SAR redundancy condition

import math
import os

import numpy as np
import pytest

from ti_adc import analytic, architecture, metrics, process
from ti_adc.config import SarCoreParams, TiAdcParams, from_dict, load_yaml, to_dict
from ti_adc.experiments import core_sine, per_core_metrics, ti_sine
from ti_adc.ti import TiAdc

PROC = process.get("22FDSOI")
HERE = os.path.dirname(__file__)


@pytest.mark.parametrize("nb", [6, 7, 8])
def test_ideal_core_is_bit_exact_and_hits_enob(nb):
    r = core_sine(SarCoreParams(n_bits=nb, fs_core=700e6), PROC, 0.37 * 700e6)
    assert r.bit_exact
    assert abs(r.metrics.sndr_db - analytic.sqnr_ideal(nb)) < 0.3
    assert r.metrics.enob == pytest.approx(nb, abs=0.05)


@pytest.mark.parametrize("fs", [56e9, 72e9, 100e9])
@pytest.mark.parametrize("nb", [6, 7, 8])
def test_ideal_ti_matches_core(fs, nb):
    a = architecture.pick(architecture.candidates(fs, nb, PROC), "random", seed=nb)
    p = architecture.build_params(a, PROC)
    r = ti_sine(p, 0.49 * fs, samples_per_core=256)
    assert r.bit_exact
    assert r.metrics.enob == pytest.approx(nb, abs=0.05)
    # per-core records are short (256 pts): allow estimator spread
    assert all(abs(c.enob - nb) < 0.25 for c in per_core_metrics(r, p))


def test_candidates_respect_constraints():
    cons = architecture.ArchConstraints()
    for fs in (56e9, 72e9, 100e9):
        for nb in (6, 7, 8):
            cands = architecture.candidates(fs, nb, PROC, cons=cons)
            assert cands
            for a in cands:
                assert cons.fs_core_min <= a.fs_core <= cons.fs_core_max
                assert a.timing.feasible
                assert a.subsampler_rate <= cons.max_subsampler_rate


def test_coherent_bin_is_coprime():
    for n in (4096, 96 * 256, 144 * 128):
        j = metrics.coherent_bin(n, 0.49 * n)
        assert math.gcd(j, n) == 1


def test_config_roundtrip(tmp_path):
    import yaml
    p = TiAdcParams(fs=72e9, n1=8, n2=12)
    d = to_dict(p)
    assert to_dict(from_dict(d)) == to_dict(p.synced())
    f = tmp_path / "c.yaml"
    f.write_text(yaml.safe_dump(d))
    assert load_yaml(str(f)).m == 96
    assert load_yaml(os.path.join(HERE, "..", "configs", "example_72G_7b.yaml")).m == 96


# --- positive controls: the framework must SEE an injected error -----------
def _ti(seed=5, **kw):
    p = TiAdcParams(fs=64e9, n1=8, n2=8, seed=seed, **kw).synced()
    p.core.n_bits = 8
    return p


def test_offset_mismatch_control():
    sig = 2e-3
    p = _ti(core_offset_sigma=sig)
    r = ti_sine(p, 0.2 * p.fs, samples_per_core=256)
    expect = analytic.combine_db(analytic.sqnr_ideal(8),
                                 analytic.snr_offset_mismatch(sig, p.core.v_ref, p.m))
    assert r.metrics.sndr_db == pytest.approx(expect, abs=1.5)
    assert r.metrics.interleave_spur_dbc > -70


def test_skew_control():
    sig = 300e-15
    p = _ti(sampling_mode="direct")
    p.clock.skew_l2_sigma = sig
    r = ti_sine(p, 0.45 * p.fs, samples_per_core=256)
    expect = analytic.combine_db(analytic.sqnr_ideal(8),
                                 analytic.snr_skew(r.f_in, sig, p.m))
    assert r.metrics.sndr_db == pytest.approx(expect, abs=1.5)


def test_track_and_hold_ignores_core_skew_but_sees_l1_skew():
    p = _ti()
    p.clock.skew_l2_sigma = 1e-12
    r = ti_sine(p, 0.45 * p.fs, samples_per_core=256)
    assert r.metrics.enob == pytest.approx(8, abs=0.05)
    p = _ti()
    p.clock.skew_l1_sigma = 300e-15
    adc = TiAdc(p)
    r = ti_sine(p, 0.45 * p.fs, samples_per_core=256, adc=adc)
    # only N1 = 8 draws: compare with the realised skew spread, not the ensemble sigma
    realised = float(np.std(adc.state.skew_l1))
    expect = analytic.combine_db(analytic.sqnr_ideal(8), analytic.snr_skew(r.f_in, realised, 1 << 30))
    assert r.metrics.sndr_db == pytest.approx(expect, abs=1.5)
